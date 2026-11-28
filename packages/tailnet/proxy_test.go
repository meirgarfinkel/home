// SPDX-License-Identifier: Apache-2.0
// Adapted from the old homeview helper (MIT, see NOTICE).
package main

import (
	"bufio"
	"context"
	"errors"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"net/url"
	"testing"
)

func mustURL(t *testing.T, raw string) *url.URL {
	t.Helper()
	u, err := url.Parse(raw)
	if err != nil {
		t.Fatal(err)
	}
	return u
}

func fixedWhoIs(id identity) whoisFunc {
	return func(context.Context, string) (identity, error) { return id, nil }
}

var zoe = identity{Login: "zoe@example.com", Name: "Zoë", Device: "zoes-pixel"}

// captured runs one request through the proxy and returns the headers the backend saw.
func captured(t *testing.T, req *http.Request, whois whoisFunc) (http.Header, int, bool) {
	t.Helper()
	var got http.Header
	called := false
	backend := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		called = true
		got = r.Header.Clone()
	}))
	defer backend.Close()
	rec := httptest.NewRecorder()
	newProxy(mustURL(t, backend.URL), "s3cret", whois).ServeHTTP(rec, req)
	return got, rec.Code, called
}

func TestProxyAddsIdentityAndSecret(t *testing.T) {
	h, _, _ := captured(t, httptest.NewRequest("GET", "http://homepix.tail1.ts.net/", nil), fixedWhoIs(zoe))
	want := map[string]string{
		"Home-User-Login":    "zoe@example.com",
		"Home-User-Name":     "Zo%C3%AB",
		"Home-Device":        "zoes-pixel",
		"Home-Helper-Secret": "s3cret",
	}
	for k, v := range want {
		if h.Get(k) != v {
			t.Errorf("%s = %q, want %q", k, h.Get(k), v)
		}
	}
}

func TestProxyStripsForgedHomeHeaders(t *testing.T) {
	req := httptest.NewRequest("GET", "http://homepix.tail1.ts.net/", nil)
	req.Header.Set("Home-User-Login", "evil@x")
	req.Header.Set("Home-Helper-Secret", "guess")
	req.Header.Set("Home-Something-Else", "x")
	h, _, _ := captured(t, req, fixedWhoIs(zoe))
	if got := h.Values("Home-User-Login"); len(got) != 1 || got[0] != "zoe@example.com" {
		t.Errorf("Home-User-Login = %q", got)
	}
	if got := h.Values("Home-Helper-Secret"); len(got) != 1 || got[0] != "s3cret" {
		t.Errorf("Home-Helper-Secret = %q", got)
	}
	if h.Get("Home-Something-Else") != "" {
		t.Errorf("an unknown Home-* header got through")
	}
}

func TestProxyPercentEncodesNames(t *testing.T) {
	id := identity{Login: "lei@example.com", Name: "Zoë 李雷", Device: "Zoë's Pixel"}
	h, _, _ := captured(t, httptest.NewRequest("GET", "http://homepix.tail1.ts.net/", nil), fixedWhoIs(id))
	if got := h.Get("Home-User-Name"); got != "Zo%C3%AB%20%E6%9D%8E%E9%9B%B7" {
		t.Errorf("Home-User-Name = %q", got)
	}
	if got, err := url.PathUnescape(h.Get("Home-Device")); err != nil || got != "Zoë's Pixel" {
		t.Errorf("Home-Device round trip = %q, %v", got, err)
	}
}

func TestProxyRefusesWhenWhoIsFails(t *testing.T) {
	fail := func(context.Context, string) (identity, error) { return identity{}, errors.New("unknown peer") }
	_, code, called := captured(t, httptest.NewRequest("GET", "http://homepix.tail1.ts.net/", nil), fail)
	if code != http.StatusForbidden || called {
		t.Errorf("code = %d, backend called = %v; want 403 and not called", code, called)
	}
}

func TestProxyKeepsHost(t *testing.T) {
	var gotHost string
	backend := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		gotHost = r.Host
	}))
	defer backend.Close()

	req := httptest.NewRequest("GET", "http://homepix.tail1234.ts.net/", nil)
	newProxy(mustURL(t, backend.URL), "s", fixedWhoIs(zoe)).ServeHTTP(httptest.NewRecorder(), req)

	if gotHost != "homepix.tail1234.ts.net" {
		t.Errorf("Host = %q", gotHost)
	}
}

func TestProxyPassesWebSocketUpgrade(t *testing.T) {
	backend := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		conn, buf, err := w.(http.Hijacker).Hijack()
		if err != nil {
			return
		}
		defer conn.Close()
		buf.WriteString("HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\nUpgrade: websocket\r\n\r\n")
		buf.Flush()
		io.Copy(conn, buf) // echo
	}))
	defer backend.Close()

	front := httptest.NewServer(newProxy(mustURL(t, backend.URL), "s", fixedWhoIs(zoe)))
	defer front.Close()

	conn, err := net.Dial("tcp", front.Listener.Addr().String())
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	io.WriteString(conn, "GET /ws HTTP/1.1\r\nHost: x\r\nConnection: Upgrade\r\nUpgrade: websocket\r\n\r\n")

	br := bufio.NewReader(conn)
	resp, err := http.ReadResponse(br, nil)
	if err != nil {
		t.Fatal(err)
	}
	if resp.StatusCode != 101 {
		t.Fatalf("status = %d, want 101", resp.StatusCode)
	}
	io.WriteString(conn, "ping\n")
	line, err := br.ReadString('\n')
	if err != nil || line != "ping\n" {
		t.Fatalf("echo = %q, err = %v", line, err)
	}
}
