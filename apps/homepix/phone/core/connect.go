// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"encoding/json"
	"errors"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// app is what a core is for. HomePix pairs (a one-time code gives the phone a token, for sending photos); HomeDocs
// and HomeView connect: its QR code names the computer, and the page is all it shows (who's asking is Tailscale's to say,
// ADR 0017), so there's no token. Each is its own device on the tailnet (<scheme>-<phone>).
type app struct {
	name   string // shown in messages
	scheme string // the QR codes' scheme, and the tailnet name's start
}

var (
	homepixApp  = app{name: "HomePix", scheme: "homepix"}
	homedocsApp = app{name: "HomeDocs", scheme: "homedocs"}
	homeviewApp = app{name: "HomeView", scheme: "homeview"}
)

// NewDocs makes the HomeDocs phone app's core: as New, for HomeDocs.
func NewDocs(stateDir, deviceName string) *Core {
	c := newCore(stateDir, deviceName, nil)
	c.app = homedocsApp
	return c
}

// NewView makes the HomeView phone app's core: as NewDocs, for HomeView (its live picture is a WebSocket, which
// the page's way in passes on as it does any request).
func NewView(stateDir, deviceName string) *Core {
	c := newCore(stateDir, deviceName, nil)
	c.app = homeviewApp
	return c
}

func (a app) notACode() error {
	return errors.New("That isn't a " + a.name + " code. On your computer, open " + a.name + " → ☰ → Use on your phone, and scan code 2.")
}

// connectHost is the computer's tailnet name in a scanned code: the connect code (homedocs://connect?host=…), or
// the computer's own address (https://<name>.ts.net/, the code for a phone's browser), so either works. The code
// for getting the app says so.
func (a app) connectHost(qr string) (string, error) {
	u, err := url.Parse(strings.TrimSpace(qr))
	if err != nil {
		return "", a.notACode()
	}
	switch {
	case u.Scheme == a.scheme && u.Host == "connect" && u.Query().Get("host") != "":
		return u.Query().Get("host"), nil
	case u.Scheme == "https" && strings.HasSuffix(u.Hostname(), ".ts.net") && u.Port() == "":
		return u.Hostname(), nil
	case u.Scheme == "https" && u.Host == "github.com":
		return "", errors.New("That code is for getting the app, and you have it. Scan code 2, under it.")
	}
	return "", a.notACode()
}

// Connect connects to the computer in the scanned QR (see connectHost): it checks the app answers there
// over Tailscale, then remembers it.
func (c *Core) Connect(qr string) error {
	host, err := c.app.connectHost(qr)
	if err != nil {
		return err
	}
	if !c.hostOK(host) {
		return c.app.notACode()
	}
	c.mu.Lock()
	client := c.client
	c.mu.Unlock()
	if client == nil {
		return errNoReach
	}
	resp, err := withTimeout(client, 20*time.Second).Get("https://" + host + "/api/status")
	if err != nil {
		return errNoReach
	}
	defer resp.Body.Close()
	var status struct {
		FirstRunDone *bool `json:"first_run_done"`
	}
	if resp.StatusCode != http.StatusOK || json.NewDecoder(resp.Body).Decode(&status) != nil || status.FirstRunDone == nil {
		return errors.New("That computer didn't answer as " + c.app.name + ". Is " + c.app.name + " open on it?")
	}
	p := &pairing{Host: host, Open: true}
	b, _ := json.Marshal(p)
	if err := os.WriteFile(filepath.Join(c.stateDir, pairedFile), b, 0o600); err != nil {
		return errors.New("This phone couldn't save the computer: " + err.Error())
	}
	c.mu.Lock()
	c.paired = p
	c.mu.Unlock()
	go c.followComputer() // (its node learned, to follow it if it's renamed)
	return nil
}
