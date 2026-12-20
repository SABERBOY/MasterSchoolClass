package main

import (
	"flag"
	"sync"
	"time"
)

// The delay-study binary is launched once per block in one of two modes.
// Counters are scoped to an episode and consumed only on a paid opportunity.
var shortPause = flag.Bool("pause", false, "after a 350 ms timeout, bypass two eligible requests")

type delays struct {
	mu   sync.Mutex
	left map[string]int
}

func patience() time.Duration {
	if *shortPause {
		return 350 * time.Millisecond
	}
	return 1400 * time.Millisecond
}

func (d *delays) expired(episode string) {
	if !*shortPause {
		return
	}
	d.mu.Lock()
	defer d.mu.Unlock()
	if d.left == nil {
		d.left = make(map[string]int)
	}
	d.left[episode] = 2
}

func (d *delays) skip(episode string, eligible bool) bool {
	if !eligible || !*shortPause {
		return false
	}
	d.mu.Lock()
	defer d.mu.Unlock()
	if d.left[episode] == 0 {
		return false
	}
	d.left[episode]--
	if d.left[episode] == 0 {
		delete(d.left, episode)
	}
	return true
}
