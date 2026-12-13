// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

// fakeDocs answers /api/status like HomeDocs.
func fakeDocs(t *testing.T) *httptest.Server {
	t.Helper()
	srv := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/status" {
			http.NotFound(w, r)
			return
		}
		_, _ = w.Write([]byte(`{"first_run_done":true,"tailnet_url":null}`))
	}))
	t.Cleanup(srv.Close)
	return srv
}

func docsCore(t *testing.T, srv *httptest.Server, dir string) *Core {
	c := newCore(dir, "Pixel", srv.Client())
	c.app = homedocsApp
	c.hostOK = func(string) bool { return true }
	return c
}

func TestConnectRemembersTheComputer(t *testing.T) {
	srv := fakeDocs(t)
	dir := t.TempDir()
	c := docsCore(t, srv, dir)
	if err := c.Connect("homedocs://connect?host=" + host(srv)); err != nil {
		t.Fatal(err)
	}
	again := docsCore(t, srv, dir) // (a new run of the app remembers it, with no token)
	if !again.Paired() || again.computer() != host(srv) || again.paired.Token != "" {
		t.Fatalf("not remembered: %+v", again.paired)
	}
}

func TestConnectOnlyTakesItsOwnCodes(t *testing.T) {
	srv := fakeDocs(t)
	c := docsCore(t, srv, t.TempDir())
	for _, qr := range []string{"homepix://pair?host=" + host(srv) + "&code=x", "homedocs://connect", "https://example.com"} {
		if c.Connect(qr) == nil || c.Paired() {
			t.Errorf("Connect(%q) took it", qr)
		}
	}
}

func TestConnectNeedsHomeDocsThere(t *testing.T) {
	srv, _ := fakeComputer(t) // (HomePix's: no /api/status)
	c := docsCore(t, srv, t.TempDir())
	if c.Connect("homedocs://connect?host="+host(srv)) == nil || c.Paired() {
		t.Fatal("connected to something that isn't HomeDocs")
	}
}

func TestEachAppIsItsOwnDevice(t *testing.T) {
	if deviceHost("homedocs", "Ann's Pixel 8") != "homedocs-anns-pixel-8" || hostName("Ann's Pixel 8") != "homepix-anns-pixel-8" {
		t.Fatal("the tailnet names clash")
	}
}

func TestConnectTakesTheComputersAddressToo(t *testing.T) {
	for qr, want := range map[string]string{
		"homedocs://connect?host=homedocs.tail1.ts.net": "homedocs.tail1.ts.net",
		"https://homedocs.tail1.ts.net/":                "homedocs.tail1.ts.net",
		" https://homedocs.tail1.ts.net ":               "homedocs.tail1.ts.net",
	} {
		if got, err := homedocsApp.connectHost(qr); err != nil || got != want {
			t.Errorf("connectHost(%q) = %q, %v", qr, got, err)
		}
	}
	_, err := homedocsApp.connectHost("https://github.com/someone/home/releases?q=homedocs-android")
	if err == nil || !strings.Contains(err.Error(), "code 2") {
		t.Errorf("the download code: %v", err)
	}
	for _, qr := range []string{"https://example.com/", "https://homedocs.tail1.ts.net:8443/", "homepix://pair?host=a.ts.net&code=x"} {
		if _, err := homedocsApp.connectHost(qr); err == nil {
			t.Errorf("connectHost(%q) took it", qr)
		}
	}
}

func TestHomeViewConnectsWithItsOwnCode(t *testing.T) {
	srv := fakeDocs(t) // (HomeView's /api/status answers the same way)
	c := newCore(t.TempDir(), "Pixel", srv.Client())
	c.app = homeviewApp
	c.hostOK = func(string) bool { return true }
	if c.Connect("homedocs://connect?host="+host(srv)) == nil {
		t.Fatal("HomeView took HomeDocs' code")
	}
	if err := c.Connect("homeview://connect?host=" + host(srv)); err != nil || !c.Paired() {
		t.Fatalf("not connected: %v", err)
	}
	if deviceHost("homeview", "Ann's Pixel 8") != "homeview-anns-pixel-8" {
		t.Fatal("HomeView's tailnet name")
	}
}
