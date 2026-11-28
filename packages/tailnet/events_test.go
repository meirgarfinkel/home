// SPDX-License-Identifier: Apache-2.0
package main

import (
	"bytes"
	"encoding/json"
	"testing"
)

func TestEmitWritesOneJSONLine(t *testing.T) {
	var buf bytes.Buffer
	old := emitter
	emitter = json.NewEncoder(&buf)
	defer func() { emitter = old }()

	emit(event{Type: "ready", URL: "https://x"})

	if got := buf.String(); got != "{\"type\":\"ready\",\"url\":\"https://x\"}\n" {
		t.Errorf("emit wrote %q", got)
	}
}
