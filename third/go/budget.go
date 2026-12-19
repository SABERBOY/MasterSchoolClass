package main

import (
	"context"
	"encoding/json"
	"fmt"
	"math"
	"os"
)

type costPlan struct {
	Full, Student, One head3
	Index              int
	Cuts               map[string]float64
}

var expense costPlan
var route string

func loadPlan(path, name string) error {
	data, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	if err = json.Unmarshal(data, &expense); err != nil {
		return err
	}
	if expense.Full.Kind != "Fusion" || expense.Student.Kind != "State" ||
		expense.One.Kind != "Fusion" || expense.Index < 0 || expense.Index >= len(tags) {
		return fmt.Errorf("missing estimator")
	}
	if _, ok := expense.Cuts[name]; !ok && name != "One" && name != "Student" && name != "SkipHold" {
		return fmt.Errorf("unknown inference mode")
	}
	route = name
	return nil
}

func margin3(v []float64) float64 {
	first, second := math.Inf(-1), math.Inf(-1)
	for _, x := range v {
		if x > first {
			first, second = x, first
		} else if x > second {
			second = x
		}
	}
	return math.RoundToEven((first-second)*1e10) / 1e10
}

func (c *costPlan) source(o public, mode string) (string, []float64) {
	switch mode {
	case "SkipHold":
		if rule3(o) == 3 {
			return "HoldRule", []float64{0, 0, 0, 1, 0}
		}
		return "Full", nil
	case "One":
		return "Probe", nil
	}
	values := c.Student.predict(o, nil)
	if mode == "Student" || margin3(values) > c.Cuts[mode] {
		return "Local", values
	}
	return "Full", nil
}

func (s *bridge) applyBudget(ctx context.Context, q Query, r *Reply) ([]byte, error) {
	o := observe(q)
	r.Backend = "hybrid"
	if route == "Student" {
		r.Backend = "local"
	}
	r.Source, r.Ranks = expense.source(o, route)
	r.Original = tags[rule3(o)]
	var wire []byte
	switch r.Source {
	case "Probe":
		j := expense.Index
		b := probeWire(q, "v9e", j)
		wire, _ = json.Marshal([]json.RawMessage{b})
		p := Probe{Tag: tags[j]}
		if err := s.evaluateProbe(ctx, b, &p); err != nil {
			return wire, err
		}
		r.Input, r.Output = p.Input, p.Output
		r.Probes = []Probe{p}
		f := make([]float64, len(tags))
		f[j] = p.Value
		r.Ranks = expense.One.predict(o, f)
	case "Full":
		var err error
		wire, err = s.probe(ctx, q, "v9e", r)
		if err != nil {
			return wire, err
		}
		r.Original = r.Tag
		var f []float64
		for _, p := range r.Probes {
			f = append(f, p.Value)
		}
		r.Ranks = expense.Full.predict(o, f)
	case "HoldRule", "Local":
		// No request is sent. The audit wire is nil and both token counters remain zero.
	default:
		return nil, fmt.Errorf("unknown source")
	}
	r.Tag = tags[pick3(r.Ranks)]
	return wire, nil
}
