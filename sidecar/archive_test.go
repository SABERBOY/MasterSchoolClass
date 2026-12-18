package main

// Re-generate the JSON actually visible to the model, including order, examples
// and rounding, from every archived Go query. No vLLM or network is involved.
import (
	"bufio"
	"bytes"
	"compress/gzip"
	"encoding/json"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestArchivedWire(t *testing.T) {
	root := os.Getenv("LAB_EVIDENCE")
	if root == "" {
		t.Skip("Set LAB_EVIDENCE for the exhaustive offline transcript check")
	}
	old := template
	defer func() { template = old }()
	calls, questions, files := 0, 0, 0
	err := filepath.WalkDir(root, func(path string, entry os.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if entry.Name() != "rpc.jsonl" && entry.Name() != "rpc.jsonl.gz" {
			return nil
		}
		cfg, e := os.ReadFile(filepath.Join(filepath.Dir(path), "protocol.json"))
		if os.IsNotExist(e) {
			cfg, e = os.ReadFile(filepath.Join(filepath.Dir(path), "plan.json"))
		}
		if e != nil {
			return e
		}
		var plan struct {
			Version string `json:"version"`
			Kind    string `json:"kind"`
		}
		if e = json.Unmarshal(cfg, &plan); e != nil {
			return e
		}
		template = plan.Version
		if template == "" {
			template = plan.Kind
		}
		if template == "" {
			t.Fatalf("missing version %s", path)
		}
		f, e := os.Open(path)
		if e != nil {
			return e
		}
		defer f.Close()
		var rd io.Reader = f
		if strings.HasSuffix(path, ".gz") {
			z, e := gzip.NewReader(f)
			if e != nil {
				return e
			}
			defer z.Close()
			rd = z
		}
		scanner := bufio.NewScanner(rd)
		scanner.Buffer(make([]byte, 8192), 1<<20)
		numbers := 0
		for scanner.Scan() {
			var item struct {
				Query Query           `json:"query"`
				Wire  json.RawMessage `json:"wire"`
			}
			if e = json.Unmarshal(scanner.Bytes(), &item); e != nil {
				return e
			}
			numbers++
			var want []byte
			if probeVariant(template) {
				group := make([]json.RawMessage, 0, len(tags))
				for n := range tags {
					idx := n
					if strings.HasSuffix(template, "-reverse") {
						idx = len(tags) - 1 - n
					}
					group = append(group, probeWire(item.Query, template, idx))
				}
				want, e = json.Marshal(group)
				if e != nil {
					return e
				}
				questions += len(tags)
			} else {
				want = body(item.Query)
				questions++
			}
			if !bytes.Equal(want, item.Wire) {
				t.Fatalf("wire mismatch: %s at line %d, version %s", path, numbers, template)
			}
		}
		if numbers == 0 {
			t.Fatalf("empty log %s", path)
		}
		files++
		calls += numbers
		return scanner.Err()
	})
	if err != nil {
		t.Fatal(err)
	}
	if calls == 0 || files == 0 {
		t.Fatal("missing RPC archive")
	}
	t.Logf("Matched %d files, %d requests, %d prompts including warmups", files, calls, questions)
}
