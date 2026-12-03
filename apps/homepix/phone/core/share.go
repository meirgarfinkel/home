// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"encoding/json"
	"errors"
	"io"
	"mime"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

var errNoOriginal = errors.New("Couldn't get this photo from your computer.")

// Fetch gets an item's original for Share into the core's share folder (<state>/share: the one shared before is
// removed, so only one is kept) and returns JSON {path, type}. It asks as the page does (/media/<id>/download),
// not with the phone's sending token.
func (c *Core) Fetch(itemID string) (string, error) {
	if _, err := strconv.Atoi(itemID); err != nil {
		return "", errNoOriginal
	}
	c.mu.Lock()
	p, client := c.paired, c.client
	c.mu.Unlock()
	if p == nil || client == nil {
		return "", errNotPaired
	}
	resp, err := withTimeout(client, 10*time.Minute).Get("https://" + p.Host + "/media/" + itemID + "/download")
	if err != nil {
		return "", errNoReach
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return "", errNoOriginal
	}
	name := "photo"
	if _, params, err := mime.ParseMediaType(resp.Header.Get("Content-Disposition")); err == nil && params["filename"] != "" {
		name = filepath.Base(strings.ReplaceAll(params["filename"], "\\", "/"))
	}
	if name == "." || name == "/" || strings.HasPrefix(name, ".") {
		name = "photo"
	}
	dir := filepath.Join(c.stateDir, "share")
	if err := os.MkdirAll(dir, 0o700); err != nil {
		return "", err
	}
	if old, err := os.ReadDir(dir); err == nil {
		for _, e := range old {
			_ = os.Remove(filepath.Join(dir, e.Name()))
		}
	}
	path := filepath.Join(dir, name)
	f, err := os.Create(path)
	if err != nil {
		return "", err
	}
	if _, err := io.Copy(f, resp.Body); err != nil {
		f.Close()
		_ = os.Remove(path)
		return "", errNoOriginal
	}
	if err := f.Close(); err != nil {
		return "", err
	}
	typ, _, _ := mime.ParseMediaType(resp.Header.Get("Content-Type"))
	b, _ := json.Marshal(map[string]string{"path": path, "type": typ})
	return string(b), nil
}
