// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"strconv"
	"sync"
	"sync/atomic"
	"time"
)

const (
	batch     = 20      // asked about together (the old app's): a run cut short loses little
	chunkSize = 4 << 20 // sent in one request
)

var (
	errDiskFull  = errors.New("Your computer's disk is full.")
	errNotPaired = errors.New("This phone isn't paired with a computer yet.")
)

// sendState is what Status reports.
type sendState struct {
	mu       sync.Mutex
	runMu    sync.Mutex  // (starting, stopping and ending a run, so none sees the others half done)
	running  atomic.Bool // (one run at a time: background triggers can overlap)
	stop     atomic.Bool
	Sending  bool    `json:"sending"`
	Done     int     `json:"done"`
	Left     int     `json:"left"`
	LastSent float64 `json:"lastSent"`
	Problem  string  `json:"problem"`
}

type listed struct {
	Key  string  `json:"key"`
	Path string  `json:"path"` // its place on the phone, as the computer will name it ("Camera/IMG_1.jpg")
	Size int64   `json:"size"`
	Time float64 `json:"time"` // seconds
}

type described struct {
	listed
	quick, sha string
}

// Send sends the phone's photos and videos that the computer wants. list is JSON [{key, path, size, time}];
// files reads them. It returns when all are dealt with, when StopSending is called (nil), or on a problem that
// stops the run (an error in words). A file that can't be read now is skipped and tried next time.
func (c *Core) Send(list string, files Files) error {
	c.mu.Lock()
	p, client := c.paired, c.client
	c.mu.Unlock()
	if p == nil || client == nil {
		return errNotPaired
	}
	var all []listed
	if err := json.Unmarshal([]byte(list), &all); err != nil {
		return err
	}
	st := &c.sending
	switch st.start() {
	case runGoing:
		return nil // (a run is going: it sends these too, or the next one will)
	case runStopping:
		// a stopped run is finishing its chunk (the job it belonged to was replaced): wait for it, then run
		for deadline := time.Now().Add(2 * time.Minute); st.start() != runStarted; time.Sleep(50 * time.Millisecond) {
			if time.Now().After(deadline) {
				return nil
			}
		}
	}
	defer st.end()
	sent, err := openSent(c.stateDir)
	if err != nil {
		return err
	}
	defer sent.close()

	var todo []listed
	for _, f := range all {
		if !sent.has(f.Key, f.Path, f.Size, f.Time) {
			todo = append(todo, f)
		}
	}
	st.set(func() { st.Sending, st.Done, st.Left, st.Problem = true, len(all)-len(todo), len(todo), "" })
	defer st.set(func() { st.Sending = false })

	s := &sender{c: client, host: p.Host, token: p.Token, files: files, sent: sent, st: st}
	for i := 0; i < len(todo); i += batch {
		if st.stop.Load() {
			return nil
		}
		if err := s.batch(todo[i:min(i+batch, len(todo))]); err != nil {
			st.set(func() { st.Problem = err.Error() })
			return err
		}
	}
	return nil
}

// StopSending stops the run going after the chunk on its way (the phone wants its time back). With no run going,
// it does nothing.
func (c *Core) StopSending() {
	st := &c.sending
	st.runMu.Lock()
	defer st.runMu.Unlock()
	if st.running.Load() {
		st.stop.Store(true)
	}
}

const (
	runStarted = iota
	runGoing
	runStopping
)

// start begins a run if none is going; otherwise it says whether the one going was stopped.
func (st *sendState) start() int {
	st.runMu.Lock()
	defer st.runMu.Unlock()
	switch {
	case !st.running.Load():
		st.running.Store(true)
		return runStarted
	case st.stop.Load():
		return runStopping
	default:
		return runGoing
	}
}

// end ends the run; a stop ends that run only.
func (st *sendState) end() {
	st.runMu.Lock()
	defer st.runMu.Unlock()
	st.stop.Store(false)
	st.running.Store(false)
}

// Status is JSON {sending, done, left, lastSent, problem}.
func (c *Core) Status() string {
	st := &c.sending
	st.mu.Lock()
	defer st.mu.Unlock()
	b, _ := json.Marshal(st)
	return string(b)
}

func (st *sendState) set(f func()) {
	st.mu.Lock()
	defer st.mu.Unlock()
	f()
}

type sender struct {
	c           *http.Client
	host, token string
	files       Files
	sent        *sentList
	st          *sendState
}

