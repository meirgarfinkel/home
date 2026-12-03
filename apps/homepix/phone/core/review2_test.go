// SPDX-License-Identifier: AGPL-3.0-or-later

// Tests for the second review's findings (2026-12-03): each one failed before its fix.

package homepixcore

import (
	"encoding/json"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
)

// #4: two files with one place (IMG numbers repeat; an iPhone's "<year>/<name>") are both remembered: the next
// run reads neither.
func TestTwoFilesOnOnePlaceAreBothRemembered(t *testing.T) {
	files := &countingFiles{memFiles: memFiles{"a": pattern(1000), "b": pattern(1200)}}
	list := `[{"key":"a","path":"2024/IMG_1.jpg","size":1000,"time":1},{"key":"b","path":"2024/IMG_1.jpg","size":1200,"time":1}]`
	pc := newComputer()
	c := sendingCore(t, pc)
	if err := c.Send(list, files); err != nil {
		t.Fatal(err)
	}
	files.reads = 0
	if err := c.Send(list, files); err != nil {
		t.Fatal(err)
	}
	if files.reads != 0 {
		t.Fatalf("%d reads on the second run", files.reads)
	}
}

// #10: a file the computer refuses as changed (same size and time, new bytes) is fingerprinted again next run,
// not sent again with the old fingerprint.
func TestAFileRefusedAsChangedIsReadAgain(t *testing.T) {
	files := memFiles{"a.jpg": pattern(1000)}
	pc := newComputer()
	c := sendingCore(t, pc)
	old := shaOf(files["a.jpg"])
	inner := pc.ServeHTTP
	c.client = serveWith(t, c, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method == http.MethodPut && strings.HasSuffix(r.URL.Path, old) {
			w.WriteHeader(http.StatusBadRequest)
			return
		}
		inner(w, r)
	}))
	list := listOf(files, "a.jpg")
	if err := c.Send(list, files); err != nil {
		t.Fatal(err)
	}
	changed := make([]byte, 1000)
	copy(changed, files["a.jpg"])
	changed[0] ^= 0xff
	files["a.jpg"] = changed
	if err := c.Send(list, files); err != nil {
		t.Fatal(err)
	}
	if len(pc.received[shaOf(changed)]) != 1000 {
		t.Fatal("the changed file wasn't sent as it is now")
	}
}

// #2: a Send while a stopped run is finishing its chunk waits for it and then runs (opening the app replaces the
// background job: its stop mustn't leave nothing sending).
func TestASendAfterAStopWaitsAndRuns(t *testing.T) {
	big := pattern(9 << 20)
	files := memFiles{"v.mp4": big, "b.jpg": pattern(700)}
	pc := newComputer()
	c := sendingCore(t, pc)
	started := make(chan struct{})
	release := make(chan struct{})
	var once sync.Once
	pc.onPut = func() { once.Do(func() { close(started); <-release }) }
	first := make(chan error)
	go func() { first <- c.Send(listOf(files, "v.mp4"), files) }()
	<-started
	c.StopSending()
	second := make(chan error)
	go func() { second <- c.Send(listOf(files, "v.mp4", "b.jpg"), files) }()
	close(release)
	if err := <-first; err != nil {
		t.Fatal(err)
	}
	if err := <-second; err != nil {
		t.Fatal(err)
	}
	if len(pc.received[shaOf(big)]) != len(big) || len(pc.received[shaOf(files["b.jpg"])]) != 700 {
		t.Fatalf("the second run didn't send: %d, %d", len(pc.received[shaOf(big)]), len(pc.received[shaOf(files["b.jpg"])]))
	}
}

var _ = json.Marshal

// On a phone, Tailscale's own logs had nowhere to go (no $HOME, the working folder "/"), and it panicked at
// start: they go in the core's state folder.
func TestTailscaleLogsHaveAFolder(t *testing.T) {
	dir := t.TempDir()
	t.Setenv("TS_LOGS_DIR", "")
	t.Setenv("HOME", "")
	prepareEnv(dir)
	if got := os.Getenv("TS_LOGS_DIR"); got != filepath.Join(dir, "logs") {
		t.Fatalf("TS_LOGS_DIR %q", got)
	}
	if fi, err := os.Stat(filepath.Join(dir, "logs")); err != nil || !fi.IsDir() {
		t.Fatal("no logs folder")
	}
	if os.Getenv("HOME") != dir {
		t.Fatalf("HOME %q", os.Getenv("HOME"))
	}
}

// Opening the address again (the app reloads the page) still lands on the page's own paths: the page doesn't know
// the secret path, and showed nothing there.
func TestOpeningTheAddressAgainLandsOnThePage(t *testing.T) {
	_, addr, _, _ := pagedCore(t, ok)
	view := webView(t)
	for i := 0; i < 2; i++ {
		resp, err := view.Get(addr)
		if err != nil {
			t.Fatal(err)
		}
		resp.Body.Close()
		if resp.Request.URL.Path != "/" {
			t.Fatalf("visit %d ended at %s", i+1, resp.Request.URL.Path)
		}
	}
}

// The page keeps its port from one start of the app to the next: the web view keeps what it downloaded (the
// thumbnails) per address, so a new port each start downloaded every thumbnail again.
func TestThePageKeepsItsPortAcrossStarts(t *testing.T) {
	c, addr, _, srv := pagedCore(t, ok)
	c.Stop()
	again := newCore(c.stateDir, "Pixel", srv.Client())
	again.paired = c.paired
	addr2, err := again.PageAddress()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(again.Stop)
	port := func(a string) string { u, _ := url.Parse(a); return u.Port() }
	if port(addr2) != port(addr) {
		t.Fatalf("port %s, then %s", port(addr), port(addr2))
	}
}
