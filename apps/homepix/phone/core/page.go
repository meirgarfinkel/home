// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"crypto/rand"
	"crypto/subtle"
	"encoding/hex"
	"errors"
	"html"
	"io"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

var zeroTime time.Time

// The headers the web view may not pass on: who's asking is for Tailscale and the helper to say.
var dropped = []string{"Authorization", "Cookie"}

func droppedPrefix(name string) bool {
	n := strings.ToLower(name)
	return strings.HasPrefix(n, "home-") || strings.HasPrefix(n, "tailscale-") || strings.HasPrefix(n, "x-home-")
}

// pageServer is the page's way in: a server on 127.0.0.1 that forwards to the computer over Tailscale. The app's
// web view opens its address, /<secret>/; that first visit sets a cookie holding the secret and sends the view to
// /, so the page sees its own paths (/assets/…, /api/…). After that only requests carrying the cookie (or the
// secret path) go through: other apps on the phone have neither.
type pageServer struct {
	ln     net.Listener
	srv    *http.Server
	prefix string // "/<secret>/"
	secret string
	thumbs *thumbCache // the library's thumbnails, kept on the phone
	addr   string
}

const pageCookie = "homepix_page"

// close frees the port at once: closed before Serve has taken the listener, the server alone would leave it open.
func (p *pageServer) close() {
	_ = p.srv.Close()
	_ = p.ln.Close()
}

// PageAddress is the address the app's web view loads: http://127.0.0.1:<port>/<secret>/.
func (c *Core) PageAddress() (string, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.paired == nil || c.client == nil {
		return "", errors.New("This phone isn't paired with a computer yet.")
	}
	if c.page != nil {
		return c.page.addr, nil
	}
	b := make([]byte, 16)
	_, _ = rand.Read(b)
	ln, err := listenPage(c.stateDir)
	if err != nil {
		return "", err
	}
	secret := hex.EncodeToString(b)
	p := &pageServer{ln: ln, prefix: "/" + secret + "/", secret: secret}
	p.thumbs = &thumbCache{dir: filepath.Join(c.stateDir, "thumbs"), limit: thumbLimit}
	p.addr = "http://" + ln.Addr().String() + p.prefix
	p.srv = &http.Server{Handler: c.forwarder(p), ReadHeaderTimeout: 10 * time.Second}
	go func() { _ = p.srv.Serve(ln) }()
	c.page = p
	go c.followComputer() // (its node learned, or a renamed computer followed, before the page asks)
	return p.addr, nil
}

func (c *Core) computer() string {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.paired == nil {
		return ""
	}
	return c.paired.Host
}

func (c *Core) forwarder(p *pageServer) http.Handler {
	prefix := p.prefix
	transport := c.client.Transport
	if transport == nil {
		transport = http.DefaultTransport
	}
	proxy := &httputil.ReverseProxy{
		Transport:     transport,
		FlushInterval: -1, // (videos and big files stream as they come)
		Rewrite: func(r *httputil.ProxyRequest) {
			computer := c.computer()
			target := &url.URL{Scheme: "https", Host: computer}
			r.SetURL(target)
			r.Out.URL.Path = r.In.URL.Path
			if strings.HasPrefix(r.In.URL.Path, prefix) {
				r.Out.URL.Path = "/" + strings.TrimPrefix(r.In.URL.Path, prefix)
			}
			r.Out.URL.RawPath = ""
			r.Out.Host = computer
			for _, h := range dropped {
				r.Out.Header.Del(h)
			}
			for name := range r.Out.Header {
				if droppedPrefix(name) {
					r.Out.Header.Del(name)
				}
			}
			if r.In.Header.Get("Origin") == "http://"+r.In.Host { // (only the page's own: another stays, to be refused)
				r.Out.Header.Set("Origin", "https://"+computer)
			}
			if ref := r.In.Header.Get("Referer"); ref != "" {
				r.Out.Header.Set("Referer", "https://"+computer+"/")
			}
		},
		ErrorHandler: func(w http.ResponseWriter, r *http.Request, err error) {
			// the computer didn't answer: if it was renamed, the next try goes to its new name (follow.go)
			c.followSoon()
			w.Header().Set("Content-Type", "text/html; charset=utf-8")
			w.Header().Set("Cache-Control", "no-store")
			w.WriteHeader(http.StatusBadGateway)
			_, _ = io.WriteString(w, unreachable(c.app.name))
		},
		ModifyResponse: func(resp *http.Response) error {
			p.thumbs.keep(resp)
			if loc := resp.Header.Get("Location"); loc != "" {
				if u, err := url.Parse(loc); err == nil && u.Host != "" && u.Host == c.computer() {
					u.Scheme, u.Host = "", ""
					resp.Header.Set("Location", u.String())
				}
			}
			return nil
		},
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if c.computer() == "" {
			http.NotFound(w, r)
			return
		}
		viaPath := strings.HasPrefix(r.URL.Path, prefix)
		cookie, err := r.Cookie(pageCookie)
		viaCookie := err == nil && subtle.ConstantTimeCompare([]byte(cookie.Value), []byte(p.secret)) == 1
		if !viaPath && !viaCookie {
			http.NotFound(w, r)
			return
		}
		if viaPath && r.Method == http.MethodGet {
			// the web view opening the address (first or again): keep the secret as a cookie, and show the page at
			// its own paths (it doesn't know the secret path)
			http.SetCookie(w, &http.Cookie{Name: pageCookie, Value: p.secret, Path: "/", HttpOnly: true, SameSite: http.SameSiteStrictMode})
			to := "/" + strings.TrimPrefix(r.URL.Path, prefix)
			if r.URL.RawQuery != "" {
				to += "?" + r.URL.RawQuery
			}
			http.Redirect(w, r, to, http.StatusFound)
			return
		}
		if p.thumbs.serve(w, r) {
			return
		}
		proxy.ServeHTTP(w, r)
	})
}

// listenPage listens on the port the page had last time when it's free: the web view keeps what it downloaded
// (the thumbnails, a year each) per address, so a new port at each start of the app downloaded them all again.
func listenPage(stateDir string) (net.Listener, error) {
	file := filepath.Join(stateDir, "page-port")
	if b, err := os.ReadFile(file); err == nil {
		if port, err := strconv.Atoi(strings.TrimSpace(string(b))); err == nil && port > 0 && port < 65536 {
			if ln, err := net.Listen("tcp", "127.0.0.1:"+strconv.Itoa(port)); err == nil {
				return ln, nil
			}
		}
	}
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return nil, err
	}
	_ = os.WriteFile(file, []byte(strconv.Itoa(ln.Addr().(*net.TCPAddr).Port)), 0o600)
	return ln, nil
}

// unreachable is the page shown when the computer doesn't answer, in words, trying again by itself.
// (Its colours are the design tokens' page colours, day and night.)
func unreachable(app string) string {
	a := html.EscapeString(app)
	return `<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">` +
		`<meta http-equiv="refresh" content="5"><title>` + a + `</title><style>` +
		`body{font:17px/1.5 system-ui,sans-serif;margin:0;padding:48px 24px;color:#222;background:#dadbdd}` +
		`@media (prefers-color-scheme:dark){body{color:#eee;background:#1f2124}}h1{font-size:20px}</style></head><body>` +
		`<h1>` + a + ` isn't answering</h1><p>Is your computer on, with ` + a + ` open on it? This page tries again by itself.</p>` +
		`</body></html>`
}
