// SPDX-License-Identifier: AGPL-3.0-or-later

package homepixcore

import "testing"

func pattern(n int) []byte {
	b := make([]byte, n)
	for i := range b {
		b[i] = byte(i % 251)
	}
	return b
}

// The values homepix_server.media.fingerprint.quick_hash and hashlib.sha256 give for the same bytes: the computer
// and the phone must agree, or `have` can't spot what the library already has.
func TestFingerprintsMatchTheComputers(t *testing.T) {
	for _, tc := range []struct {
		n           int
		quick, full string
	}{
		{100_000, "1bbf6a359caf7c5beccb72bb5639809734df2f4a", "cd2df694e424bc7968cc37f47751019e5ca0cd1bdf2e479ea537c3a1c32ee1aa"},
		{300_000, "35bdb4ddd9ded250489ca26d0bbd57569923698e", "3c65ea93424a9c362fec0e3a69ea36031e8a358441479dd665cc6110eabe7b08"},
	} {
		files := memFiles{"a": pattern(tc.n)}
		quick, full, err := fingerprints(files, "a", int64(tc.n))
		if err != nil || quick != tc.quick || full != tc.full {
			t.Errorf("%d bytes: %s %s %v", tc.n, quick, full, err)
		}
	}
}
