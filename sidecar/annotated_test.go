package main

import (
	"strings"
	"testing"
)

func TestAnnotated(t *testing.T) {
	q := Query{Request: 4, Episode: "secret_1739", Blue: 200, Red: 417, Allies: 2, Rivals: 5, Range: 4.92, Pad: -1, Closing: 1, Net: -5, Active: "Push"}
	b := string(annotated(q))
	if !strings.Contains(b, "severely behind. Rivals very close. Protection unavailable.") || strings.Contains(b, q.Episode) {
		t.Fatal(b)
	}
	q.Active = "Retreat"
	q.Net = 70
	q.Closing = -1
	q.Tick = 250
	q.Episode = "other"
	if b != string(annotated(q)) {
		t.Fatal("hidden state in prompt")
	}
	q.History = true
	if !strings.Contains(string(annotated(q)), "Recent trend") {
		t.Fatal("history ignored")
	}
	q.Range = 10
	q.Blue = 271
	q.Pad = 3.6
	if classify(q) != "Blue is severely behind. Rivals in reach. Protection distant." {
		t.Fatal(classify(q))
	}
}
