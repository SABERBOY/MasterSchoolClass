package main

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestVisibility(t *testing.T) {
	q := Query{Request: 1, Episode: "hidden", Closing: 9, Net: -7, Active: "Push"}
	b := string(body(q))
	q.Episode = "new"
	q.Closing = 0
	q.Net = 0
	q.Request = 99
	q.Tick = 220
	if b != string(body(q)) || strings.Contains(b, "hidden") {
		t.Fatal("hidden state leaked")
	}
	q.History = true
	if b == string(body(q)) {
		t.Fatal("missing history")
	}
}
func TestParse(t *testing.T) {
	for _, tag := range []string{"Hold", "unknown", "Push or Flank"} {
		fn := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.Write([]byte(`{"choices":[{"message":{"content":"` + tag + `"},"finish_reason":"stop"}],"usage":{"prompt_tokens":14,"completion_tokens":2}}`))
		})
		server := httptest.NewServer(fn)
		b := bridge{client: server.Client(), url: server.URL}
		r := new(Reply)
		err := b.chat(context.Background(), body(Query{}), r)
		server.Close()
		if (err == nil) != (tag == "Hold") || r.Input != 14 || r.Output != 2 {
			t.Fatal("schema")
		}
	}
}
func TestInFlight(t *testing.T) {
	q := &Query{Episode: "trial", Blue: 100, Red: 100, Allies: 1, Rivals: 1, Request: 2, Active: "Push"}
	b := bridge{busy: map[string]bool{"trial": true}, mock: true}
	if _, err := b.Select(context.Background(), q); err == nil {
		t.Fatal("accepted concurrent request")
	}
	delete(b.busy, "trial")
	r, err := b.Select(context.Background(), q)
	if err != nil || r.Backend != "fixture" || r.Input != 0 || r.Tag != "Push" || len(b.busy) != 0 {
		t.Fatal("transport fixture")
	}
}
