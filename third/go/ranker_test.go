package main

import (
	"encoding/json"
	"math"
	"os"
	"testing"
)

func TestThirdParity(t *testing.T) {
	path := os.Getenv("THIRD_FIXTURES")
	if path == "" {
		t.Fatal("missing fixtures")
	}
	raw, e := os.ReadFile(path)
	if e != nil {
		t.Fatal(e)
	}
	type point struct {
		Obs              public
		Probes, Expected []float64
		Pick             int
	}
	var rows []struct {
		Model head3
		Cases []point
	}
	if e = json.Unmarshal(raw, &rows); e != nil {
		t.Fatal(e)
	}
	if len(rows) < 3 {
		t.Fatal("incomplete tests")
	}
	checked := 0
	for _, r := range rows {
		for _, c := range r.Cases {
			a := r.Model.predict(c.Obs, c.Probes)
			for j, v := range a {
				if math.Abs(v-c.Expected[j]) > 1e-9 {
					t.Fatalf("value drift %s %d %.12g %.12g", r.Model.Kind, j, v, c.Expected[j])
				}
			}
			if pick3(a) != c.Pick {
				t.Fatalf("wrong choice for %s", r.Model.Kind)
			}
			if r.Model.Kind == "Score" {
				b := r.Model.predict(public{}, c.Probes)
				for j, v := range a {
					if b[j] != v {
						t.Fatal("extra observation in score-only model")
					}
				}
			}
			if r.Model.Kind == "State" {
				b := r.Model.predict(c.Obs, nil)
				for j, v := range a {
					if b[j] != v {
						t.Fatal("learned control consumed a probe")
					}
				}
			}
			checked++
		}
	}
	if pick3([]float64{0., 0., 0., 0., 0.}) != 0 {
		t.Fatal("unstable tie")
	}
	t.Log("verified cross-language cases", checked)
}
