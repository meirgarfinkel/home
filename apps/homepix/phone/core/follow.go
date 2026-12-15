// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"time"
)

// A computer renamed on the tailnet (homeview-1 to homeview, in Tailscale's admin page) is the same Tailscale node
// under a new name, and the name the phone kept no longer answers. The phone keeps the node with the name, and
// when the page can't reach the computer it looks the node up and follows it to its new name. A pairing made
// before the node was kept finds the computer as the one online device in its tailnet named as the app
// (homeview, homeview-2), or else stays as it is (the person scans the code again).

// peer is another device on the tailnet: its node, its name (homeview.<tailnet>.ts.net) and whether it's online.
type peer struct {
	ID     string
	Name   string
	Online bool
}

const followEvery = 5 * time.Second

func (c *Core) tailnetPeers() ([]peer, error) {
	if c.peers != nil {
		return c.peers()
	}
	c.mu.Lock()
	ts := c.ts
	c.mu.Unlock()
	if ts == nil {
		return nil, errors.New("Tailscale isn't running")
	}
	lc, err := ts.LocalClient()
	if err != nil {
		return nil, err
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	st, err := lc.Status(ctx)
	if err != nil {
		return nil, err
	}
	var out []peer
	for _, p := range st.Peer {
		out = append(out, peer{ID: string(p.ID), Name: strings.TrimSuffix(p.DNSName, "."), Online: p.Online})
	}
	return out, nil
}

// nodeOf is the node named host, or "".
func nodeOf(peers []peer, host string) string {
	for _, p := range peers {
		if strings.EqualFold(p.Name, host) {
			return p.ID
		}
	}
	return ""
}

// followComputer looks the paired computer up on the tailnet: it learns its node, or follows it to a new name
// (saved). It says whether the name changed.
func (c *Core) followComputer() bool {
	c.mu.Lock()
	p := c.paired
	c.followed = time.Now()
	c.mu.Unlock()
	if p == nil {
		return false
	}
	peers, err := c.tailnetPeers()
	if err != nil {
		return false
	}
	next := *p
	if id := nodeOf(peers, p.Host); id != "" {
		next.Node = id // (still there: only learn its node)
	} else if p.Node != "" {
		for _, q := range peers {
			if q.ID == p.Node && q.Name != "" {
				next.Host = q.Name
			}
		}
	} else if q := c.namedAsTheApp(peers, p.Host); q != nil {
		next.Host, next.Node = q.Name, q.ID
	}
	if next == *p {
		return false
	}
	c.mu.Lock()
	if c.paired != p { // (paired again meanwhile)
		c.mu.Unlock()
		return false
	}
	c.paired = &next
	c.mu.Unlock()
	if b, err := json.Marshal(next); err == nil {
		_ = os.WriteFile(filepath.Join(c.stateDir, pairedFile), b, 0o600)
	}
	return next.Host != p.Host
}

// namedAsTheApp is the one online device in host's tailnet named as the app (homeview, homeview-2), or nil.
func (c *Core) namedAsTheApp(peers []peer, host string) *peer {
	_, tailnet, ok := strings.Cut(host, ".")
	if !ok {
		return nil
	}
	named := regexp.MustCompile(`^` + regexp.QuoteMeta(c.app.scheme) + `(-\d+)?$`)
	var found *peer
	for i, q := range peers {
		label, rest, _ := strings.Cut(strings.ToLower(q.Name), ".")
		if !q.Online || rest != strings.ToLower(tailnet) || !named.MatchString(label) {
			continue
		}
		if found != nil {
			return nil // (two: not a guess to make)
		}
		found = &peers[i]
	}
	return found
}

// followSoon is followComputer at most every few seconds (the page's requests fail together).
func (c *Core) followSoon() bool {
	c.mu.Lock()
	recent := time.Since(c.followed) < followEvery
	c.mu.Unlock()
	return !recent && c.followComputer()
}
