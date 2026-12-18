package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"net/http"
	"strings"
	"time"
)

type Probe struct {
	Tag    string   `json:"tag"`
	Raw    string   `json:"raw"`
	Scores []Scores `json:"scores"`
	Value  float64  `json:"value"`
	Input  int      `json:"prompt_tokens"`
	Output int      `json:"completion_tokens"`
	MS     float64  `json:"ms"`
}

func probeVariant(v string) bool {
	k, order, _ := strings.Cut(v, "-")
	return (k == "v9c" || k == "v9e") && (order == "" || order == "reverse" || order == "wording")
}

// Independent hypotheses. Each evaluation sees one proposal, never another answer.
func probeText(q Query, v string, i int) (string, string) {
	d, p := rounded(q.Range), rounded(q.Pad)
	lex := 0
	if d < 5 {
		lex = 1
	} else if d > 10 {
		lex = 2
	}
	balance := 0
	if q.Blue*100 < q.Red*65 {
		balance = 1
	} else if q.Blue > q.Red+70 {
		balance = 2
	}
	zone := 0
	if p < 0 {
		zone = 1
	} else if p < 3.6 {
		zone = 2
	}
	speed := 0
	if q.Net <= -30 {
		speed = 1
	} else if q.Net >= 30 {
		speed = 2
	}
	if studyVersion(v) == "v9e" {
		items := []string{
			"Surround: spread out to occupy the circle when the two teams are VERY CLOSE and Blue has several players. Ideal in an even contest away from protection. Avoid if severely behind.",
			"Push: move forward when teams are FAR APART or Blue has a BIG LEAD. Less useful in an even close contest or if Blue is rapidly losing ground.",
			"Flank: change angle when teams are at MEDIUM distance with NO NEARBY protection and neither side dominates. Avoid in a very close cluster.",
			"Hold: stay on a NEARBY LIVE pad when the other side is within reach, especially if Blue is losing points. Requires nearby protection. Impossible with no pads.",
			"Retreat: create space when Blue is SEVERELY BEHIND or rapidly losing points in a VERY CLOSE contest. Avoid spending ground when ahead.",
		}
		system := "In a five-player arena game Blue wants to preserve HP and control the center. Judge how well the following one action fits the observed position. " + items[i] + "\n"
		if strings.HasSuffix(v, "-wording") {
			system += "N means a poor match. Y means a good match."
		} else {
			system += "Y means a good match. N means a poor match."
		}
		gap := []string{"medium, in reach", "very close, in reach", "far apart, out of reach"}[lex]
		edge := []string{"even contest", "Blue severely behind", "Blue has a big lead"}[balance]
		cov := []string{"no nearby protection, distant pad", "no nearby protection, no pads", "nearby live pad"}[zone]
		obs := fmt.Sprintf("Blue %d players with %d HP. Red %d with %d HP. Balance: %s. Separation %.1f: %s. Pad %.1f: %s.", q.Allies, q.Blue, q.Rivals, q.Red, edge, d, gap, p, cov)
		if q.History {
			trend := []string{"steady", "Blue rapidly losing points", "Blue gaining points"}[speed]
			obs += fmt.Sprintf(" Last up to 2 s: %s, change in Blue HP lead %+d, gap shrank by %+.1f.", trend, q.Net, rounded(q.Closing))
		}
		return system, obs
	}
	items := []string{
		"围合占圈。双方距离贴近、蓝方还有多人且实力相当时很合适。没有近处保护时更值得展开。若蓝方严重落后则不宜。",
		"向前推进。适合双方相距很远需要接近中心，或蓝方明显领先时扩大优势。双方已经接近又没有明显优势时不宜。",
		"向侧面移动。适合中距离、实力相当且缺少近处保护时变换角度。贴近时或者已有近处保护时不优先。",
		"留在保护区。必须有近处有效保护区且双方已在互动范围内，蓝方近期失分时更合适。没有有效保护区或离保护区很远时不能用。",
		"后撤拉开距离。适合已经贴近、蓝方严重落后或快速失分时。领先或者双方相距很远时不宜。",
	}
	system := "在五人占圈游戏中，蓝队要保住生命并占圈。请独立评价这一动作与当前局面的匹配程度。候选动作是" + items[i] + "\n"
	if strings.HasSuffix(v, "-wording") {
		system += "N 表示不合适。Y 表示合适。"
	} else {
		system += "Y 表示合适。N 表示不合适。"
	}
	gap := []string{"中距离，已在互动范围", "贴近，已在互动范围", "相距很远，尚未进入互动范围"}[lex]
	edge := []string{"实力相当", "蓝方严重落后", "蓝方明显领先"}[balance]
	cov := []string{"缺少近处保护，保护区很远", "没有有效保护区，缺少近处保护", "有近处有效保护区"}[zone]
	obs := fmt.Sprintf("蓝方%d人共%d生命，红方%d人共%d生命。%s。双方间距%.1f，%s。保护区距离%.1f，%s。", q.Allies, q.Blue, q.Rivals, q.Red, edge, d, gap, p, cov)
	if q.History {
		trend := []string{"局势平稳", "蓝方快速失分", "蓝方得分"}[speed]
		obs += fmt.Sprintf("近两秒%s，蓝队生命优势变化%+d，间距缩短%+.1f。", trend, q.Net, rounded(q.Closing))
	}
	return system, obs
}

