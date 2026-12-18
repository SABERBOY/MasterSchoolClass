package main

import (
	"fmt"
	"strings"
)

func studyVersion(v string) string {
	k, _, _ := strings.Cut(v, "-")
	return k
}

func presentation(v string) []int {
	_, suffix, _ := strings.Cut(v, "-")
	switch suffix {
	case "reverse":
		return []int{4, 3, 2, 1, 0}
	case "shift":
		return []int{2, 3, 4, 0, 1}
	case "braid":
		return []int{1, 3, 0, 4, 2}
	case "extra":
		return []int{3, 1, 4, 2, 0}
	}
	return []int{0, 1, 2, 3, 4}
}

func cardText(q Query, v string) (string, string) {
	codes := studyCodes(v)
	// All terms below describe observations; the returned code belongs to the model.
	d, p := rounded(q.Range), rounded(q.Pad)
	gap := "中程"
	if d > 10 {
		gap = "远距"
	} else if d < 5 {
		gap = "近身"
	}
	edge := "均势"
	if q.Blue*100 < q.Red*65 {
		edge = "大劣"
	} else if q.Blue > q.Red+70 {
		edge = "大优"
	}
	pad := "远盾"
	if p < 0 {
		pad = "无盾"
	} else if p < 3.6 {
		pad = "近盾"
	}
	size := "多人"
	if q.Allies < 3 {
		size = "少人"
	}
	rows := []string{
		"包围｜近身、均势、多人，尤其远盾或无盾时，展开队形占圈。",
		"推进｜远距赶往中心，或者大优时继续接近，扩大领先。",
		"侧移｜中程，远盾或无盾，双方均势时改变角度。",
		"守点｜必须是近盾。适合均势中程，或近身且正在失分，利用护盾减伤。",
		"后退｜近身遇到大劣或快速失分，拉开距离保存生命。",
	}
	head := "为蓝队的占圈游戏选一张动作卡。比较每张卡与本局的匹配程度，兼顾生命与占圈。每张卡同等重要，代号固定。只答一个代号。\n"
	if studyVersion(v) == "v8d" {
		head = "蓝队在占圈游戏中靠剩余生命和占圈得分。请仿照已知局面的做法，为新局面选择动作。每行列出同一动作的不同示例。只答一个代号。\n"
		rows = []string{
			"包围｜近身 均势 远盾 多人 / 近身 均势 无盾 多人 / 近身 均势 近盾 多人 得分",
			"推进｜远距 均势 远盾 多人 / 中程 大优 远盾 多人 / 近身 大优 近盾 多人 得分",
			"侧移｜中程 均势 远盾 多人 / 中程 均势 无盾 多人 / 中程 均势 远盾 少人",
			"守点｜中程 均势 近盾 多人 / 近身 均势 近盾 多人 失分 / 中程 大劣 近盾 少人",
			"后退｜近身 大劣 远盾 少人 / 近身 大劣 无盾 少人 / 近身 均势 远盾 少人 失分",
		}
	}
	for _, j := range presentation(v) {
		head += "[" + codes[j] + "] " + rows[j] + "\n"
	}
	head += "近盾代表可就近获得保护。无盾时禁止守点。大优和大劣都是从蓝队角度描述。"
	obs := fmt.Sprintf("蓝%d人%d生命，红%d人%d生命，队距%.1f，护盾距离%.1f。局面｜%s %s %s %s", q.Allies, q.Blue, q.Rivals, q.Red, d, p, gap, edge, pad, size)
	if p < 0 {
		obs += "（保护耗尽，禁止守点）"
	}
	if q.History {
		trend := "平稳"
		if q.Net >= 30 {
			trend = "得分"
		} else if q.Net <= -30 {
			trend = "失分"
		}
		obs += fmt.Sprintf(" %s（近两秒蓝队生命优势变化%+d，间距缩短%+.1f）", trend, q.Net, rounded(q.Closing))
	}
	return head, obs
}
