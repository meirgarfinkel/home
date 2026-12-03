// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"database/sql"
	"path/filepath"

	_ "modernc.org/sqlite" // (pure Go: gomobile needs no C)
)

// sentList remembers each file dealt with (sent whole, or not wanted), by its path, size and time on the phone,
// so an unchanged file is never read or asked about again.
type sentList struct{ db *sql.DB }

func openSent(stateDir string) (*sentList, error) {
	db, err := sql.Open("sqlite", filepath.Join(stateDir, "sent.db"))
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(1)
	if _, err := db.Exec(`CREATE TABLE IF NOT EXISTS sent (path TEXT PRIMARY KEY, size INTEGER, time REAL, sha256 TEXT)`); err != nil {
		db.Close()
		return nil, err
	}
	return &sentList{db: db}, nil
}

func (s *sentList) has(path string, size int64, time float64) bool {
	var n int
	err := s.db.QueryRow(`SELECT COUNT(*) FROM sent WHERE path = ? AND size = ? AND time = ?`, path, size, time).Scan(&n)
	return err == nil && n > 0
}

func (s *sentList) mark(path string, size int64, time float64, sha string) error {
	_, err := s.db.Exec(`INSERT OR REPLACE INTO sent (path, size, time, sha256) VALUES (?, ?, ?, ?)`, path, size, time, sha)
	return err
}

func (s *sentList) close() { _ = s.db.Close() }
