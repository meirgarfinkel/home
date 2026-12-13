// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"bufio"
	"bytes"
	"io"
	"net"
	"net/http"
	"net/http/cookiejar"
	"net/http/httptest"
	"net/url"
	"strings"
	"sync"
	"testing"
	"time"
)

// seen is what the fake computer was sent, last request first.
type seen struct {
	mu   sync.Mutex
	reqs []*http.Request
}

func (s *seen) last() *http.Request {
	s.mu.Lock()
	defer s.mu.Unlock()
	if len(s.reqs) == 0 {
		return nil
	}
	return s.reqs[len(s.reqs)-1]
}

// pagedCore is a paired core whose computer is a test server answering the page's requests.
func pagedCore(t *testing.T, handler http.HandlerFunc) (*Core, string, *seen, *httptest.Server) {
	t.Helper()
	got := &seen{}
	srv := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		got.mu.Lock()
		got.reqs = append(got.reqs, r.Clone(r.Context()))
		got.mu.Unlock()
		handler(w, r)
	}))
	t.Cleanup(srv.Close)
	c := newCore(t.TempDir(), "Pixel", srv.Client())
	c.paired = &pairing{Host: host(srv), Token: "tok", Name: "pixel"}
	addr, err := c.PageAddress()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(c.Stop)
	return c, addr, got, srv
}

func ok(w http.ResponseWriter, r *http.Request) { _, _ = io.WriteString(w, "ok "+r.URL.Path) }

// webView is a client like the app's web view: it keeps cookies and follows the first visit's redirect.
func webView(t *testing.T) *http.Client {
	t.Helper()
	jar, _ := cookiejar.New(nil)
	return &http.Client{Jar: jar}
}

func TestThePageAddressIsLocalWithASecret(t *testing.T) {
	_, addr, _, _ := pagedCore(t, ok)
	if !strings.HasPrefix(addr, "http://127.0.0.1:") || strings.Count(addr, "/") != 4 || !strings.HasSuffix(addr, "/") {
		t.Fatalf("address %q", addr)
	}
}

func TestWithoutTheSecretNothingReachesTheComputer(t *testing.T) {
	_, addr, got, _ := pagedCore(t, ok)
	base := addr[:strings.Index(addr[len("http://"):], "/")+len("http://")]
	for _, path := range []string{"/", "/api/me", "/wrong/api/me"} {
		resp, err := http.Get(base + path)
		if err != nil {
			t.Fatal(err)
		}
		resp.Body.Close()
		if resp.StatusCode != http.StatusNotFound {
			t.Errorf("%s: %d", path, resp.StatusCode)
		}
	}
	if got.last() != nil {
		t.Fatal("the computer was reached without the secret")
	}
}

func TestThePageReachesTheComputerAsItself(t *testing.T) {
	_, addr, got, srv := pagedCore(t, ok)
	resp, err := webView(t).Get(addr + "api/me?x=1")
	if err != nil {
		t.Fatal(err)
	}
	body, _ := io.ReadAll(resp.Body)
	resp.Body.Close()
	if string(body) != "ok /api/me" {
		t.Fatalf("body %q", body)
	}
	r := got.last()
	if r.Host != host(srv) || r.URL.RawQuery != "x=1" {
		t.Fatalf("host %q query %q", r.Host, r.URL.RawQuery)
	}
}

func TestAPostFromThePageCarriesTheComputersOrigin(t *testing.T) {
	_, addr, got, srv := pagedCore(t, ok)
	req, _ := http.NewRequest(http.MethodPost, addr+"api/item/3/delete", nil)
	req.Header.Set("Origin", strings.TrimSuffix(addr[:strings.Index(addr[len("http://"):], "/")+len("http://")], "/"))
	req.Header.Set("Authorization", "Bearer stolen")
	req.Header.Set("Home-User-Login", "someone")
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	r := got.last()
	if r.Header.Get("Origin") != "https://"+host(srv) {
		t.Fatalf("Origin %q", r.Header.Get("Origin"))
	}
	if r.Header.Get("Authorization") != "" || r.Header.Get("Home-User-Login") != "" {
		t.Fatal("the web view's own Authorization or identity headers reached the computer")
	}
}

