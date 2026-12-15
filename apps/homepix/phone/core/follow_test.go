// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"io"
	"net/http"
	"strings"
	"testing"
)

func viewCore(t *testing.T, p *pairing, peers ...peer) *Core {
	t.Helper()
	c := newCore(t.TempDir(), "Pixel", http.DefaultClient)
	c.app = homeviewApp
	c.paired = p
	c.peers = func() ([]peer, error) { return peers, nil }
	return c
}

func TestARenamedComputerIsFollowedByItsNode(t *testing.T) {
	c := viewCore(t, &pairing{Host: "homeview-1.tail1.ts.net", Open: true, Node: "n1"},
		peer{ID: "n2", Name: "homeview-2.tail1.ts.net", Online: true},
		peer{ID: "n1", Name: "homeview.tail1.ts.net", Online: true})
	if !c.followComputer() || c.computer() != "homeview.tail1.ts.net" {
		t.Fatalf("followed to %q", c.computer())
	}
	if got := loadPairing(c.stateDir); got == nil || got.Host != "homeview.tail1.ts.net" || got.Node != "n1" {
		t.Fatalf("saved %+v", got)
	}
	if c.followComputer() {
		t.Fatal("nothing changed, yet it followed")
	}
}

func TestAnOldPairingFindsTheOneComputerNamedAsTheApp(t *testing.T) {
	c := viewCore(t, &pairing{Host: "homeview-1.tail1.ts.net", Open: true},
		peer{ID: "p", Name: "homeview-pixel.tail1.ts.net", Online: true}, // (a phone)
		peer{ID: "d", Name: "homedocs.tail1.ts.net", Online: true},
		peer{ID: "n1", Name: "homeview.tail1.ts.net", Online: true})
	if !c.followComputer() || c.computer() != "homeview.tail1.ts.net" || c.paired.Node != "n1" {
		t.Fatalf("followed to %+v", c.paired)
	}
}

func TestAnOldPairingDoesntGuessBetweenTwo(t *testing.T) {
	c := viewCore(t, &pairing{Host: "homeview-1.tail1.ts.net", Open: true},
		peer{ID: "a", Name: "homeview.tail1.ts.net", Online: true},
		peer{ID: "b", Name: "homeview-2.tail1.ts.net", Online: true})
	if c.followComputer() || c.computer() != "homeview-1.tail1.ts.net" {
		t.Fatalf("guessed %q", c.computer())
	}
}

func TestAnOldPairingStaysInItsTailnetAndSeesOnlyOnlineComputers(t *testing.T) {
	c := viewCore(t, &pairing{Host: "homeview-1.tail1.ts.net", Open: true},
		peer{ID: "a", Name: "homeview.other.ts.net", Online: true},
		peer{ID: "b", Name: "homeview.tail1.ts.net", Online: false})
	if c.followComputer() {
		t.Fatalf("followed to %q", c.computer())
	}
}

func TestTheNameStillThereIsKeptAndItsNodeLearned(t *testing.T) {
	c := viewCore(t, &pairing{Host: "homeview.tail1.ts.net", Open: true}, peer{ID: "n1", Name: "homeview.tail1.ts.net", Online: true})
	if c.followComputer() || c.paired.Node != "n1" {
		t.Fatalf("pairing %+v", c.paired)
	}
}

func TestAComputerThatDoesntAnswerIsSaidInWords(t *testing.T) {
	c, addr, _, srv := pagedCore(t, ok)
	c.app = homeviewApp
	srv.Close()
	resp, err := webView(t).Get(addr)
	if err != nil {
		t.Fatal(err)
	}
	b, _ := io.ReadAll(resp.Body)
	_ = resp.Body.Close()
	if resp.StatusCode != http.StatusBadGateway || !strings.Contains(string(b), "HomeView isn't answering") || !strings.Contains(resp.Header.Get("Content-Type"), "text/html") {
		t.Fatalf("%d %q", resp.StatusCode, b)
	}
}
