package main

import "sync"

// One state bit per game. Set when the two frozen proposals first differ.
// It is updated at submission, before the receiver decides to use the posture.
type firstOpportunity struct {
    lock sync.Mutex
    seen map[string]bool
}

func (f *firstOpportunity) choose(episode string, id int, a []float64, rule int, which string) []float64 {
    b := append([]float64(nil), a...)
    b[rule] += .02
    f.lock.Lock()
    defer f.lock.Unlock()
    if f.seen == nil { f.seen = make(map[string]bool) }
    if id == 1 { delete(f.seen, episode) }
    past := f.seen[episode]
    flip := pick3(a) != pick3(b)
    if flip { f.seen[episode] = true }
    if (which == "first" && !past && flip) || (which == "later" && past) {
        return b
    }
    return a
}

var opportunity firstOpportunity
