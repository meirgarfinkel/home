// SPDX-License-Identifier: AGPL-3.0-or-later
package homepixcore

import (
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

const thumbName = "cc1ff03ded6c722fc2f350ebdbd86e0465c47824-256.webp"

func thumbs(w http.ResponseWriter, r *http.Request) {
	if strings.Contains(r.URL.Path, "missing") || strings.HasSuffix(r.URL.Path, "0000000000000000000000000000000000000000-256.webp") {
		http.NotFound(w, r)
		return
	}
	w.Header().Set("Content-Type", "image/webp")
	w.Header().Set("Cache-Control", "public, max-age=31536000, immutable")
	_, _ = io.WriteString(w, "webp of "+r.URL.Path)
}

func asked(got *seen, path string) int {
	got.mu.Lock()
	defer got.mu.Unlock()
	n := 0
	for _, r := range got.reqs {
		if r.URL.Path == path {
			n++
		}
	}
	return n
}

func get(t *testing.T, view *http.Client, url string) (int, string, http.Header) {
	t.Helper()
	resp, err := view.Get(url)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	b, _ := io.ReadAll(resp.Body)
	return resp.StatusCode, string(b), resp.Header
}

// The phone keeps the thumbnails itself: the web view's own cache is small and the photos opened push them out,
// so each start of the app fetched them all again over Tailscale.
func TestAThumbnailComesFromThePhoneTheSecondTime(t *testing.T) {
	_, addr, got, _ := pagedCore(t, thumbs)
	view := webView(t)
	get(t, view, addr)
	base := strings.TrimSuffix(addr, "/"+strings.Split(strings.TrimPrefix(addr, "http://"), "/")[1]+"/")
	for i := 0; i < 2; i++ {
		code, body, h := get(t, view, base+"/thumbs/"+thumbName)
		if code != 200 || body != "webp of /thumbs/"+thumbName {
			t.Fatalf("visit %d: %d %q", i+1, code, body)
		}
		if h.Get("Content-Type") != "image/webp" || !strings.Contains(h.Get("Cache-Control"), "immutable") {
			t.Fatalf("visit %d headers: %v", i+1, h)
		}
	}
	if n := asked(got, "/thumbs/"+thumbName); n != 1 {
		t.Fatalf("the computer was asked %d times", n)
	}
}

func TestOnlyThumbnailsThatCameAreKept(t *testing.T) {
	_, addr, got, _ := pagedCore(t, thumbs)
	view := webView(t)
	get(t, view, addr)
	base := strings.TrimSuffix(addr, "/"+strings.Split(strings.TrimPrefix(addr, "http://"), "/")[1]+"/")
	for _, p := range []string{"/thumbs/0000000000000000000000000000000000000000-256.webp", "/thumbs/../secret", "/thumbs/missing.webp"} {
		for i := 0; i < 2; i++ {
			get(t, view, base+p)
		}
	}
	if n := asked(got, "/thumbs/0000000000000000000000000000000000000000-256.webp"); n != 2 {
		t.Fatalf("a refused thumbnail was kept (asked %d times)", n)
	}
}

func TestTheKeptThumbnailsStayUnderTheirLimit(t *testing.T) {
	dir := t.TempDir()
	tc := &thumbCache{dir: dir, limit: 100}
	for i, name := range []string{"a", "b", "c", "d"} {
		p := filepath.Join(dir, name)
		if err := os.WriteFile(p, make([]byte, 40), 0o600); err != nil {
			t.Fatal(err)
		}
		old := time.Now().Add(time.Duration(i-10) * time.Minute)
		_ = os.Chtimes(p, old, old)
	}
	tc.prune()
	left, _ := os.ReadDir(dir)
	names := []string{}
	for _, e := range left {
		names = append(names, e.Name())
	}
	if strings.Join(names, ",") != "c,d" {
		t.Fatalf("left %v (the least recently used go first)", names)
	}
}
