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
	var got struct{ Path, Type string }
	out, err := c.Fetch("7")
	if err != nil {
		t.Fatal(err)
	}
	_ = json.Unmarshal([]byte(out), &got)
	if b, _ := os.ReadFile(got.Path); string(b) != "seven" || filepath.Base(got.Path) != "IMG_7.jpg" || got.Type != "image/jpeg" {
		t.Fatalf("got %+v", got)
	}
	out, err = c.Fetch("8")
	if err != nil {
		t.Fatal(err)
	}
	_ = json.Unmarshal([]byte(out), &got)
	if filepath.Base(got.Path) != "Zoë.mp4" || got.Type != "video/mp4" {
		t.Fatalf("got %+v", got)
	}
	if entries, _ := os.ReadDir(filepath.Dir(got.Path)); len(entries) != 1 {
		t.Fatalf("%d files kept, want only the last", len(entries))
	}
	if _, err := c.Fetch("9"); err == nil || err.Error() != "Couldn't get this photo from your computer." {
		t.Fatalf("missing item: %v", err)
	}
	if _, err := c.Fetch("../x"); err == nil {
		t.Fatal("an item id that isn't a number was fetched")
	}
}

func TestFetchSizedAsksForTheSmallerOne(t *testing.T) {
	var asked string
	pc := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		asked = r.URL.RequestURI()
		w.Header().Set("Content-Type", "image/jpeg")
		w.Header().Set("Content-Disposition", `attachment; filename="IMG_7.jpg"`)
		_, _ = w.Write([]byte("small"))
	})
	c, _, _, _ := pagedCore(t, pc)
	if _, err := c.FetchSized("7", true); err != nil || asked != "/media/7/download?size=2048" {
		t.Fatalf("asked %q (%v)", asked, err)
	}
	if _, err := c.FetchSized("7", false); err != nil || asked != "/media/7/download" {
		t.Fatalf("asked %q (%v)", asked, err)
	}
}

func TestTheSharedCopyIsGoneWhenTheAppStartsAgain(t *testing.T) {
	dir := t.TempDir()
	left := filepath.Join(dir, "share", "IMG_7.jpg")
	_ = os.MkdirAll(filepath.Dir(left), 0o700)
	_ = os.WriteFile(left, []byte("seven"), 0o600)
	New(dir, "Pixel")
	if _, err := os.Stat(left); !os.IsNotExist(err) {
		t.Fatal("the photo shared last time is still on the phone")
	}
}

func TestFetchManyKeepsAllOfThem(t *testing.T) {
	pc := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/media/3/download" && r.URL.Query().Get("size") != "2048" {
			t.Errorf("%s: not the smaller one", r.URL)
		}
		w.Header().Set("Content-Type", "image/jpeg")
		switch r.URL.Path {
		case "/media/1/download", "/media/2/download": // two photos named alike, from two folders
			w.Header().Set("Content-Disposition", `attachment; filename="IMG_1.jpg"`)
			_, _ = w.Write([]byte(r.URL.Path))
		case "/media/3/download":
			w.Header().Set("Content-Disposition", `attachment; filename="IMG_3.jpg"`)
			_, _ = w.Write([]byte("three"))
		default:
			http.NotFound(w, r)
		}
	})
	c, _, _, _ := pagedCore(t, pc)
	if _, err := c.Fetch("3"); err != nil { // (what was shared before goes)
		t.Fatal(err)
	}
	out, err := c.FetchMany(`[1,2]`, true)
	if err != nil {
		t.Fatal(err)
	}
	var got []struct{ Path, Type string }
	if err := json.Unmarshal([]byte(out), &got); err != nil || len(got) != 2 {
		t.Fatalf("got %s (%v)", out, err)
	}
	if filepath.Base(got[0].Path) != "IMG_1.jpg" || filepath.Base(got[1].Path) != "IMG_1 (2).jpg" {
		t.Fatalf("names %s, %s", got[0].Path, got[1].Path)
	}
	if b, _ := os.ReadFile(got[1].Path); string(b) != "/media/2/download" || got[1].Type != "image/jpeg" {
		t.Fatalf("second: %q %s", b, got[1].Type)
	}
	if entries, _ := os.ReadDir(filepath.Dir(got[0].Path)); len(entries) != 2 {
		t.Fatalf("%d files kept, want the two", len(entries))
	}
	if _, err := c.FetchMany(`[1,9]`, true); err == nil {
		t.Fatal("a missing one went unsaid")
	}
	if _, err := c.FetchMany(`["../x"]`, false); err == nil {
		t.Fatal("ids that aren't numbers were fetched")
	}
}

func TestFetchDocumentAsksForTheDocument(t *testing.T) {
	pc := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/file/12" {
			http.Error(w, "This document isn't here now.", http.StatusNotFound)
			return
		}
		w.Header().Set("Content-Type", "application/pdf")
		w.Header().Set("Content-Disposition", `inline; filename="Home policy.pdf"`)
		_, _ = w.Write([]byte("%PDF"))
	})
	c, _, _, _ := pagedCore(t, pc)
	out, err := c.FetchDocument("12")
	if err != nil {
		t.Fatal(err)
	}
	var got struct{ Path, Type string }
	_ = json.Unmarshal([]byte(out), &got)
	if filepath.Base(got.Path) != "Home policy.pdf" || got.Type != "application/pdf" {
		t.Fatalf("got %+v", got)
	}
	if _, err := c.FetchDocument("13"); err == nil || err.Error() != "Couldn't get this document from your computer." {
		t.Fatalf("missing: %v", err)
	}
	if _, err := c.FetchDocument("../x"); err == nil {
		t.Fatal("a number that isn't one was fetched")
	}
}
