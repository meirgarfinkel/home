// SPDX-License-Identifier: Apache-2.0
// Adapted from the old homeview helper (MIT, see NOTICE).

// Command home-tailnet puts one app on the person's tailnet under the app's own name and forwards requests to
// the app's server on localhost. It listens only on the tailnet, never through Funnel (ADR 0011, 0017). It
// talks to the server that started it over JSON lines on stdout, and stops when that server's end of stdin
// closes.
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"log"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"tailscale.com/client/local"
	"tailscale.com/tsnet"
)

var version = "dev"

const (
	pollEvery    = 2 * time.Second
	watchEvery   = 10 * time.Second
	loginURLWait = 10 * time.Second
	exitUsage    = 2
	exitFatal    = 1
	secretEnvVar = "HOME_HELPER_SECRET"
)

func main() {
	stateDir := flag.String("state-dir", "", "directory for Tailscale state")
	target := flag.String("target", "", "the app's server, as host:port")
	hostname := flag.String("hostname", "", "the app's name on the tailnet")
	showVersion := flag.Bool("version", false, "print the version and exit")
	flag.Parse()

	if *showVersion {
		fmt.Println("home-tailnet " + version)
		return
	}
	secret := os.Getenv(secretEnvVar)
	if secret == "" {
		fmt.Fprintln(os.Stderr, secretEnvVar+" is required")
		os.Exit(exitUsage)
	}
	if *stateDir == "" || *target == "" || *hostname == "" {
		fmt.Fprintln(os.Stderr, "--state-dir, --target and --hostname are required")
		os.Exit(exitUsage)
	}
	if err := run(*stateDir, *target, *hostname, secret); err != nil {
		emit(event{Type: "error", Message: err.Error()})
		fmt.Fprintln(os.Stderr, "home-tailnet:", err)
		os.Exit(exitFatal)
	}
}

func run(stateDir, target, hostname, secret string) error {
	targetURL, err := url.Parse("http://" + target)
	if err != nil {
		return fmt.Errorf("bad --target: %w", err)
	}
	logf := log.New(os.Stderr, "", log.LstdFlags).Printf
	srv := &tsnet.Server{Hostname: hostname, Dir: stateDir, Logf: logf, UserLogf: logf}
	defer srv.Close()

	sigCtx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	ctx, cancel := context.WithCancelCause(sigCtx)
	defer cancel(nil)

	// The server keeps stdin open while it runs. Its end closing means it is gone, so stop.
	go cancelOnEOF(os.Stdin, func() { cancel(nil) })

	if err := srv.Start(); err != nil {
		return fmt.Errorf("start tailscale: %w", err)
	}
	lc, err := srv.LocalClient()
	if err != nil {
		return fmt.Errorf("local client: %w", err)
	}
	dnsName, err := waitUntilReady(ctx, lc)
	if err != nil {
		if ctx.Err() != nil {
			return nil
		}
		return err
	}
	// Tailnet only: HTTPS with the node's own certificate, to tailnet peers, with HTTP/2. Never Funnel.
	raw, err := srv.Listen("tcp", ":443")
	if err != nil {
		return fmt.Errorf("listen on the tailnet: %w", err)
	}
	ln := tlsListener(raw, lc.GetCertificate)
	emit(event{Type: "ready", URL: "https://" + dnsName})

	go func() {
		state := func(ctx context.Context) (string, error) {
			st, err := lc.Status(ctx)
			if err != nil {
				return "", err
			}
			return st.BackendState, nil
		}
		if err := watchBackend(ctx, state, watchEvery); err != nil {
			cancel(err)
		}
	}()

	whois := func(ctx context.Context, remoteAddr string) (identity, error) {
		who, err := lc.WhoIs(ctx, remoteAddr)
		if err != nil {
			return identity{}, err
		}
		if who.UserProfile == nil || who.Node == nil {
			return identity{}, errors.New("no user or device for this connection")
		}
		return identity{
			Login:  who.UserProfile.LoginName,
			Name:   who.UserProfile.DisplayName,
			Device: who.Node.ComputedName,
		}, nil
	}

	// No WriteTimeout: it would cut off long-lived connections such as a live view.
	httpSrv := &http.Server{
		Handler:           newProxy(targetURL, secret, whois),
		ReadHeaderTimeout: 10 * time.Second,
		IdleTimeout:       2 * time.Minute,
	}
	go func() {
		<-ctx.Done()
		httpSrv.Close()
	}()
	if err := httpSrv.Serve(ln); err != nil && !errors.Is(err, http.ErrServerClosed) {
		if ctx.Err() == nil {
			return fmt.Errorf("serve: %w", err)
		}
	}
	if cause := context.Cause(ctx); errors.Is(cause, errTailscaleStopped) {
		return cause
	}
	return nil
}

// waitUntilReady polls the node until it is signed in, emitting the sign-in link for the person as it
// appears. It returns the node's DNS name without the trailing dot.
func waitUntilReady(ctx context.Context, lc *local.Client) (string, error) {
	var (
		started     = time.Now()
		sawLoginURL = ""
		interactive = false
	)
	tick := time.NewTicker(pollEvery)
	defer tick.Stop()
	for {
		st, err := lc.Status(ctx)
		if err != nil {
			if ctx.Err() != nil {
				return "", ctx.Err()
			}
			return "", fmt.Errorf("status: %w", err)
		}
		switch st.BackendState {
		case "NeedsLogin":
			if st.AuthURL != "" {
				if st.AuthURL != sawLoginURL {
					sawLoginURL = st.AuthURL
					emit(event{Type: "needs-login", URL: st.AuthURL})
				}
			} else if !interactive && time.Since(started) > loginURLWait {
				interactive = true
				if err := lc.StartLoginInteractive(ctx); err != nil {
					return "", fmt.Errorf("start login: %w", err)
				}
			}
		case "Running":
			if st.Self != nil && st.Self.DNSName != "" {
				return strings.TrimSuffix(st.Self.DNSName, "."), nil
			}
		}
		select {
		case <-ctx.Done():
			return "", ctx.Err()
		case <-tick.C:
		}
	}
}
