// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"encoding/json"
	"net/http"
	"os"
	"path/filepath"
	"testing"
)

func TestFetchKeepsOneOriginalNamedAsOnTheComputer(t *testing.T) {
	pc := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Authorization") != "" {
			t.Error("Share's fetch sent the phone's token")
		}
		switch r.URL.Path {
		case "/media/7/download":
			w.Header().Set("Content-Type", "image/jpeg")
			w.Header().Set("Content-Disposition", `attachment; filename="IMG_7.jpg"`)
			_, _ = w.Write([]byte("seven"))
		case "/media/8/download":
			w.Header().Set("Content-Type", "video/mp4")
			w.Header().Set("Content-Disposition", `attachment; filename*=UTF-8''Zo%C3%AB.mp4`)
			_, _ = w.Write([]byte("eight"))
		default:
			http.NotFound(w, r)
		}
	})
	c, _, _, _ := pagedCore(t, pc)
	dir := t.TempDir()
	var got struct{ Path, Type string }
	out, err := c.Fetch("7", dir)
	if err != nil {
		t.Fatal(err)
	}
	_ = json.Unmarshal([]byte(out), &got)
	if b, _ := os.ReadFile(got.Path); string(b) != "seven" || filepath.Base(got.Path) != "IMG_7.jpg" || got.Type != "image/jpeg" {
		t.Fatalf("got %+v", got)
	}
	out, err = c.Fetch("8", dir)
	if err != nil {
		t.Fatal(err)
	}
	_ = json.Unmarshal([]byte(out), &got)
	if filepath.Base(got.Path) != "Zoë.mp4" || got.Type != "video/mp4" {
		t.Fatalf("got %+v", got)
	}
	if entries, _ := os.ReadDir(dir); len(entries) != 1 {
		t.Fatalf("%d files kept, want only the last", len(entries))
	}
	if _, err := c.Fetch("9", dir); err == nil || err.Error() != "Couldn't get this photo from your computer." {
		t.Fatalf("missing item: %v", err)
	}
	if _, err := c.Fetch("../x", dir); err == nil {
		t.Fatal("an item id that isn't a number was fetched")
	}
}
