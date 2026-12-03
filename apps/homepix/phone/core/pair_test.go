// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// fakeComputer answers /api/phone/pair like homepix: the code "good" pairs once.
func fakeComputer(t *testing.T) (*httptest.Server, *int) {
	t.Helper()
	pairs := 0
	used := false
	srv := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/phone/pair" || r.Method != http.MethodPost {
			http.NotFound(w, r)
			return
		}
		if r.Header.Get("Authorization") != "Bearer good" || used {
			w.WriteHeader(http.StatusForbidden)
			_, _ = w.Write([]byte(`{"detail":"That code isn't valid any more. Show a new one on your computer."}`))
			return
		}
		used = true
		pairs++
		_ = json.NewEncoder(w).Encode(map[string]any{"token": "tok", "phoneId": 4, "name": "pixel"})
	}))
	t.Cleanup(srv.Close)
	return srv, &pairs
}

func testCore(t *testing.T, srv *httptest.Server) *Core {
	t.Helper()
	c := newCore(t.TempDir(), "Pixel", srv.Client())
	c.hostOK = func(string) bool { return true } // (test servers aren't on a tailnet)
	return c
}

func host(srv *httptest.Server) string { return strings.TrimPrefix(srv.URL, "https://") }

func TestPairSavesTheComputerAndToken(t *testing.T) {
	srv, pairs := fakeComputer(t)
	c := testCore(t, srv)
	if c.Paired() {
		t.Fatal("paired before pairing")
	}
	name, err := c.Pair("homepix://pair?host=" + host(srv) + "&code=good")
	if err != nil || name != "pixel" || *pairs != 1 {
		t.Fatalf("Pair = %q, %v (pairs %d)", name, err, *pairs)
	}
	if !c.Paired() {
		t.Fatal("not paired after pairing")
	}
	saved := filepath.Join(c.stateDir, "paired.json")
	info, err := os.Stat(saved)
	if err != nil || info.Mode().Perm() != 0o600 {
		t.Fatalf("paired.json: %v %v", info, err)
	}
	again := newCore(c.stateDir, "Pixel", srv.Client()) // (a new run of the app remembers it)
	again.hostOK = c.hostOK
	if !again.Paired() || again.paired.Token != "tok" || again.paired.Host != host(srv) {
		t.Fatalf("not remembered: %+v", again.paired)
	}
}

func TestAStaleCodeSaysSoAndSavesNothing(t *testing.T) {
	srv, _ := fakeComputer(t)
	c := testCore(t, srv)
	_, err := c.Pair("homepix://pair?host=" + host(srv) + "&code=old")
	if err == nil || err.Error() != "That code isn't valid any more. Show a new one on your computer." {
		t.Fatalf("err = %v", err)
	}
	if c.Paired() {
		t.Fatal("paired with a stale code")
	}
}

func TestOnlyHomePixCodes(t *testing.T) {
	c := newCore(t.TempDir(), "Pixel", http.DefaultClient)
	for _, qr := range []string{"https://example.com", "homepix://pair?host=x", "homepix://pair?code=y", "", "homepix://other?host=x&code=y"} {
		if _, err := c.Pair(qr); err == nil || err.Error() != "That isn't a HomePix code." {
			t.Errorf("Pair(%q) = %v", qr, err)
		}
	}
}

func TestCantReachTheComputer(t *testing.T) {
	c := newCore(t.TempDir(), "Pixel", http.DefaultClient)
	c.hostOK = func(string) bool { return true }
	_, err := c.Pair("homepix://pair?host=127.0.0.1:1&code=good")
	want := "This phone can't reach your computer. Sign in with the Tailscale account your computer uses."
	if err == nil || err.Error() != want {
		t.Fatalf("err = %v", err)
	}
}

func TestHostName(t *testing.T) {
	for in, want := range map[string]string{
		"Meir's Pixel 8": "homepix-meirs-pixel-8",
		"iPhone 15":      "homepix-iphone-15",
		"  ":             "homepix-phone",
		"Zoë—Phone":      "homepix-zo-phone",
	} {
		if got := hostName(in); got != want {
			t.Errorf("hostName(%q) = %q, want %q", in, got, want)
		}
	}
}
