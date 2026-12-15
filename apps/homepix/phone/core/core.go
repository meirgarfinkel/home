// SPDX-License-Identifier: AGPL-3.0-or-later

// Package homepixcore is the HomePix phone app's shared core (ADR 0022), built by gomobile for Android and
// iPhone: Tailscale inside the app (tsnet; the phone is its own tailnet device, homepix-<phone name>), pairing
// with the computer, the page's way in (page.go), sending photos (send.go) and fetching an original for Share
// (share.go). The native apps only show screens, read the photo library and ask the phone for background time.
//
// Its exported API uses only types gomobile can carry: string, bool, int64, []byte, error and interfaces.
package homepixcore

import (
	"context"
	"encoding/json"
	"errors"
	"net"
	"net/http"
	"net/netip"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
	"time"

	"tailscale.com/net/netmon"
	"tailscale.com/net/tsaddr"
	"tailscale.com/tsnet"
)

// Core is one app run's connection to the computer. Make it with New, then Start.
type Core struct {
	stateDir string
	device   string

	mu     sync.Mutex
	ts     *tsnet.Server // nil until Start, and in tests
	client *http.Client  // to the computer: over tsnet, or a test server's
	paired *pairing      // nil until paired

	page     *pageServer
	sending  sendState
	hostOK   func(string) bool      // which computers may be paired with: tailnet names only (tests allow theirs)
	app      app                    // which app this core is for (HomePix, or HomeDocs: see connect.go)
	peers    func() ([]peer, error) // the tailnet's other devices (nil: Tailscale's own; tests give theirs)
	followed time.Time              // when followComputer last looked
}

// New makes the core: stateDir is the app's private folder for it, deviceName the phone's name.
func New(stateDir, deviceName string) *Core {
	return newCore(stateDir, deviceName, nil)
}

// newCore is New with the way to the computer given (tests use a test server's client).
func newCore(stateDir, deviceName string, client *http.Client) *Core {
	c := &Core{stateDir: stateDir, device: deviceName, client: client, hostOK: isTailnetHost, app: homepixApp}
	_ = os.MkdirAll(stateDir, 0o700)
	clearShared(stateDir)
	c.paired = loadPairing(stateDir)
	return c
}

var notHostChars = regexp.MustCompile(`[^a-z0-9]+`)

// hostName is the HomePix phone's name on the tailnet: homepix-<its name, in letters, digits and dashes>.
func hostName(device string) string { return deviceHost("homepix", device) }

// deviceHost is the phone's name on the tailnet for an app: <app>-<its name, in letters, digits and dashes>, so
// HomePix and HomeDocs on one phone are two devices that don't clash.
func deviceHost(app, device string) string {
	name := strings.Trim(notHostChars.ReplaceAllString(strings.ToLower(strings.ReplaceAll(device, "'", "")), "-"), "-")
	if name == "" {
		name = "phone"
	}
	return app + "-" + name
}

// Start brings Tailscale up (it returns at once; SignIn says when it's in).
func (c *Core) Start() error {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.ts != nil {
		return nil
	}
	prepareEnv(c.stateDir)
	ts := &tsnet.Server{Hostname: deviceHost(c.app.scheme, c.device), Dir: filepath.Join(c.stateDir, "tailscale"), Logf: func(string, ...any) {}}
	if err := ts.Start(); err != nil {
		return errors.New("Tailscale couldn't start on this phone: " + err.Error())
	}
	c.ts = ts
	if c.client == nil {
		c.client = &http.Client{Transport: &http.Transport{
			DialContext:         tailnetOnly(ts.Dial),
			ForceAttemptHTTP2:   true,
			TLSHandshakeTimeout: 20 * time.Second,
			IdleConnTimeout:     90 * time.Second,
		}}
	}
	return nil
}

// prepareEnv gives Tailscale's own logs a folder: on a phone there's no $HOME and the working folder is "/", and
// without one it panics at start ("no safe place found to store log state").
func prepareEnv(stateDir string) {
	logs := filepath.Join(stateDir, "logs")
	_ = os.MkdirAll(logs, 0o700)
	_ = os.Setenv("TS_LOGS_DIR", logs)
	if os.Getenv("HOME") == "" {
		_ = os.Setenv("HOME", stateDir)
	}
}

