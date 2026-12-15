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

const pairedFile = "paired.json"

// The words the app shows when pairing doesn't work.
var (
	errNotACode  = errors.New("That isn't a HomePix code.")
	errStaleCode = errors.New("That code isn't valid any more. Show a new one on your computer.")
	errNoReach   = errors.New("This phone can't reach your computer. Sign in with the Tailscale account your computer uses.")
)

// pairing is what pairing gave: the computer's tailnet address and this phone's token (kept 0600).
type pairing struct {
	Host  string `json:"host"`
	Token string `json:"token"`
	Name  string `json:"name"`
	Open  bool   `json:"open,omitempty"` // connected (HomeDocs): the page only, no token (connect.go)
	Node  string `json:"node,omitempty"` // the computer's Tailscale node, to follow it when it's renamed (follow.go)
}

func loadPairing(stateDir string) *pairing {
	b, err := os.ReadFile(filepath.Join(stateDir, pairedFile))
	if err != nil {
		return nil
	}
	var p pairing
	if json.Unmarshal(b, &p) != nil || p.Host == "" || (p.Token == "" && !p.Open) {
		return nil
	}
	return &p
}

// Paired says whether this phone is paired with a computer.
func (c *Core) Paired() bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.paired != nil
}

// Pair pairs with the computer in the scanned QR (homepix://pair?host=…&code=…) and returns the phone's name.
func (c *Core) Pair(qr string) (string, error) {
	u, err := url.Parse(qr)
	if err != nil || u.Scheme != "homepix" || u.Host != "pair" || u.Query().Get("host") == "" || u.Query().Get("code") == "" {
		return "", errNotACode
	}
	host, code := u.Query().Get("host"), u.Query().Get("code")
	if !c.hostOK(host) {
		return "", errNotACode
	}
	c.mu.Lock()
	client := c.client
	c.mu.Unlock()
	if client == nil {
		return "", errNoReach
	}
	req, _ := http.NewRequest(http.MethodPost, "https://"+host+"/api/phone/pair", nil)
	req.Header.Set("Authorization", "Bearer "+code)
	client = withTimeout(client, 20*time.Second)
	resp, err := client.Do(req)
	if err != nil {
		return "", errNoReach
	}
	defer resp.Body.Close()
	if resp.StatusCode == http.StatusForbidden {
		return "", errStaleCode
	}
	var got struct {
		Token string `json:"token"`
		Name  string `json:"name"`
	}
	if resp.StatusCode != http.StatusOK || json.NewDecoder(resp.Body).Decode(&got) != nil || got.Token == "" {
		return "", errors.New("Your computer didn't pair. Try again.")
	}
	p := &pairing{Host: host, Token: got.Token, Name: got.Name}
	forgetSent(c.stateDir) // (a new pairing: what the old one was sent says nothing about this computer)
	b, _ := json.Marshal(p)
	if err := os.WriteFile(filepath.Join(c.stateDir, pairedFile), b, 0o600); err != nil {
		return "", errors.New("This phone couldn't save the pairing: " + err.Error())
	}
	c.mu.Lock()
	c.paired = p
	c.mu.Unlock()
	go c.followComputer() // (its node learned, to follow it if it's renamed)
	return got.Name, nil
}

// withTimeout is the client with an overall time limit (for short calls, not for sending).
func withTimeout(c *http.Client, d time.Duration) *http.Client {
	cc := *c
	cc.Timeout = d
	return &cc
}
