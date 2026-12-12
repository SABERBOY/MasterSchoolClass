package main

import (
	"encoding/json"
	"fmt"
)

// Examples are fixed before validation. These are authored hints, not target labels at inference.
const catalog = "A tactical video game. Preserve BLUE HP and contest the middle. Classify the next movement from the visible state. Relative health, distance, available protection and optional momentum matter. Retreat opens space. Hold needs a nearby live pad. Push approaches. Surround spreads at close quarters. Flank changes angle without a head-on contest. Output a single move."

func card(q Query) string {
	hp, gap, pad := "EVEN", "MID", "FAR"
	if q.Blue*100 < 65*q.Red {
		hp = "BEHIND"
	} else if q.Blue > q.Red+70 {
		hp = "AHEAD"
	}
	if q.Range > 10 {
		gap = "LONG"
	} else if q.Range < 5 {
		gap = "CLOSE"
	}
	if q.Pad < 0 {
		pad = "NONE"
	} else if q.Pad < 3.6 {
		pad = "NEAR"
	}
	text := fmt.Sprintf("HP %d/%d Units %d/%d Distance %.1f Pad %.1f | %s %s %s", q.Blue, q.Red, q.Allies, q.Rivals, q.Range, q.Pad, hp, gap, pad)
	if q.History {
		trend := "STEADY"
		if q.Net <= -16 {
			trend = "LOSING"
		} else if q.Net >= 25 {
			trend = "GAINING"
		}
		text += fmt.Sprintf(" | trend %s (HP lead change %+d, closing %+.1f)", trend, q.Net, q.Closing)
	}
	return text
}

func exampleCards(q Query) []byte {
	demos := []struct {
		state Query
		label string
	}{
		{Query{Blue: 500, Red: 500, Allies: 5, Rivals: 5, Range: 19, Pad: 4}, "Push"},
		{Query{Blue: 280, Red: 271, Allies: 5, Rivals: 5, Range: 7, Pad: 1}, "Hold"},
		{Query{Blue: 146, Red: 279, Allies: 3, Rivals: 4, Range: 3, Pad: 5}, "Retreat"},
		{Query{Blue: 302, Red: 288, Allies: 4, Rivals: 4, Range: 8, Pad: 6}, "Flank"},
		{Query{Blue: 180, Red: 174, Allies: 3, Rivals: 3, Range: 2, Pad: 4}, "Surround"},
		{Query{Blue: 371, Red: 336, Allies: 5, Rivals: 5, Range: 7, Pad: -1, History: true, Net: -10, Closing: 1}, "Flank"},
		{Query{Blue: 196, Red: 188, Allies: 3, Rivals: 3, Range: 3, Pad: 1, History: true, Net: 39, Closing: 2}, "Surround"},
		{Query{Blue: 195, Red: 195, Allies: 3, Rivals: 4, Range: 3, Pad: -1, History: true, Net: -31, Closing: 1}, "Retreat"},
		{Query{Blue: 270, Red: 120, Allies: 4, Rivals: 2, Range: 7, Pad: 2, History: true, Net: 41, Closing: 1}, "Push"},
		{Query{Blue: 196, Red: 188, Allies: 3, Rivals: 3, Range: 3, Pad: 1, History: true, Net: -24, Closing: 1}, "Hold"},
	}
	messages := []map[string]string{{"role": "system", "content": catalog}}
	for _, d := range demos {
		messages = append(messages, map[string]string{"role": "user", "content": card(d.state)}, map[string]string{"role": "assistant", "content": d.label})
	}
	q.Range, q.Pad, q.Closing = rounded(q.Range), rounded(q.Pad), rounded(q.Closing)
	messages = append(messages, map[string]string{"role": "user", "content": card(q)})
	b, _ := json.Marshal(map[string]any{"model": "lab-qwen", "temperature": 0, "seed": 17, "max_tokens": 8,
		"messages": messages, "structured_outputs": map[string]any{"choice": tags}})
	return b
}
