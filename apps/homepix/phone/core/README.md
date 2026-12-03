# The HomePix phone app's core

Go, shared by the Android and iPhone apps (ADR 0022): Tailscale inside the app, pairing, the page's way in,
sending photos, and fetching an original for Share. Built by `gomobile bind` into an Android `.aar`
(`../android/build-core.sh`) and an iOS `.xcframework` (`../ios/build-core.sh`).

```bash
go test ./... && go vet ./...
```
