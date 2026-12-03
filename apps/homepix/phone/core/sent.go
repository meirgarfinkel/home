// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"database/sql"
	"os"
	"path/filepath"

	_ "modernc.org/sqlite" // (pure Go: gomobile needs no C)
)

const sentFile = "sent.db"

// sentList remembers, by a file's path, size and time on the phone: each file dealt with (sent whole, or not
// wanted), so an unchanged one is never read or asked about again; and each file's fingerprints once made, so a
// run cut short doesn't read whole files again before it can ask.
type sentList struct{ db *sql.DB }

func openSent(stateDir string) (*sentList, error) {
	db, err := sql.Open("sqlite", filepath.Join(stateDir, sentFile)+"?_pragma=busy_timeout(5000)")
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(1)
	if _, err := db.Exec(`CREATE TABLE IF NOT EXISTS sent (path TEXT PRIMARY KEY, size INTEGER, time REAL, sha256 TEXT);
		CREATE TABLE IF NOT EXISTS seen (path TEXT PRIMARY KEY, size INTEGER, time REAL, quick TEXT, sha256 TEXT)`); err != nil {
		db.Close()
		return nil, err
	}
	return &sentList{db: db}, nil
}

// forgetSent forgets everything: a new pairing, or signing out.
func forgetSent(stateDir string) {
	for _, suffix := range []string{"", "-wal", "-shm", "-journal"} {
		_ = os.Remove(filepath.Join(stateDir, sentFile+suffix))
	}
}

func (s *sentList) has(path string, size int64, time float64) bool {
	var n int
	err := s.db.QueryRow(`SELECT COUNT(*) FROM sent WHERE path = ? AND size = ? AND time = ?`, path, size, time).Scan(&n)
	return err == nil && n > 0
}

func (s *sentList) mark(path string, size int64, time float64, sha string) error {
	_, err := s.db.Exec(`INSERT OR REPLACE INTO sent (path, size, time, sha256) VALUES (?, ?, ?, ?)`, path, size, time, sha)
	if err == nil {
		_, err = s.db.Exec(`DELETE FROM seen WHERE path = ?`, path)
	}
	return err
}

// fingerprinted gives a file's fingerprints if they were made for this size and time.
func (s *sentList) fingerprinted(path string, size int64, time float64) (quick, sha string, ok bool) {
	err := s.db.QueryRow(`SELECT quick, sha256 FROM seen WHERE path = ? AND size = ? AND time = ?`, path, size, time).Scan(&quick, &sha)
	return quick, sha, err == nil
}

func (s *sentList) remember(path string, size int64, time float64, quick, sha string) {
	_, _ = s.db.Exec(`INSERT OR REPLACE INTO seen (path, size, time, quick, sha256) VALUES (?, ?, ?, ?, ?)`, path, size, time, quick, sha)
}

func (s *sentList) close() { _ = s.db.Close() }
