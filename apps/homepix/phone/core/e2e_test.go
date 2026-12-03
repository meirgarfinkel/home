// SPDX-License-Identifier: AGPL-3.0-or-later

//go:build homepix_e2e

// Run by apps/homepix/server/tests/test_phone_core_e2e.py against a real homepix: the core pairs with the code
// it was given, sends the photos named, reaches the page through its forwarder (a POST passes the gatekeeper's
// Origin check), and fetches an original for Share. Tailscale is stood in for by a transport that goes to the
// server on localhost with the helper's headers, as the real helper adds them.

package homepixcore

import (
	"encoding/json"
	"io"
	"net/http"
	"net/http/cookiejar"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"
)

// asTheHelper sends every request to homepix on localhost, as the Tailscale helper would forward it.
type asTheHelper struct{ port, host, secret string }

func (h asTheHelper) RoundTrip(r *http.Request) (*http.Response, error) {
	r = r.Clone(r.Context())
	r.URL.Scheme, r.URL.Host = "http", "127.0.0.1:"+h.port
	r.Host = h.host
	r.Header.Set("Home-User-Login", url.QueryEscape("zoe@example.com"))
	r.Header.Set("Home-User-Name", "Zoe")
	r.Header.Set("Home-Device", "homepix-pixel")
	r.Header.Set("Home-Helper-Secret", h.secret)
	return http.DefaultTransport.RoundTrip(r)
}

func TestAgainstHomepix(t *testing.T) {
	env := func(k string) string {
		v := os.Getenv(k)
		if v == "" {
			t.Fatalf("%s isn't set", k)
		}
		return v
	}
	c := newCore(t.TempDir(), "pixel", &http.Client{Transport: asTheHelper{env("E2E_PORT"), env("E2E_HOST"), env("E2E_SECRET")}})
	c.hostOK = func(string) bool { return true }
	name, err := c.Pair(env("E2E_QR"))
	if err != nil || name != "pixel" {
		t.Fatalf("Pair: %q %v", name, err)
	}

	var paths []string
	_ = json.Unmarshal([]byte(env("E2E_PHOTOS")), &paths)
	var list []listed
	files := memFiles{}
	for _, p := range paths {
		b, err := os.ReadFile(p)
		if err != nil {
			t.Fatal(err)
		}
		files[p] = b
		list = append(list, listed{Key: p, Path: "Camera/" + filepath.Base(p), Size: int64(len(b)), Time: 1714557600})
	}
	lb, _ := json.Marshal(list)
	if err := c.Send(string(lb), files); err != nil {
		t.Fatalf("Send: %v", err)
	}

	addr, err := c.PageAddress()
	if err != nil {
		t.Fatal(err)
	}
	defer c.Stop()
	jar, _ := cookiejar.New(nil)
	view := &http.Client{Jar: jar} // (as the app's web view: keeps the first visit's cookie)
	resp, err := view.Get(addr)
	if err != nil {
		t.Fatal(err)
	}
	page, _ := io.ReadAll(resp.Body)
	resp.Body.Close()
	base := addr[:strings.Index(addr[len("http://"):], "/")+len("http://")]
	if os.Getenv("E2E_PAGE") == "1" { // (the built page is there: it and everything it loads come through)
		if !strings.Contains(string(page), "<div id=\"root\"") {
			t.Fatalf("the page: %.200s", page)
		}
		for _, m := range regexp.MustCompile(`(?:src|href)="(/[^"]+)"`).FindAllStringSubmatch(string(page), -1) {
			r, err := view.Get(strings.TrimSuffix(base, "/") + m[1])
			if err != nil || r.StatusCode != http.StatusOK {
				t.Fatalf("%s: %v %v", m[1], r, err)
			}
			r.Body.Close()
		}
	}
	resp, err = view.Get(strings.TrimSuffix(base, "/") + "/api/me")
	if err != nil {
		t.Fatal(err)
	}
	me, _ := io.ReadAll(resp.Body)
	resp.Body.Close()
	if !strings.Contains(string(me), `"kind":"tailnet"`) {
		t.Fatalf("/api/me through the page: %s", me)
	}
	req, _ := http.NewRequest(http.MethodPost, strings.TrimSuffix(base, "/")+"/api/changes/undo", nil)
	req.Header.Set("Origin", strings.TrimSuffix(base, "/")) // (what the web view sends: made the computer's)
	resp, err = view.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	body, _ := io.ReadAll(resp.Body)
	resp.Body.Close()
	if resp.StatusCode == http.StatusForbidden {
		t.Fatalf("a POST from the page was refused: %s", body)
	}

	out, err := c.Fetch(env("E2E_ITEM"))
	if err != nil {
		t.Fatalf("Fetch: %v", err)
	}
	var got struct{ Path, Type string }
	_ = json.Unmarshal([]byte(out), &got)
	if info, err := os.Stat(got.Path); err != nil || info.Size() == 0 || !strings.HasPrefix(got.Type, "image/") {
		t.Fatalf("Fetch gave %+v (%v)", got, err)
	}
}
