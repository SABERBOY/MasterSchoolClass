package main

import (
	"encoding/json"
	"fmt"
	"math"
)

// All categorical hints are functions of the numbers sent to both selectors.
// No comparison with the rule selector or with the outcome is made here.
const guide = `You control Blue in a five-a-side arena video game. Maximize remaining HP and time near the middle. Choose the most suitable posture now from five alternatives.
Push closes a distant gap to reach the middle or presses a strong advantage.
Retreat creates space to preserve fragile team members under severe pressure.
Hold keeps protection when a live pad is close and the rivals are already within reach.
Surround spreads Blue around tightly grouped nearby rivals, especially when Blue has enough members.
Flank shifts sideways for a new angle in a contested engagement without nearby protection.
Use the current situation and any recent trend. Return just the selected posture.`

func classify(q Query) string {
	gap := "in reach"
	if q.Range > 10 {
		gap = "out of reach"
	} else if q.Range < 5 {
		gap = "very close"
	}
	pad := "distant"
	if q.Pad < 0 {
		pad = "unavailable"
	} else if q.Pad < 3.6 {
		pad = "nearby"
	}
	hp := "competitive"
	if float64(q.Blue) < .65*float64(q.Red) {
		hp = "severely behind"
	} else if q.Blue > q.Red+70 {
		hp = "far ahead"
	}
	return fmt.Sprintf("Blue is %s. Rivals %s. Protection %s.", hp, gap, pad)
}

func rounded(x float64) float64 {
	return math.Round(x*10) / 10
}

func annotated(q Query) []byte {
	q.Range, q.Pad, q.Closing = rounded(q.Range), rounded(q.Pad), rounded(q.Closing)
	s := fmt.Sprintf("Blue %d HP with %d active. Red %d HP with %d active. Gap %.1f. Pad distance %.1f (-1 means none). %s", q.Blue, q.Allies, q.Red, q.Rivals, q.Range, q.Pad, classify(q))
	if q.History {
		s += fmt.Sprintf(" Recent trend over up to two seconds. Change in Blue's HP lead %+d. Change in gap %+.1f.", q.Net, -q.Closing)
	}
	b, _ := json.Marshal(map[string]any{"model": "lab-qwen", "temperature": 0, "seed": 17, "max_tokens": 8,
		"messages":           []map[string]string{{"role": "system", "content": guide}, {"role": "user", "content": s}},
		"structured_outputs": map[string]any{"choice": tags}})
	return b
}