func TestRangesPassThrough(t *testing.T) {
	data := bytes.Repeat([]byte("0123456789"), 100)
	_, addr, _, _ := pagedCore(t, func(w http.ResponseWriter, r *http.Request) {
		http.ServeContent(w, r, "v.mp4", zeroTime, bytes.NewReader(data))
	})
	req, _ := http.NewRequest(http.MethodGet, addr+"media/1/video", nil)
	req.Header.Set("Range", "bytes=0-9")
	view := webView(t)
	if r, err := view.Get(addr); err == nil {
		r.Body.Close()
	}
	resp, err := view.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	body, _ := io.ReadAll(resp.Body)
	resp.Body.Close()
	if resp.StatusCode != http.StatusPartialContent || string(body) != "0123456789" {
		t.Fatalf("%d %q", resp.StatusCode, body)
	}
}

func TestBigAnswersStream(t *testing.T) {
	const size = 50 << 20
	_, addr, _, _ := pagedCore(t, func(w http.ResponseWriter, r *http.Request) {
		chunk := make([]byte, 1<<20)
		for i := 0; i < size>>20; i++ {
			_, _ = w.Write(chunk)
		}
	})
	resp, err := webView(t).Get(addr + "media/1/download")
	if err != nil {
		t.Fatal(err)
	}
	n, _ := io.Copy(io.Discard, resp.Body)
	resp.Body.Close()
	if n != size {
		t.Fatalf("got %d bytes", n)
	}
}

func TestRedirectsToTheComputerStayInThePage(t *testing.T) {
	_, addr, _, srv := pagedCore(t, func(w http.ResponseWriter, r *http.Request) {
		http.Redirect(w, r, "https://"+r.Host+"/settings", http.StatusFound)
	})
	_ = srv
	view := webView(t)
	if r, err := view.Get(addr + "x"); err == nil {
		r.Body.Close()
	}
	view.CheckRedirect = func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }
	base := strings.TrimSuffix(addr[:strings.Index(addr[len("http://"):], "/")+len("http://")], "/")
	resp, err := view.Get(base + "/old")
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	secret := addr[strings.Index(addr[len("http://"):], "/")+len("http://"):]
	_ = secret
	if resp.Header.Get("Location") != "/settings" {
		t.Fatalf("Location %q, want /settings", resp.Header.Get("Location"))
	}
}

func TestNotPairedHasNoPage(t *testing.T) {
	c := newCore(t.TempDir(), "Pixel", http.DefaultClient)
	if _, err := c.PageAddress(); err == nil {
		t.Fatal("a page address before pairing")
	}
}

// HomeView's live picture is a WebSocket: the page's way in passes the upgrade on (over HTTP/1, even to a computer
// that speaks HTTP/2), with the computer's own Origin, and then both ways as they come.
func TestAWebSocketPassesThrough(t *testing.T) {
	var origin string
	srv := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Upgrade") != "websocket" {
			http.Error(w, "not an upgrade", http.StatusBadRequest)
			return
		}
		origin = r.Header.Get("Origin")
		conn, rw, err := http.NewResponseController(w).Hijack()
		if err != nil {
			return
		}
		defer conn.Close()
		_, _ = rw.WriteString("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n\r\n")
		_ = rw.Flush()
		line, _ := rw.ReadString('\n')
		_, _ = rw.WriteString("echo " + line)
		_ = rw.Flush()
	}))
	srv.EnableHTTP2 = true
	srv.StartTLS()
	t.Cleanup(srv.Close)
	c := newCore(t.TempDir(), "Pixel", srv.Client())
	c.app = homeviewApp
	c.paired = &pairing{Host: host(srv), Open: true}
	addr, err := c.PageAddress()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(c.Stop)
	u, _ := url.Parse(addr)
	conn, err := net.Dial("tcp", u.Host)
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	_ = conn.SetDeadline(time.Now().Add(10 * time.Second))
	// (the web view sends the cookie the page's first visit kept: the secret)
	secret := strings.Trim(strings.TrimPrefix(u.Path, "/"), "/")
	_, _ = io.WriteString(conn, "GET /api/cameras/cam-1/live HTTP/1.1\r\nHost: "+u.Host+
		"\r\nCookie: "+pageCookie+"="+secret+"\r\nOrigin: http://"+u.Host+"\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"+
		"Sec-WebSocket-Version: 13\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n")
	br := bufio.NewReader(conn)
	resp, err := http.ReadResponse(br, nil)
	if err != nil {
		t.Fatal(err)
	}
	if resp.StatusCode != http.StatusSwitchingProtocols {
		t.Fatalf("status %d", resp.StatusCode)
	}
	_, _ = io.WriteString(conn, "hello\n")
	back, _ := br.ReadString('\n')
	if back != "echo hello\n" {
		t.Fatalf("got %q", back)
	}
	if origin != "https://"+host(srv) {
		t.Fatalf("Origin %q", origin)
	}
}
