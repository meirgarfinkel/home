// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"crypto/rand"
	"encoding/hex"
	"errors"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"strings"
	"time"
)

var zeroTime time.Time

// The headers the web view may not pass on: who's asking is for Tailscale and the helper to say.
var dropped = []string{"Authorization", "Cookie"}

func droppedPrefix(name string) bool {
	n := strings.ToLower(name)
	return strings.HasPrefix(n, "home-") || strings.HasPrefix(n, "tailscale-") || strings.HasPrefix(n, "x-home-")
}

// pageServer is the page's way in: a server on 127.0.0.1 that forwards to the computer over Tailscale. Only
// requests under its per-run secret path go through, so other apps on the phone can't use it.
type pageServer struct {
	ln     net.Listener
	srv    *http.Server
	prefix string // "/<secret>/"
	addr   string
}

func (p *pageServer) close() { _ = p.srv.Close() }

// PageAddress is the address the app's web view loads: http://127.0.0.1:<port>/<secret>/.
func (c *Core) PageAddress() (string, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.paired == nil || c.client == nil {
		return "", errors.New("This phone isn't paired with a computer yet.")
	}
	if c.page != nil {
		return c.page.addr, nil
	}
	b := make([]byte, 16)
	_, _ = rand.Read(b)
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return "", err
	}
	p := &pageServer{ln: ln, prefix: "/" + hex.EncodeToString(b) + "/"}
	p.addr = "http://" + ln.Addr().String() + p.prefix
	p.srv = &http.Server{Handler: c.forwarder(p.prefix), ReadHeaderTimeout: 10 * time.Second}
	go func() { _ = p.srv.Serve(ln) }()
	c.page = p
	return p.addr, nil
}

func (c *Core) forwarder(prefix string) http.Handler {
	transport := c.client.Transport
	if transport == nil {
		transport = http.DefaultTransport
	}
	proxy := &httputil.ReverseProxy{
		Transport:     transport,
		FlushInterval: -1, // (videos and big files stream as they come)
		Rewrite: func(r *httputil.ProxyRequest) {
			c.mu.Lock()
			computer := c.paired.Host
			c.mu.Unlock()
			target := &url.URL{Scheme: "https", Host: computer}
			r.SetURL(target)
			r.Out.URL.Path = "/" + strings.TrimPrefix(r.In.URL.Path, prefix)
			r.Out.URL.RawPath = ""
			r.Out.Host = computer
			for _, h := range dropped {
				r.Out.Header.Del(h)
			}
			for name := range r.Out.Header {
				if droppedPrefix(name) {
					r.Out.Header.Del(name)
				}
			}
			if r.In.Header.Get("Origin") != "" {
				r.Out.Header.Set("Origin", "https://"+computer)
			}
			if ref := r.In.Header.Get("Referer"); ref != "" {
				r.Out.Header.Set("Referer", "https://"+computer+"/")
			}
		},
		ModifyResponse: func(resp *http.Response) error {
			if loc := resp.Header.Get("Location"); loc != "" {
				c.mu.Lock()
				computer := c.paired.Host
				c.mu.Unlock()
				if u, err := url.Parse(loc); err == nil && (u.Host == "" || u.Host == computer) && strings.HasPrefix(u.Path, "/") {
					u.Scheme, u.Host = "", ""
					u.Path = prefix + strings.TrimPrefix(u.Path, "/")
					resp.Header.Set("Location", u.String())
				}
			}
			return nil
		},
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if !strings.HasPrefix(r.URL.Path, prefix) {
			http.NotFound(w, r)
			return
		}
		proxy.ServeHTTP(w, r)
	})
}
