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

var (
	errNoOriginal = errors.New("Couldn't get this photo from your computer.")
	errNoDocument = errors.New("Couldn't get this document from your computer.")
)

// Fetch gets an item's original for Share (see FetchSized).
func (c *Core) Fetch(itemID string) (string, error) { return c.FetchSized(itemID, false) }

// FetchSized gets an item for Share into the core's share folder (<state>/share: what was shared before is removed,
// so only the last share is kept; and it's emptied when the app starts) and returns JSON {path, type}: the original,
// or with smaller a photo made smaller to send (2,048 px JPEG; a video is always the original). It asks as the page
// does (/media/<id>/download), not with the phone's sending token.
func (c *Core) FetchSized(itemID string, smaller bool) (string, error) {
	if _, err := strconv.Atoi(itemID); err != nil {
		return "", errNoOriginal
	}
	got, err := c.fetchAll([]string{mediaPath(itemID, smaller)}, errNoOriginal)
	if err != nil {
		return "", err
	}
	b, _ := json.Marshal(got[0])
	return string(b), nil
}

// FetchDocument gets one of HomeDocs' documents (/api/file/<id>, a quote's source) into the share folder, as
// FetchSized does a photo, for the app to open in the phone's own app for its kind; JSON {path, type}.
func (c *Core) FetchDocument(fileID string) (string, error) {
	if _, err := strconv.Atoi(fileID); err != nil {
		return "", errNoDocument
	}
	got, err := c.fetchAll([]string{"/api/file/" + fileID}, errNoDocument)
	if err != nil {
		return "", err
	}
	b, _ := json.Marshal(got[0])
	return string(b), nil
}

func mediaPath(id string, smaller bool) string {
	if smaller {
		return "/media/" + id + "/download?size=2048"
	}
	return "/media/" + id + "/download"
}

// FetchMany gets several items for one Share (the timeline's selection), as FetchSized does each, and returns JSON
// [{path, type}] in the order asked. Two named alike get " (2)". One that can't be had fails them all, said once.
func (c *Core) FetchMany(idsJSON string, smaller bool) (string, error) {
	var nums []int
	if err := json.Unmarshal([]byte(idsJSON), &nums); err != nil || len(nums) == 0 {
		return "", errNoOriginal
	}
	paths := make([]string, len(nums))
	for i, n := range nums {
		paths[i] = mediaPath(strconv.Itoa(n), smaller)
	}
	got, err := c.fetchAll(paths, errNoOriginal)
	if err != nil {
		return "", err
	}
	b, _ := json.Marshal(got)
	return string(b), nil
}

type fetched struct {
	Path string `json:"path"`
	Type string `json:"type"`
}

// fetchAll gets each of the computer's paths into the share folder (emptied first), as the page asks for them; one
// that can't be had fails them all, as missing.
func (c *Core) fetchAll(paths []string, missing error) ([]fetched, error) {
	c.mu.Lock()
	p, client := c.paired, c.client
	c.mu.Unlock()
	if p == nil || client == nil {
		return nil, errNotPaired
	}
	dir := filepath.Join(c.stateDir, "share")
	if err := os.MkdirAll(dir, 0o700); err != nil {
		return nil, err
	}
	if old, err := os.ReadDir(dir); err == nil {
		for _, e := range old {
			_ = os.Remove(filepath.Join(dir, e.Name()))
		}
	}
	out := make([]fetched, 0, len(paths))
	for _, path := range paths {
		f, err := fetchOne(withTimeout(client, 10*time.Minute), "https://"+p.Host+path, missing, dir)
		if err != nil {
			return nil, err
		}
		out = append(out, f)
	}
	return out, nil
}

func fetchOne(client *http.Client, url string, missing error, dir string) (fetched, error) {
	resp, err := client.Get(url)
	if err != nil {
		return fetched{}, errNoReach
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return fetched{}, missing
	}
	name := "photo"
	if _, params, err := mime.ParseMediaType(resp.Header.Get("Content-Disposition")); err == nil && params["filename"] != "" {
		name = filepath.Base(strings.ReplaceAll(params["filename"], "\\", "/"))
	}
	if name == "." || name == "/" || strings.HasPrefix(name, ".") {
		name = "photo"
	}
	path := freeName(dir, name)
	f, err := os.Create(path)
	if err != nil {
		return fetched{}, err
	}
	if _, err := io.Copy(f, resp.Body); err != nil {
		f.Close()
		_ = os.Remove(path)
		return fetched{}, missing
	}
	if err := f.Close(); err != nil {
		return fetched{}, err
	}
	typ, _, _ := mime.ParseMediaType(resp.Header.Get("Content-Type"))
	return fetched{Path: path, Type: typ}, nil
}

// freeName is name in dir, or "name (2).ext", "name (3).ext" ... when it's taken.
func freeName(dir, name string) string {
	ext := filepath.Ext(name)
	stem := strings.TrimSuffix(name, ext)
	path := filepath.Join(dir, name)
	for n := 2; ; n++ {
		if _, err := os.Stat(path); errors.Is(err, os.ErrNotExist) {
			return path
		}
		path = filepath.Join(dir, stem+" ("+strconv.Itoa(n)+")"+ext)
	}
}

// clearShared removes what Share left on the phone (the app shared to has had it by the time the app starts again).
func clearShared(stateDir string) {
	_ = os.RemoveAll(filepath.Join(stateDir, "share"))
}
