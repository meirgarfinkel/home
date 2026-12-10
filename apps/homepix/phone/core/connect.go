// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"encoding/json"
	"errors"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"time"
)

// app is what a core is for. HomePix pairs (a one-time code gives the phone a token, for sending photos); HomeDocs
// connects: its QR code names the computer, and the page is all it shows (who's asking is Tailscale's to say,
// ADR 0017), so there's no token. Each is its own device on the tailnet (<scheme>-<phone>).
type app struct {
	name   string // shown in messages
	scheme string // the QR codes' scheme, and the tailnet name's start
}

var (
	homepixApp  = app{name: "HomePix", scheme: "homepix"}
	homedocsApp = app{name: "HomeDocs", scheme: "homedocs"}
)

// NewDocs makes the HomeDocs phone app's core: as New, for HomeDocs.
func NewDocs(stateDir, deviceName string) *Core {
	c := newCore(stateDir, deviceName, nil)
	c.app = homedocsApp
	return c
}

// Connect connects to the computer in the scanned QR (homedocs://connect?host=…): it checks HomeDocs answers there
// over Tailscale, then remembers it.
func (c *Core) Connect(qr string) error {
	notACode := errors.New("That isn't a " + c.app.name + " code. On your computer, open " + c.app.name + " → ☰ → Use on your phone.")
	u, err := url.Parse(qr)
	if err != nil || u.Scheme != c.app.scheme || u.Host != "connect" || u.Query().Get("host") == "" {
		return notACode
	}
	host := u.Query().Get("host")
	if !c.hostOK(host) {
		return notACode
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
	return nil
}
