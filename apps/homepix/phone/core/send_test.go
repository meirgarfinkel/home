// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"regexp"
	"strconv"
	"sync"
	"testing"
)

// memFiles is the phone's photos as the app would hand them over; reads are counted.
type memFiles map[string][]byte

func (m memFiles) Read(key string, offset, size int64) ([]byte, error) {
	b, ok := m[key]
	if !ok {
		return nil, errors.New("gone")
	}
	if offset >= int64(len(b)) {
		return nil, io.EOF
	}
	end := min(offset+size, int64(len(b)))
	return b[offset:end], nil
}

type countingFiles struct {
	memFiles
	mu    sync.Mutex
	reads int
}

func (c *countingFiles) Read(key string, offset, size int64) ([]byte, error) {
	c.mu.Lock()
	c.reads++
	c.mu.Unlock()
	return c.memFiles.Read(key, offset, size)
}

// computer keeps what's sent in memory, like ADR 0021's two routes.
type computer struct {
	mu       sync.Mutex
	unwanted map[string]bool   // sha256s it already has
	received map[string][]byte // sha256 → bytes so far
	haves    int
	puts     []string // "sha@start"
	full     bool
	onPut    func()
}

var rangeRe = regexp.MustCompile(`^bytes (\d+)-(\d+)/(\d+)$`)

func newComputer() *computer {
	return &computer{unwanted: map[string]bool{}, received: map[string][]byte{}}
}

func (pc *computer) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if r.Header.Get("Authorization") != "Bearer tok" {
		w.WriteHeader(http.StatusForbidden)
		return
	}
	pc.mu.Lock()
	defer pc.mu.Unlock()
	switch {
	case r.URL.Path == "/api/phone/have":
		pc.haves++
		var body struct {
			Files []struct {
				Sha256      string `json:"sha256"`
				Fingerprint string `json:"fingerprint"`
				Size        int64  `json:"size"`
				Path        string `json:"path"`
			} `json:"files"`
		}
		_ = json.NewDecoder(r.Body).Decode(&body)
		want := []map[string]any{}
		for _, f := range body.Files {
			if !pc.unwanted[f.Sha256] && int64(len(pc.received[f.Sha256])) < f.Size {
				want = append(want, map[string]any{"sha256": f.Sha256, "received": len(pc.received[f.Sha256])})
			}
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"want": want})
	case r.Method == http.MethodPut:
		sha := r.URL.Path[len("/api/phone/file/"):]
		if pc.full {
			w.WriteHeader(http.StatusInsufficientStorage)
			return
		}
		m := rangeRe.FindStringSubmatch(r.Header.Get("Content-Range"))
		start, _ := strconv.Atoi(m[1])
		pc.puts = append(pc.puts, fmt.Sprintf("%s@%d", sha[:6], start))
		if start != len(pc.received[sha]) {
			w.WriteHeader(http.StatusConflict)
			_ = json.NewEncoder(w).Encode(map[string]any{"received": len(pc.received[sha])})
			return
		}
		b, _ := io.ReadAll(r.Body)
		pc.received[sha] = append(pc.received[sha], b...)
		_ = json.NewEncoder(w).Encode(map[string]any{"received": len(pc.received[sha])})
		if pc.onPut != nil {
			f := pc.onPut
			pc.mu.Unlock()
			f()
			pc.mu.Lock()
		}
	default:
		http.NotFound(w, r)
	}
}

func shaOf(b []byte) string { s := sha256.Sum256(b); return hex.EncodeToString(s[:]) }

func newTLS(t *testing.T, h http.Handler) *httptest.Server {
	t.Helper()
	srv := httptest.NewTLSServer(h)
	t.Cleanup(srv.Close)
	return srv
}

func sendingCore(t *testing.T, pc *computer) *Core {
	t.Helper()
	srv := newTLS(t, pc)
	c := newCore(t.TempDir(), "Pixel", srv.Client())
	c.paired = &pairing{Host: host(srv), Token: "tok"}
	return c
}

type entry struct {
	Key  string  `json:"key"`
	Path string  `json:"path"`
	Size int64   `json:"size"`
	Time float64 `json:"time"`
}

func listOf(files memFiles, keys ...string) string {
	var l []entry
	for _, k := range keys {
		l = append(l, entry{Key: k, Path: "Camera/" + k, Size: int64(len(files[k])), Time: 1714557600})
	}
	b, _ := json.Marshal(l)
	return string(b)
}

func TestSendsWhatsWanted(t *testing.T) {
	files := memFiles{"a.jpg": pattern(1000), "b.jpg": pattern(2000), "c.jpg": pattern(3000)}
	pc := newComputer()
	pc.unwanted[shaOf(files["b.jpg"])] = true
	c := sendingCore(t, pc)
	if err := c.Send(listOf(files, "a.jpg", "b.jpg", "c.jpg"), files); err != nil {
		t.Fatal(err)
	}
	if string(pc.received[shaOf(files["a.jpg"])]) != string(files["a.jpg"]) || len(pc.received[shaOf(files["c.jpg"])]) != 3000 {
		t.Fatal("a and c didn't arrive whole")
	}
	if _, sent := pc.received[shaOf(files["b.jpg"])]; sent {
		t.Fatal("b was sent though the computer has it")
	}
}

func TestResumesFromReceived(t *testing.T) {
	big := pattern(9 << 20)
	files := &countingFiles{memFiles: memFiles{"v.mp4": big}}
	pc := newComputer()
	pc.received[shaOf(big)] = append([]byte(nil), big[:5<<20]...)
	c := sendingCore(t, pc)
	if err := c.Send(listOf(files.memFiles, "v.mp4"), files); err != nil {
		t.Fatal(err)
	}
	if string(pc.received[shaOf(big)]) != string(big) {
		t.Fatal("not whole")
	}
	for _, p := range pc.puts {
		if p == shaOf(big)[:6]+"@0" {
			t.Fatal("sent from the start again")
		}
	}
}

