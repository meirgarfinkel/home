// SPDX-License-Identifier: AGPL-3.0-or-later

// Tests for the final review's findings (2026-12-03): each one failed before its fix.

package homepixcore

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net"
	"net/http"
	"net/http/cookiejar"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"
)

// #1: the real page asks for /assets/… and /api/… without the secret: after the first visit to the address, a
// cookie lets the web view's later requests through, and the page sees its own paths.
func TestThePagesOwnPathsWorkAfterTheFirstVisit(t *testing.T) {
	_, addr, got, _ := pagedCore(t, ok)
	jar, _ := cookiejar.New(nil)
	view := &http.Client{Jar: jar}
	resp, err := view.Get(addr)
	if err != nil {
		t.Fatal(err)
	}
	body, _ := io.ReadAll(resp.Body)
	resp.Body.Close()
	if string(body) != "ok /" || resp.Request.URL.Path != "/" {
		t.Fatalf("first visit: %q at %s", body, resp.Request.URL.Path)
	}
	base := strings.TrimSuffix(addr[:strings.Index(addr[len("http://"):], "/")+len("http://")], "/")
	for _, path := range []string{"/assets/index-x.js", "/api/me", "/settings"} {
		resp, err := view.Get(base + path)
		if err != nil {
			t.Fatal(err)
		}
		b, _ := io.ReadAll(resp.Body)
		resp.Body.Close()
		if string(b) != "ok "+path {
			t.Errorf("%s: %d %q", path, resp.StatusCode, b)
		}
	}
	if got.last().Header.Get("Cookie") != "" {
		t.Fatal("the web view's cookie reached the computer")
	}
	resp, _ = http.Get(base + "/api/me") // (another app: no cookie)
	resp.Body.Close()
	if resp.StatusCode != http.StatusNotFound {
		t.Fatalf("without the cookie: %d", resp.StatusCode)
	}
}

// #8: only the page's own Origin becomes the computer's; another origin is passed on, for the gatekeeper to refuse.
func TestAForeignOriginIsntDisguised(t *testing.T) {
	_, addr, got, srv := pagedCore(t, ok)
	base := strings.TrimSuffix(addr[:strings.Index(addr[len("http://"):], "/")+len("http://")], "/")
	for origin, want := range map[string]string{base: "https://" + host(srv), "https://evil.example": "https://evil.example"} {
		req, _ := http.NewRequest(http.MethodPost, addr+"api/changes/undo", nil)
		req.Header.Set("Origin", origin)
		resp, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		resp.Body.Close()
		if o := got.last().Header.Get("Origin"); o != want {
			t.Errorf("Origin %s arrived as %s", origin, o)
		}
	}
}

// #2: a QR naming a host outside the tailnet isn't followed, and the core's connections reach only Tailscale
// addresses.
func TestOnlyTailnetHostsArePaired(t *testing.T) {
	c := New(t.TempDir(), "Pixel")
	for _, h := range []string{"evil.example", "homepix.tail1.ts.net.evil.example", "1.2.3.4", "127.0.0.1:47250"} {
		if _, err := c.Pair("homepix://pair?host=" + h + "&code=x"); err == nil || err.Error() != "That isn't a HomePix code." {
			t.Errorf("%s: %v", h, err)
		}
	}
}

type fakeConn struct {
	net.Conn
	remote net.Addr
	closed bool
}

func (f *fakeConn) RemoteAddr() net.Addr { return f.remote }
func (f *fakeConn) Close() error         { f.closed = true; return nil }

func TestConnectionsOutsideTheTailnetAreRefused(t *testing.T) {
	for ip, allowed := range map[string]bool{"100.101.102.103": true, "fd7a:115c:a1e0::1": true, "1.2.3.4": false, "192.168.1.5": false} {
		conn := &fakeConn{remote: &net.TCPAddr{IP: net.ParseIP(ip), Port: 443}}
		dial := tailnetOnly(func(context.Context, string, string) (net.Conn, error) { return conn, nil })
		_, err := dial(context.Background(), "tcp", "x:443")
		if (err == nil) != allowed || (!allowed && !conn.closed) {
			t.Errorf("%s: err %v, closed %v", ip, err, conn.closed)
		}
	}
}

// #3, #18: one run at a time; a second Send while one runs does nothing, and doesn't undo a stop.
func TestOneSendAtATime(t *testing.T) {
	big := pattern(9 << 20)
	files := memFiles{"v.mp4": big}
	pc := newComputer()
	c := sendingCore(t, pc)
	started := make(chan struct{})
	release := make(chan struct{})
	var once sync.Once
	pc.onPut = func() { once.Do(func() { close(started); <-release }) }
	done := make(chan error)
	go func() { done <- c.Send(listOf(files, "v.mp4"), files) }()
	<-started
	if err := c.Send(listOf(files, "v.mp4"), files); err != nil {
		t.Fatalf("second Send: %v", err)
	}
	c.StopSending()
	close(release)
	if err := <-done; err != nil {
		t.Fatal(err)
	}
	if n := len(pc.received[shaOf(big)]); n != chunkSize {
		t.Fatalf("the stop was lost: %d bytes sent", n)
	}
}

