// SPDX-License-Identifier: Apache-2.0
package main

import (
	"crypto/tls"
	"net"
	"net/http"
	"time"
)

// tlsListener serves HTTPS on the tailnet with the node's own certificate, offering HTTP/2 first. tsnet's
// ListenTLS offers only HTTP/1.1, which limits a browser to about six requests at a time: a screen of
// thumbnails then arrives in slow batches, each waiting a tailnet round trip.
func tlsListener(ln net.Listener, getCert func(*tls.ClientHelloInfo) (*tls.Certificate, error)) net.Listener {
	return tls.NewListener(ln, &tls.Config{
		GetCertificate: getCert,
		NextProtos:     []string{"h2", "http/1.1"},
		MinVersion:     tls.VersionTLS12,
	})
}

// backendTransport talks to the app's server on localhost, keeping enough connections open for a screen of
// thumbnails in flight at once (Go's default keeps two idle per host).
func backendTransport() *http.Transport {
	tr := http.DefaultTransport.(*http.Transport).Clone()
	tr.MaxIdleConns = 256
	tr.MaxIdleConnsPerHost = 64
	tr.IdleConnTimeout = 90 * time.Second
	return tr
}
