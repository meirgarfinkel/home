// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import (
	"crypto/sha1" //nolint:gosec // (the computer's quick fingerprint is SHA-1; it spots, it doesn't protect)
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"io"
	"strconv"
)

const (
	quickEdge = 64 << 10 // the quick fingerprint reads this much from each end
	readPiece = 1 << 20
)

// Files reads the phone's photos for the core: the app's own way in (Android content URIs, iPhone exports).
// Read returns up to size bytes from offset; fewer (or io.EOF) at the end.
type Files interface {
	Read(key string, offset int64, size int64) ([]byte, error)
}

// fingerprints reads a file once and gives its quick fingerprint (as homepix_server.media.fingerprint.quick_hash:
// SHA-1 of the size in decimal, the first 64 KiB and, past 128 KiB, the last 64 KiB) and its SHA-256.
func fingerprints(files Files, key string, size int64) (quick, full string, err error) {
	q := sha1.New() //nolint:gosec
	q.Write([]byte(strconv.FormatInt(size, 10)))
	f := sha256.New()
	var tail []byte
	var at int64
	for at < size {
		b, err := files.Read(key, at, min(readPiece, size-at))
		if len(b) == 0 {
			if err == nil || errors.Is(err, io.EOF) {
				return "", "", errors.New("the file got shorter while it was read")
			}
			return "", "", err
		}
		if at < quickEdge {
			q.Write(b[:min(int64(len(b)), quickEdge-at)])
		}
		if size > 2*quickEdge && at+int64(len(b)) > size-quickEdge {
			from := max(0, size-quickEdge-at)
			tail = append(tail, b[from:]...)
		}
		f.Write(b)
		at += int64(len(b))
	}
	q.Write(tail)
	return hex.EncodeToString(q.Sum(nil)), hex.EncodeToString(f.Sum(nil)), nil
}