func (s *sender) batch(fs []listed) error {
	var ds []described
	for _, f := range fs {
		if s.st.stop.Load() {
			return nil
		}
		quick, sha, known := s.sent.fingerprinted(f.Key, f.Path, f.Size, f.Time)
		var err error
		if !known {
			quick, sha, err = fingerprints(s.files, f.Key, f.Size)
			if err == nil {
				s.sent.remember(f.Key, f.Path, f.Size, f.Time, quick, sha)
			}
		}
		if err == nil && grown(s.files, f) {
			err = errGrown
		}
		if err != nil {
			s.st.set(func() { s.st.Left-- })
			continue // (gone or changed since it was listed: next time)
		}
		ds = append(ds, described{listed: f, quick: quick, sha: sha})
	}
	if len(ds) == 0 {
		return nil
	}
	ask := map[string]any{"files": func() []map[string]any {
		out := make([]map[string]any, 0, len(ds))
		for _, d := range ds {
			out = append(out, map[string]any{"sha256": d.sha, "fingerprint": d.quick, "size": d.Size, "path": d.Path, "time": d.Time})
		}
		return out
	}()}
	var answer struct {
		Want []struct {
			Sha256   string `json:"sha256"`
			Received int64  `json:"received"`
		} `json:"want"`
	}
	if err := s.call(http.MethodPost, "/api/phone/have", ask, &answer); err != nil {
		return err
	}
	want := map[string]int64{}
	for _, w := range answer.Want {
		want[w.Sha256] = w.Received
	}
	for _, d := range ds {
		if s.st.stop.Load() {
			return nil
		}
		from, wanted := want[d.sha]
		if wanted {
			whole, err := s.file(d, from)
			if err != nil {
				return err
			}
			if !whole {
				if s.st.stop.Load() {
					return nil
				}
				s.st.set(func() { s.st.Left-- })
				continue // (couldn't be read: next time)
			}
		}
		if err := s.sent.mark(d.Key, d.Path, d.Size, d.Time, d.sha); err != nil {
			return err
		}
		s.st.set(func() {
			s.st.Done++
			s.st.Left--
			if wanted {
				s.st.LastSent = float64(time.Now().Unix())
			}
		})
	}
	return nil
}

var errGrown = errors.New("longer than listed: still being written")

// grown: the file has more than its listed size (a video still being written), so it waits for the next run.
func grown(files Files, f listed) bool {
	b, _ := files.Read(f.Key, f.Size, 1)
	return len(b) > 0
}

// file sends one file from the byte the computer has; true once it's whole there, false to leave it for the next
// run (it couldn't be read, or the computer wouldn't take it as it is now).
func (s *sender) file(d described, from int64) (bool, error) {
	for from < d.Size {
		b, err := s.files.Read(d.Key, from, min(chunkSize, d.Size-from))
		if len(b) == 0 {
			return false, nil
		}
		_ = err
		q := url.Values{"path": {d.Path}, "time": {strconv.FormatFloat(d.Time, 'f', -1, 64)}}
		req, _ := http.NewRequest(http.MethodPut, "https://"+s.host+"/api/phone/file/"+d.sha+"?"+q.Encode(), bytes.NewReader(b))
		req.Header.Set("Authorization", "Bearer "+s.token)
		req.Header.Set("Content-Range", fmt.Sprintf("bytes %d-%d/%d", from, from+int64(len(b))-1, d.Size))
		resp, err := s.c.Do(req)
		if err != nil {
			return false, errNoReach
		}
		var got struct {
			Received int64 `json:"received"`
		}
		_ = json.NewDecoder(resp.Body).Decode(&got)
		resp.Body.Close()
		switch resp.StatusCode {
		case http.StatusOK, http.StatusConflict: // (409: carry on from what it has)
			if got.Received == from || got.Received > d.Size || (resp.StatusCode == http.StatusOK && got.Received < from) {
				return false, nil // (no progress: another run has it, or the answer makes no sense; next time)
			}
			from = got.Received
		case http.StatusInsufficientStorage:
			return false, errDiskFull
		case http.StatusForbidden:
			return false, errors.New("Your computer doesn't know this phone any more. Pair it again.")
		case http.StatusBadRequest, http.StatusUnprocessableEntity:
			s.sent.forget(d.Key, d.Path) // (changed since it was read: fingerprinted again next time)
			return false, nil
		default:
			return false, fmt.Errorf("Your computer couldn't take %s (%d).", d.Path, resp.StatusCode)
		}
		if s.st.stop.Load() && from < d.Size {
			return false, nil
		}
	}
	return true, nil
}

func (s *sender) call(method, path string, body, into any) error {
	b, _ := json.Marshal(body)
	req, _ := http.NewRequest(method, "https://"+s.host+path, bytes.NewReader(b))
	req.Header.Set("Authorization", "Bearer "+s.token)
	req.Header.Set("Content-Type", "application/json")
	resp, err := s.c.Do(req)
	if err != nil {
		return errNoReach
	}
	defer resp.Body.Close()
	switch resp.StatusCode {
	case http.StatusOK:
		return json.NewDecoder(resp.Body).Decode(into)
	case http.StatusForbidden:
		return errors.New("Your computer doesn't know this phone any more. Pair it again.")
	}
	return fmt.Errorf("Your computer answered %d.", resp.StatusCode)
}
