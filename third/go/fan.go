package main

import (
	"context"
	"encoding/json"
	"sync"
	"time"
)

// Only the fixed Route65 teacher calls this function. One vote per slot, one
// common parent context, no cross-case cache and no early return on a failed slot.
func (s *bridge) fanProbe(ctx context.Context, q Query, r *Reply) ([]byte, error) {
	wire := make([]json.RawMessage, len(tags))
	probes := make([]Probe, len(tags))
	failures := make([]error, len(tags))
	for i, tag := range tags {
		wire[i] = probeWire(q, "v9e", i)
		probes[i].Tag = tag
	}
	var done sync.WaitGroup
	done.Add(len(tags))
	launch := make(chan struct{})
	base := time.Now()
	for i := range tags {
		go func(slot int) {
			defer done.Done()
			<-launch
			p := &probes[slot]
			p.BeginNS = time.Since(base).Nanoseconds()
			failures[slot] = s.evaluateProbe(ctx, wire[slot], p)
			p.EndNS = time.Since(base).Nanoseconds()
		}(i)
	}
	close(launch)
	done.Wait()
	encoded, err := json.Marshal(wire)
	if err != nil {
		return nil, err
	}
	r.Probes = probes
	winner := 0
	for i, p := range probes {
		r.Input += p.Input
		r.Output += p.Output
		if p.Value > probes[winner].Value {
			winner = i
		}
	}
	for _, err := range failures {
		if err != nil {
			return encoded, err
		}
	}
	r.Tag = tags[winner]
	return encoded, nil
}
