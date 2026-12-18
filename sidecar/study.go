package main

import (
	"encoding/json"
	"fmt"
	"strings"
)

// Positional mapping only. No choice is dropped in any v7 screen.
func studyCodes(v string) []string {
	if strings.HasPrefix(v, "v8") {
		switch studyVersion(v) {
		case "v8a":
			return []string{"A", "B", "C", "D", "E"}
		case "v8c", "v8d":
			return []string{"围", "进", "侧", "守", "退"}
		}
	}
	switch strings.TrimSuffix(v, "-reverse") {
	case "v7h":
		return []string{"围", "进", "侧", "守", "退"}
	case "v7a":
		return []string{"A", "B", "C", "D", "E"}
	case "v7n":
		return []string{"1", "2", "3", "4", "5"}
	case "v7e":
		return tags
	}
	return nil
}

type Scores struct {
	Token   string  `json:"token"`
	LogProb float64 `json:"logprob"`
}

func studyText(q Query, v string) (string, string) {
	if strings.HasPrefix(v, "v8") {
		return cardText(q, v)
	}
	codes := studyCodes(v)
	legend := []string{
		"围合。双方贴近、蓝队有多人时向四周展开，争取多人占圈。",
		"推进。相距很远时尽快接近，或趁明显领先扩大优势。",
		"侧移。两队中距相持又没有近处保护时，尝试另一个角度。",
		"固守。附近有可用保护且双方已能互动时保留减伤，特别是近期失分时。",
		"退开。贴近时若蓝方严重落后或连续大幅失分，先拉开距离。",
	}
	system := "蓝队参加五人占圈游戏。得分看双方剩余生命之差和占圈时间。请根据当前的距离、优劣、保护条件和最近变化，选出下一步最合适的一个动作代号。\n"
	for j := range codes {
		i := j
		if strings.HasSuffix(v, "-reverse") {
			i = len(codes) - 1 - j
		}
		system += "[" + codes[i] + "] " + legend[i] + "\n"
	}
	system += "保护耗尽时禁止固守。只输出方括号内的代号。"
	d, p := rounded(q.Range), rounded(q.Pad)
	gap := "中距"
	if d > 10 {
		gap = "很远，暂时无法互动"
	} else if d < 5 {
		gap = "贴近"
	}
	edge := "相持"
	if q.Blue*100 < q.Red*65 {
		edge = "蓝方严重落后"
	} else if q.Blue > q.Red+70 {
		edge = "蓝方明显领先"
	}
	pad := fmt.Sprintf("最近保护区在远处，距离%.1f", p)
	if p < 0 {
		pad = "保护耗尽，场内无可用保护区，禁止固守"
	} else if p < 3.6 {
		pad = fmt.Sprintf("附近保护可用，距离%.1f", p)
	}
	obs := fmt.Sprintf("蓝队%d人共%d生命，红队%d人共%d生命。局面%s。两队%s，间距%.1f。%s。", q.Allies, q.Blue, q.Rivals, q.Red, edge, gap, d, pad)
	if q.History {
		trend := "变化平缓"
		if q.Net <= -30 {
			trend = "蓝方大幅失分"
		} else if q.Net >= 30 {
			trend = "蓝方明显得分"
		}
		obs += fmt.Sprintf("最近至多两秒%s，蓝方生命优势变化%+d，间距缩短%+.1f。", trend, q.Net, rounded(q.Closing))
	}
	return system, obs
}

func studyBody(q Query, v string) []byte {
	system, user := studyText(q, v)
	b, _ := json.Marshal(map[string]any{"model": "lab-qwen", "temperature": 0, "seed": 17, "max_tokens": 8, "logprobs": true, "top_logprobs": 5,
		"messages":           []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": user}},
		"structured_outputs": map[string]any{"choice": studyCodes(v)}})
	return b
}