var tailnetName = regexp.MustCompile(`^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+ts\.net$`)

// isTailnetHost: a Tailscale name (homepix.<tailnet>.ts.net), no port, nothing else.
func isTailnetHost(h string) bool { return tailnetName.MatchString(strings.ToLower(h)) }

// tailnetOnly wraps a dialer so a connection to anything but a Tailscale address is refused: the core never
// reaches past the tailnet (ADR 0011), whatever name it's given.
func tailnetOnly(dial func(context.Context, string, string) (net.Conn, error)) func(context.Context, string, string) (net.Conn, error) {
	return func(ctx context.Context, network, addr string) (net.Conn, error) {
		conn, err := dial(ctx, network, addr)
		if err != nil {
			return nil, err
		}
		ap, perr := netip.ParseAddrPort(conn.RemoteAddr().String())
		if perr != nil || !tsaddr.IsTailscaleIP(ap.Addr().Unmap()) {
			_ = conn.Close()
			return nil, errors.New("not a Tailscale address: " + addr)
		}
		return conn, nil
	}
}

// Stop shuts Tailscale and the page's server down.
func (c *Core) Stop() {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.page != nil {
		c.page.close()
		c.page = nil
	}
	if c.ts != nil {
		_ = c.ts.Close()
		c.ts = nil
	}
}

// SignIn says where Tailscale is: "in" (signed in), a sign-in link to open, or "" (still starting).
func (c *Core) SignIn() string {
	c.mu.Lock()
	ts := c.ts
	c.mu.Unlock()
	if ts == nil {
		return ""
	}
	lc, err := ts.LocalClient()
	if err != nil {
		return ""
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	st, err := lc.StatusWithoutPeers(ctx)
	if err != nil {
		return ""
	}
	switch st.BackendState {
	case "Running":
		return "in"
	case "NeedsLogin":
		if st.AuthURL == "" {
			_ = lc.StartLoginInteractive(ctx)
		}
		return st.AuthURL
	}
	return ""
}

// SignOut signs this phone out of Tailscale and forgets the pairing.
func (c *Core) SignOut() error {
	c.mu.Lock()
	ts := c.ts
	c.paired = nil
	if c.page != nil {
		c.page.close()
		c.page = nil
	}
	c.mu.Unlock()
	_ = os.Remove(filepath.Join(c.stateDir, pairedFile))
	forgetSent(c.stateDir)
	_ = os.RemoveAll(filepath.Join(c.stateDir, "thumbs")) // (another computer's library next)
	if ts == nil {
		return nil
	}
	lc, err := ts.LocalClient()
	if err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	return lc.Logout(ctx)
}

// SetInterfaces gives Tailscale the phone's network interfaces, as JSON [{"name","index","mtu","up","addrs":
// ["10.0.0.2/24"]}]. Android 11 and later stop Go from listing them itself; the app lists them and calls this
// before Start and whenever the network changes. Not needed on iPhone.
func SetInterfaces(list string) error {
	var got []struct {
		Name  string   `json:"name"`
		Index int      `json:"index"`
		MTU   int      `json:"mtu"`
		Up    bool     `json:"up"`
		Addrs []string `json:"addrs"`
	}
	if err := json.Unmarshal([]byte(list), &got); err != nil {
		return err
	}
	ifaces := make([]netmon.Interface, 0, len(got))
	for _, g := range got {
		ni := &net.Interface{Name: g.Name, Index: g.Index, MTU: g.MTU}
		if g.Up {
			ni.Flags = net.FlagUp | net.FlagRunning
		}
		var addrs []net.Addr
		for _, a := range g.Addrs {
			if p, err := netip.ParsePrefix(a); err == nil {
				addrs = append(addrs, &net.IPNet{IP: p.Addr().AsSlice(), Mask: net.CIDRMask(p.Bits(), p.Addr().BitLen())})
			}
		}
		ifaces = append(ifaces, netmon.Interface{Interface: ni, AltAddrs: addrs})
	}
	netmon.RegisterInterfaceGetter(func() ([]netmon.Interface, error) { return ifaces, nil })
	return nil
}
