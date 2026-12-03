// SPDX-License-Identifier: AGPL-3.0-or-later
package homepixcore

import (
	"io"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"sync"
	"time"
)

// thumbCache keeps the library's thumbnails on the phone. The web view's own cache is small and shared with the
// photos opened, which push the thumbnails out, so each start of the app fetched them all again over Tailscale.
// A thumbnail's name is its photo's fingerprint and its size, so a kept one never goes stale.
type thumbCache struct {
	dir    string
	limit  int64 // bytes; the least recently used go first past it
	mu     sync.Mutex
	writes int
}

const thumbLimit = 500 << 20

var thumbPath = regexp.MustCompile(`^/thumbs/([0-9a-f]{16,64}-[0-9]{2,4}\.(webp|jpg|avif))$`)

func thumbFile(tc *thumbCache, urlPath string) string {
	m := thumbPath.FindStringSubmatch(urlPath)
	if tc == nil || m == nil {
		return ""
	}
	return filepath.Join(tc.dir, m[1])
}

// serve answers from the phone when the thumbnail is kept here.
func (tc *thumbCache) serve(w http.ResponseWriter, r *http.Request) bool {
	file := thumbFile(tc, r.URL.Path)
	if file == "" || r.Method != http.MethodGet {
		return false
	}
	f, err := os.Open(file)
	if err != nil {
		return false
	}
	defer f.Close()
	now := time.Now()
	_ = os.Chtimes(file, now, now) // (recently used)
	h := w.Header()
	h.Set("Content-Type", contentType(file))
	h.Set("Cache-Control", "public, max-age=31536000, immutable")
	w.WriteHeader(http.StatusOK)
	_, _ = io.Copy(w, f)
	return true
}

func contentType(file string) string {
	switch filepath.Ext(file) {
	case ".jpg":
		return "image/jpeg"
	case ".avif":
		return "image/avif"
	}
	return "image/webp"
}

// keep wraps a thumbnail's answer from the computer so it's written here as it passes; only a whole one is kept.
func (tc *thumbCache) keep(resp *http.Response) {
	file := thumbFile(tc, resp.Request.URL.Path)
	if file == "" || resp.Request.Method != http.MethodGet || resp.StatusCode != http.StatusOK {
		return
	}
	if err := os.MkdirAll(tc.dir, 0o700); err != nil {
		return
	}
	tmp, err := os.CreateTemp(tc.dir, ".part-*")
	if err != nil {
		return
	}
	resp.Body = &keeping{ReadCloser: resp.Body, tmp: tmp, file: file, want: resp.ContentLength, done: tc.wrote}
}

func (tc *thumbCache) wrote() {
	tc.mu.Lock()
	tc.writes++
	due := tc.writes%200 == 1
	tc.mu.Unlock()
	if due {
		go tc.prune()
	}
}

// prune removes the least recently used thumbnails past the limit.
func (tc *thumbCache) prune() {
	tc.mu.Lock()
	defer tc.mu.Unlock()
	entries, err := os.ReadDir(tc.dir)
	if err != nil {
		return
	}
	type kept struct {
		path string
		size int64
		used time.Time
	}
	var all []kept
	var total int64
	for _, e := range entries {
		info, err := e.Info()
		if err != nil || !info.Mode().IsRegular() {
			continue
		}
		all = append(all, kept{filepath.Join(tc.dir, e.Name()), info.Size(), info.ModTime()})
		total += info.Size()
	}
	sort.Slice(all, func(i, j int) bool { return all[i].used.Before(all[j].used) })
	for _, k := range all {
		if total <= tc.limit {
			break
		}
		if os.Remove(k.path) == nil {
			total -= k.size
		}
	}
}

type keeping struct {
	io.ReadCloser
	tmp    *os.File
	file   string
	want   int64
	got    int64
	failed bool
	ended  bool
	done   func()
}

func (k *keeping) Read(p []byte) (int, error) {
	n, err := k.ReadCloser.Read(p)
	if n > 0 && !k.failed {
		if _, werr := k.tmp.Write(p[:n]); werr != nil {
			k.failed = true
		}
		k.got += int64(n)
	}
	if err == io.EOF {
		k.ended = true
	}
	return n, err
}

func (k *keeping) Close() error {
	err := k.ReadCloser.Close()
	name := k.tmp.Name()
	_ = k.tmp.Close()
	whole := k.ended && !k.failed && k.got > 0 && (k.want < 0 || k.got == k.want)
	if whole && os.Rename(name, k.file) == nil {
		k.done()
	} else {
		_ = os.Remove(name)
	}
	return err
}