func TestStopsAndResumes(t *testing.T) {
	big := pattern(9 << 20)
	files := memFiles{"v.mp4": big}
	pc := newComputer()
	c := sendingCore(t, pc)
	stopped := false
	pc.onPut = func() {
		if !stopped {
			stopped = true
			c.StopSending()
		}
	}
	if err := c.Send(listOf(files, "v.mp4"), files); err != nil {
		t.Fatal(err)
	}
	if len(pc.received[shaOf(big)]) != chunkSize {
		t.Fatalf("after stopping: %d bytes", len(pc.received[shaOf(big)]))
	}
	pc.onPut = nil
	if err := c.Send(listOf(files, "v.mp4"), files); err != nil {
		t.Fatal(err)
	}
	starts := 0
	for _, p := range pc.puts {
		if p == shaOf(big)[:6]+"@0" {
			starts++
		}
	}
	if string(pc.received[shaOf(big)]) != string(big) || starts != 1 {
		t.Fatalf("whole %v, chunk 1 sent %d times", string(pc.received[shaOf(big)]) == string(big), starts)
	}
}

func TestUnchangedFilesArentReadAgain(t *testing.T) {
	files := &countingFiles{memFiles: memFiles{"a.jpg": pattern(1000), "b.jpg": pattern(500)}}
	pc := newComputer()
	pc.unwanted[shaOf(files.memFiles["b.jpg"])] = true
	c := sendingCore(t, pc)
	list := listOf(files.memFiles, "a.jpg", "b.jpg")
	if err := c.Send(list, files); err != nil {
		t.Fatal(err)
	}
	files.reads, pc.haves = 0, 0
	again := newCore(c.stateDir, "Pixel", c.client) // (another run of the app)
	again.paired = c.paired
	if err := again.Send(list, files); err != nil {
		t.Fatal(err)
	}
	if files.reads != 0 || pc.haves != 0 {
		t.Fatalf("reads %d, haves %d", files.reads, pc.haves)
	}
}

func TestAChangedFileIsAskedAgain(t *testing.T) {
	files := memFiles{"a.jpg": pattern(1000)}
	pc := newComputer()
	c := sendingCore(t, pc)
	if err := c.Send(listOf(files, "a.jpg"), files); err != nil {
		t.Fatal(err)
	}
	files["a.jpg"] = pattern(1200) // (edited on the phone)
	if err := c.Send(listOf(files, "a.jpg"), files); err != nil {
		t.Fatal(err)
	}
	if len(pc.received[shaOf(files["a.jpg"])]) != 1200 {
		t.Fatal("the edited file wasn't sent")
	}
}

func TestAVanishedFileIsSkipped(t *testing.T) {
	files := memFiles{"a.jpg": pattern(1000), "b.jpg": pattern(800)}
	list := listOf(files, "a.jpg", "b.jpg")
	delete(files, "a.jpg") // (deleted on the phone after the list was made)
	pc := newComputer()
	c := sendingCore(t, pc)
	if err := c.Send(list, files); err != nil {
		t.Fatal(err)
	}
	if len(pc.received[shaOf(files["b.jpg"])]) != 800 {
		t.Fatal("b wasn't sent")
	}
	var st struct {
		Problem string `json:"problem"`
	}
	_ = json.Unmarshal([]byte(c.Status()), &st)
	if st.Problem != "" {
		t.Fatalf("problem %q", st.Problem)
	}
	files["a.jpg"] = pattern(1000) // (back again: it was never counted as sent)
	if err := c.Send(list, files); err != nil {
		t.Fatal(err)
	}
	if len(pc.received[shaOf(files["a.jpg"])]) != 1000 {
		t.Fatal("a was counted as sent")
	}
}

func TestDiskFullStops(t *testing.T) {
	files := memFiles{"a.jpg": pattern(1000)}
	pc := newComputer()
	pc.full = true
	c := sendingCore(t, pc)
	err := c.Send(listOf(files, "a.jpg"), files)
	if err == nil || err.Error() != "Your computer's disk is full." {
		t.Fatalf("err = %v", err)
	}
	pc.full = false
	if err := c.Send(listOf(files, "a.jpg"), files); err != nil || len(pc.received[shaOf(files["a.jpg"])]) != 1000 {
		t.Fatalf("not sent after space was made: %v", err)
	}
}

func TestBatchesOf20(t *testing.T) {
	files := memFiles{}
	var keys []string
	for i := range 45 {
		k := fmt.Sprintf("%02d.jpg", i)
		files[k] = pattern(100 + i)
		keys = append(keys, k)
	}
	pc := newComputer()
	c := sendingCore(t, pc)
	if err := c.Send(listOf(files, keys...), files); err != nil {
		t.Fatal(err)
	}
	if pc.haves != 3 || len(pc.received) != 45 {
		t.Fatalf("haves %d, received %d", pc.haves, len(pc.received))
	}
	var st struct {
		Done, Left int
		Sending    bool
	}
	_ = json.Unmarshal([]byte(c.Status()), &st)
	if st.Done != 45 || st.Left != 0 || st.Sending {
		t.Fatalf("status %+v", st)
	}
}

func TestNotPairedSendsNothing(t *testing.T) {
	c := newCore(t.TempDir(), "Pixel", http.DefaultClient)
	if err := c.Send("[]", memFiles{}); err == nil {
		t.Fatal("sent before pairing")
	}
}
