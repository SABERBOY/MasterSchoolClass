package main

import (
	"context"
	"encoding/json"
	"fmt"
	"math"
	"os"
)

// All values below are derived only from the proposal-time public observation.
type public [8]float64

func observe(q Query) public {
	return public{float64(q.Blue), float64(q.Red), float64(q.Allies), float64(q.Rivals),
		rounded(q.Range), rounded(q.Pad), float64(q.Net), rounded(q.Closing)}
}

type node3 struct {
	Feature     int
	Cut         float64
	Left, Right *node3
	Value       []float64
}
type head3 struct {
	Kind   string
	Method string
	Prior  float64
	Linear [][]float64
	Base   []float64
	Trees  []node3
}

var head head3

func loadHead(path string) error {
	b, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	if err = json.Unmarshal(b, &head); err != nil {
		return err
	}
	if head.Kind != "Score" && head.Kind != "State" && head.Kind != "Fusion" {
		return fmt.Errorf("unknown estimator")
	}
	return nil
}

func rule3(o public) int {
	switch {
	case o[0]*100 < o[1]*65 && o[4] < 5:
		return 4
	case o[4] > 10 || o[0] > o[1]+70:
		return 1
	case o[5] >= 0 && o[5] < 3.6:
		return 3
	case o[4] < 5:
		return 0
	default:
		return 2
	}
}
func state3(o public) []float64 {
	a := o[0] / 500
	b := o[1] / 500
	c := o[2] / 5
	d := o[3] / 5
	return []float64{a, b, c, d, o[4] / 20, o[5] / 6, o[6] / 100, o[7] / 8, a - b, c - d}
}

func features3(o public, scores []float64, kind string) []float64 {
	var x []float64
	if kind != "Score" {
		x = state3(o)
	}
	if kind != "State" {
		for _, v := range scores {
			x = append(x, math.Max(-32, math.Min(32, v))/16)
		}
		for _, v := range scores {
			x = append(x, math.Tanh(v/8))
		}
	}
	return x
}

func prior3(o public, scores []float64, kind string) []float64 {
	prior := make([]float64, 5)
	if kind == "State" {
		prior[rule3(o)] = 1
		return prior
	}
	top := math.Inf(-1)
	for _, z := range scores {
		if z > top {
			top = z
		}
	}
	s := 0.0
	for j, z := range scores {
		prior[j] = math.Exp((z - top) / 4)
		s += prior[j]
	}
	for j := range prior {
		prior[j] /= s
	}
	return prior
}

func (m *head3) value(x []float64) []float64 {
	out := make([]float64, 5)
	if len(m.Linear) > 0 {
		f := append([]float64{1}, x...)
		for i, a := range x {
			for _, b := range x[i:] {
				f = append(f, a*b)
			}
		}
		for i, v := range f {
			for j, w := range m.Linear[i] {
				out[j] += v * w
			}
		}
	} else {
		copy(out, m.Base)
		for i := range m.Trees {
			n := &m.Trees[i]
			for n.Value == nil {
				if x[n.Feature] <= n.Cut {
					n = n.Left
				} else {
					n = n.Right
				}
			}
			for j, w := range n.Value {
				out[j] += w
			}
		}
	}
	return out
}
func (m *head3) predict(o public, scores []float64) []float64 {
	x := features3(o, scores, m.Kind)
	out := m.value(x)
	if m.Prior > 0 {
		p := prior3(o, scores, m.Kind)
		for i := range out {
			out[i] += m.Prior * p[i]
		}
	}
	return out
}
func pick3(values []float64) int {
	best := math.Inf(-1)
	z := -1
	for j, a := range values {
		if v := math.RoundToEven(a * 1e10); v > best {
			best = v
			z = j
		}
	}
	return z
}

func (s *bridge) applyHead(ctx context.Context, q Query, r *Reply) ([]byte, error) {
	o := observe(q)
	var scores []float64
	var b []byte
	r.Source = head.Kind
	if head.Kind == "State" {
		r.Backend = "local"
		r.Original = tags[rule3(o)]
	} else {
		r.Backend = "calibrated"
		var err error
		b, err = s.probe(ctx, q, "v9e", r)
		if err != nil {
			return b, err
		}
		r.Original = r.Tag
		for _, p := range r.Probes {
			scores = append(scores, p.Value)
		}
	}
	r.Ranks = head.predict(o, scores)
	r.Tag = tags[pick3(r.Ranks)]
	return b, nil
}
