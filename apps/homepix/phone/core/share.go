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

// Fetch gets an item's original for Share (see FetchSized).
func (c *Core) Fetch(itemID string) (string, error) { return c.FetchSized(itemID, false) }

// FetchSized gets an item for Share into the core's share folder (<state>/share: the one shared before is removed,
// so only one is kept; and it's emptied when the app starts) and returns JSON {path, type}: the original, or with
// smaller a photo made smaller to send (2,048 px JPEG; a video is always the original). It asks as the page does
// (/media/<id>/download), not with the phone's sending token.
func (c *Core) FetchSized(itemID string, smaller bool) (string, error) {
	if _, err := strconv.Atoi(itemID); err != nil {
		return "", errNoOriginal
	}
	c.mu.Lock()
	p, client := c.paired, c.client
	c.mu.Unlock()
	if p == nil || client == nil {
		return "", errNotPaired
	}
	url := "https://" + p.Host + "/media/" + itemID + "/download"
	if smaller {
		url += "?size=2048"
	}
	resp, err := withTimeout(client, 10*time.Minute).Get(url)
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

// clearShared removes what Share left on the phone (the app shared to has had it by the time the app starts again).
func clearShared(stateDir string) {
	_ = os.RemoveAll(filepath.Join(stateDir, "share"))
}
