// SPDX-License-Identifier: Apache-2.0
// Adapted from the old homeview helper (MIT, see NOTICE).
package main

import (
	"context"
	"net/http"
	"net/http/httputil"
	"net/url"
	"strings"
)

// identity is who is making a request, as Tailscale knows them.
type identity struct {
	Login  string // the account, e.g. zoe@example.com
	Name   string // the person's display name
	Device string // the device's name on the tailnet
}

// whoisFunc looks up the person and device behind a tailnet connection's remote address.
type whoisFunc func(ctx context.Context, remoteAddr string) (identity, error)

type identityKey struct{}

// newProxy forwards tailnet requests to the app's server on localhost. It refuses any request whose sender
// Tailscale can't name, removes every Home-* header the request arrived with (so nobody can claim to be
// someone else), and adds who is asking plus the per-run secret that tells the server the request came
// through this helper. Header values are percent-encoded UTF-8, so any name survives.
func newProxy(target *url.URL, secret string, whois whoisFunc) http.Handler {
	proxy := &httputil.ReverseProxy{
		Transport: backendTransport(),
		Rewrite: func(r *httputil.ProxyRequest) {
			r.SetURL(target)
			r.Out.Host = r.In.Host
			for name := range r.Out.Header {
				if strings.HasPrefix(http.CanonicalHeaderKey(name), "Home-") {
					r.Out.Header.Del(name)
				}
			}
			id := r.In.Context().Value(identityKey{}).(identity)
			r.Out.Header.Set("Home-User-Login", url.PathEscape(id.Login))
			r.Out.Header.Set("Home-User-Name", url.PathEscape(id.Name))
			r.Out.Header.Set("Home-Device", url.PathEscape(id.Device))
			r.Out.Header.Set("Home-Helper-Secret", secret)
		},
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		id, err := whois(r.Context(), r.RemoteAddr)
		if err != nil {
			http.Error(w, "Tailscale couldn't say who is asking.", http.StatusForbidden)
			return
		}
		proxy.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), identityKey{}, id)))
	})
}
