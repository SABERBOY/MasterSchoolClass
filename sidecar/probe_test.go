package main

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestNoHiddenRankingFields(t *testing.T) {
	for _, version := range []string{"v9c", "v9e"} {
		q := Query{Blue: 330, Red: 356, Allies: 4, Rivals: 5, Range: 5.4, Pad: -1, History: false}
		for i := range tags {
			base := probeWire(q, version, i)
			q.Active = "Retreat"
			q.Request = 20
			q.Tick = 123
			q.Episode = "hidden"
			q.Net = -50
			q.Closing = 3
			if string(base) != string(probeWire(q, version, i)) || strings.Contains(string(base), "hidden") {
				t.Fatal("observation")
			}
			if string(base) != string(probeWire(q, version+"-reverse", i)) {
				t.Fatal("probe conditioning changed")
			}
			q.History = true
			if string(base) == string(probeWire(q, version, i)) {
				t.Fatal("missing trend")
			}
			q.History = false
		}
	}
}
func TestRankTieAndFailure(t *testing.T) {
	raw := `{"choices":[{"message":{"content":"Y"},"finish_reason":"stop","logprobs":{"content":[{"top_logprobs":[{"token":"Y","logprob":-0.3},{"token":"N","logprob":-1.3}]}]}}],"usage":{"prompt_tokens":12,"completion_tokens":2}}`
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.Write([]byte(raw)) }))
	defer server.Close()
	s := bridge{client: server.Client(), url: server.URL}
	r := new(Reply)
	_, err := s.probe(context.Background(), Query{}, "v9c-reverse", r)
	if err != nil || r.Input != 60 || r.Output != 10 || len(r.Probes) != 5 || r.Tag != "Surround" {
		t.Fatal("tie, tokens or bundle")
	}
	raw = strings.Replace(raw, `"N"`, `"K"`, 1)
	r = new(Reply)
	_, err = s.probe(context.Background(), Query{}, "v9c", r)
	if err == nil || r.Tag != "" {
		t.Fatal("missing score")
	}
}
