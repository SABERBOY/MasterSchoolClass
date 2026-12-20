package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"
	"testing"
	"time"
)

type testParallelDo func(*http.Request) (*http.Response, error)

func (f testParallelDo) RoundTrip(q *http.Request) (*http.Response, error) { return f(q) }

func TestFanTeacher(t *testing.T) {
	for _, mode := range []string{"reverse", "tie", "partial", "http", "network"} {
		t.Run(mode, func(t *testing.T) {
			q := Query{Blue: 416, Red: 273, Allies: 5, Rivals: 4, Range: 10, Pad: 2, Tick: 5}
			slots := map[string]int{}
			for i := range tags {
				slots[string(probeWire(q, "v9e", i))] = i
			}
			all := make(chan int, 5)
			release := [5]chan struct{}{}
			for i := range release {
				release[i] = make(chan struct{})
			}
			ctx, stop := context.WithTimeout(context.Background(), 5*time.Second)
			defer stop()
			client := &http.Client{Transport: testParallelDo(func(req *http.Request) (*http.Response, error) {
				data, err := io.ReadAll(req.Body)
				idx, found := slots[string(data)]
				if err != nil || !found {
					return nil, fmt.Errorf("incorrect question")
				}
				all <- idx
				select {
				case <-release[idx]:
				case <-ctx.Done():
					return nil, ctx.Err()
				}
				status := 200
				score := idx + 1
				if mode == "tie" {
					score = 1
				}
				body := fmt.Sprintf(`{"choices":[{"message":{"content":"Y"},"finish_reason":"stop","logprobs":{"content":[{"top_logprobs":[{"token":"N","logprob":-%d},{"token":"Y","logprob":0}]}]}}],"usage":{"prompt_tokens":%d,"completion_tokens":1}}`, score, 101+idx)
				if idx == 2 {
					switch mode {
					case "partial":
						body = "{}"
					case "http":
						status = 503
					case "network":
						return nil, fmt.Errorf("loopback fixture")
					}
				}
				return &http.Response{StatusCode: status, Body: io.NopCloser(strings.NewReader(body))}, nil
			})}
			s := &bridge{client: client, url: "http://127.0.0.1/"}
			var r Reply
			var raw []byte
			completed := make(chan error, 1)
			go func() {
				var err error
				raw, err = s.fanProbe(ctx, q, &r)
				completed <- err
			}()
			seen := map[int]bool{}
			for range tags {
				select {
				case i := <-all:
					seen[i] = true
				case <-ctx.Done():
					t.Fatal("not all five questions in flight")
				}
			}
			if len(seen) != 5 {
				t.Fatal("worker mismatch")
			}
			for i := 4; i >= 0; i-- {
				close(release[i])
				time.Sleep(3 * time.Millisecond)
			}
			err := <-completed
			var packets []json.RawMessage
			if json.Unmarshal(raw, &packets) != nil || len(packets) != 5 || len(r.Probes) != 5 {
				t.Fatal("lost observation")
			}
			for i, p := range r.Probes {
				if p.Tag != tags[i] || p.EndNS < p.BeginNS || string(packets[i]) != string(probeWire(q, "v9e", i)) {
					t.Fatal("wrong correspondence")
				}
			}
			if mode == "reverse" || mode == "tie" {
				if err != nil || r.Input != 515 || r.Output != 5 ||
					mode == "reverse" && r.Tag != tags[4] || mode == "tie" && r.Tag != tags[0] {
					t.Fatalf("ranking err=%v, choice=%s", err, r.Tag)
				}
			} else if err == nil || r.Tag != "" || r.Input != 412 || r.Output != 4 {
				t.Fatal("failure treated as complete or successful charges lost")
			}
		})
	}
}
