package main

import "testing"

func TestEpisodeBoundary(t *testing.T) {
    for j, mode := range []string{"first", "later"} {
        var f firstOpportunity
        p := []float64{.01, 0., 0., 0., 0.}
        b := []float64{.05, 0., 0., 0., 0.}
        if pick3(f.choose("a", 1, b, 1, mode)) != 0 { t.Fatal("not an opportunity") }
        if pick3(f.choose("a", 2, p, 1, mode)) != 1-j { t.Fatal("first") }
        if pick3(f.choose("b", 1, p, 1, mode)) != 1-j { t.Fatal("other game") }
        if pick3(f.choose("a", 3, p, 1, mode)) != j { t.Fatal("subsequent") }
        if pick3(f.choose("a", 1, p, 1, mode)) != 1-j { t.Fatal("reset") }
        if p[1] != 0 { t.Fatal("raw scores mutated") }
    }
}