func probeWire(q Query, v string, i int) json.RawMessage {
	system, user := probeText(q, v, i)
	b, _ := json.Marshal(map[string]any{"model": "lab-qwen", "temperature": 0, "seed": 17, "max_tokens": 8, "logprobs": true, "top_logprobs": 2,
		"messages":           []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": user}},
		"structured_outputs": map[string]any{"choice": []string{"Y", "N"}}})
	return b
}

func (s *bridge) evaluateProbe(ctx context.Context, b []byte, p *Probe) error {
	started := time.Now()
	req, err := http.NewRequestWithContext(ctx, "POST", s.url, bytes.NewReader(b))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := s.client.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(res.Body, 1<<20))
	if err != nil {
		return err
	}
	if res.StatusCode != 200 {
		return fmt.Errorf("status %d: %.300s", res.StatusCode, raw)
	}
	var x struct {
		Choices []struct {
			Message struct{ Content string }
			Finish  string `json:"finish_reason"`
			Probs   struct {
				Content []struct {
					Top []Scores `json:"top_logprobs"`
				} `json:"content"`
			} `json:"logprobs"`
		}
		Usage struct {
			Input  int `json:"prompt_tokens"`
			Output int `json:"completion_tokens"`
		}
	}
	if err = json.Unmarshal(raw, &x); err != nil {
		return err
	}
	if len(x.Choices) != 1 || x.Choices[0].Finish != "stop" || len(x.Choices[0].Probs.Content) < 1 || x.Usage.Input == 0 || x.Usage.Output == 0 {
		return errors.New("incomplete evaluation")
	}
	p.Raw = x.Choices[0].Message.Content
	p.Scores = x.Choices[0].Probs.Content[0].Top
	p.Input = x.Usage.Input
	p.Output = x.Usage.Output
	p.MS = float64(time.Since(started).Microseconds()) / 1000
	seen := map[string]float64{}
	for _, item := range p.Scores {
		seen[item.Token] = item.LogProb
	}
	y, ok1 := seen["Y"]
	n, ok2 := seen["N"]
	if !ok1 || !ok2 || (p.Raw != "Y" && p.Raw != "N") {
		return fmt.Errorf("incomplete Y/N: %.280s", raw)
	}
	p.Value = y - n
	return nil
}

func (s *bridge) probe(ctx context.Context, q Query, v string, r *Reply) ([]byte, error) {
	wire := []json.RawMessage{}
	best := math.Inf(-1)
	top := len(tags)
	for j := range tags {
		i := j
		if strings.HasSuffix(v, "-reverse") {
			i = len(tags) - 1 - j
		}
		body := probeWire(q, v, i)
		wire = append(wire, body)
		p := Probe{Tag: tags[i]}
		err := s.evaluateProbe(ctx, body, &p)
		r.Probes = append(r.Probes, p)
		if err != nil {
			b, _ := json.Marshal(wire)
			return b, err
		}
		r.Input += p.Input
		r.Output += p.Output
		if p.Value > best || p.Value == best && i < top {
			best = p.Value
			top = i
		}
	}
	r.Tag = tags[top]
	b, _ := json.Marshal(wire)
	return b, nil
}