// #4: a file the computer refuses as damaged or unacceptable (it changed after it was read) is skipped; the run
// goes on with the others.
func TestARefusedFileIsSkipped(t *testing.T) {
	files := memFiles{"a.jpg": pattern(1000), "b.jpg": pattern(900)}
	pc := newComputer()
	c := sendingCore(t, pc)
	bad := shaOf(files["a.jpg"])
	inner := pc.ServeHTTP
	srv := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method == http.MethodPut && strings.HasSuffix(r.URL.Path, bad) {
			w.WriteHeader(http.StatusUnprocessableEntity)
			return
		}
		inner(w, r)
	})
	c.client = serveWith(t, c, srv)
	if err := c.Send(listOf(files, "a.jpg", "b.jpg"), files); err != nil {
		t.Fatalf("the run stopped: %v", err)
	}
	if len(pc.received[shaOf(files["b.jpg"])]) != 900 {
		t.Fatal("b wasn't sent")
	}
}

// #5: a file longer than listed (still being written) isn't sent cut short.
func TestAGrowingFileWaits(t *testing.T) {
	files := memFiles{"v.mp4": pattern(3000)}
	list := `[{"key":"v.mp4","path":"Camera/v.mp4","size":2000,"time":1}]`
	pc := newComputer()
	c := sendingCore(t, pc)
	if err := c.Send(list, files); err != nil {
		t.Fatal(err)
	}
	if len(pc.received) != 0 {
		t.Fatal("a growing file was sent cut short")
	}
}

// #6: a stopped run's fingerprints are kept: the next run doesn't read whole files again before asking.
func TestFingerprintsAreKeptAcrossRuns(t *testing.T) {
	files := &countingFiles{memFiles: memFiles{"a.jpg": pattern(3 << 20), "b.jpg": pattern(2 << 20)}}
	pc := newComputer()
	c := sendingCore(t, pc)
	pc.onPut = func() { c.StopSending() }
	list := listOf(files.memFiles, "a.jpg", "b.jpg")
	if err := c.Send(list, files); err != nil {
		t.Fatal(err)
	}
	pc.onPut = nil
	files.reads = 0
	if err := c.Send(list, files); err != nil {
		t.Fatal(err)
	}
	// a.jpg was sent whole the first time (one chunk); b.jpg: 1 grown-check read, then its chunk; no hashing reads
	if files.reads > 2 {
		t.Fatalf("%d reads on the second run", files.reads)
	}
}

// #7: pairing again (a new computer) or signing out forgets what was sent to the old one.
func TestPairingAgainForgetsWhatWasSent(t *testing.T) {
	files := memFiles{"a.jpg": pattern(1000)}
	pc := newComputer()
	c := sendingCore(t, pc)
	if err := c.Send(listOf(files, "a.jpg"), files); err != nil {
		t.Fatal(err)
	}
	srv, _ := fakeComputer(t)
	c.client = srv.Client()
	c.hostOK = func(string) bool { return true }
	if _, err := c.Pair("homepix://pair?host=" + host(srv) + "&code=good"); err != nil {
		t.Fatal(err)
	}
	s, _ := openSent(c.stateDir)
	defer s.close()
	if s.has("a.jpg", "Camera/a.jpg", 1000, 1714557600) {
		t.Fatal("the new computer would never get a.jpg")
	}
}

// #17: an answer that doesn't move forward ends the file, not loops.
func TestNoProgressDoesntLoop(t *testing.T) {
	files := memFiles{"a.jpg": pattern(1000), "b.jpg": pattern(500)}
	pc := newComputer()
	c := sendingCore(t, pc)
	stuck := shaOf(files["a.jpg"])
	inner := pc.ServeHTTP
	puts := 0
	srv := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method == http.MethodPut && strings.HasSuffix(r.URL.Path, stuck) {
			puts++
			_ = json.NewEncoder(w).Encode(map[string]any{"received": 0})
			return
		}
		inner(w, r)
	})
	c.client = serveWith(t, c, srv)
	finished := make(chan error)
	go func() { finished <- c.Send(listOf(files, "a.jpg", "b.jpg"), files) }()
	select {
	case <-finished:
	case <-time.After(5 * time.Second):
		c.StopSending()
		t.Fatalf("looping: %d PUTs", puts)
	}
	if len(pc.received[shaOf(files["b.jpg"])]) != 500 {
		t.Fatal("b wasn't sent")
	}
}

// #11: after signing out, the page's server is gone (no panic on a nil pairing).
func TestSignOutClosesThePage(t *testing.T) {
	c, addr, _, _ := pagedCore(t, ok)
	if err := c.SignOut(); err != nil {
		t.Fatal(err)
	}
	if _, err := http.Get(addr); err == nil {
		t.Fatal("the page still answers after signing out")
	}
}

// #16: Fetch keeps its file in the core's own share folder; nothing else is touched.
func TestFetchUsesItsOwnFolder(t *testing.T) {
	c, _, _, _ := pagedCore(t, func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Disposition", `attachment; filename="IMG_7.jpg"`)
		_, _ = w.Write([]byte("seven"))
	})
	keep := filepath.Join(c.stateDir, "keep.txt")
	_ = os.WriteFile(keep, []byte("x"), 0o600)
	out, err := c.Fetch("7")
	if err != nil {
		t.Fatal(err)
	}
	var got struct{ Path string }
	_ = json.Unmarshal([]byte(out), &got)
	if filepath.Dir(got.Path) != filepath.Join(c.stateDir, "share") {
		t.Fatalf("fetched into %s", got.Path)
	}
	if _, err := os.Stat(keep); err != nil {
		t.Fatal("Fetch removed something of the core's")
	}
}

// serveWith points the core at a new test server running h (keeping its pairing's token).
func serveWith(t *testing.T, c *Core, h http.Handler) *http.Client {
	t.Helper()
	srv := newTLS(t, h)
	c.paired = &pairing{Host: host(srv), Token: "tok"}
	return srv.Client()
}

var _ = errors.New
