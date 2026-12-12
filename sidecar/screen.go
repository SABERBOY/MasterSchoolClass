package main

import "fmt"

// All alternatives pass raw visible data to the local model. The labels below
// form a vocabulary. None is chosen by the bridge.
func screenText(q Query, variant string) (string, string) {
	q.Range, q.Pad, q.Closing = rounded(q.Range), rounded(q.Pad), rounded(q.Closing)
	en := fmt.Sprintf("Blue %d HP, %d units. Red %d HP, %d units. Gap %.1f. Closest working pad %.1f. %s", q.Blue, q.Allies, q.Red, q.Rivals, q.Range, q.Pad, classify(q))
	trend := ""
	if q.History {
		trend = fmt.Sprintf(" Recent trend: Blue's HP lead changed by %+d, gap shrank by %+.1f.", q.Net, q.Closing)
	}
	if variant == "v6c" {
		s := "你负责一个虚拟竞技游戏中的蓝队。目标是保住队伍的生命值，同时占据中心区域。根据最新局面从以下五个英文标签选一个作为下一步。Push 表示推进接近，适合双方尚远或蓝方明显占优。Surround 表示向四周展开，适合彼此很近且人数足够。Flank 表示转向侧方，适合势均力敌、中距离又缺少保护时。Retreat 表示远离对手，适合近距离严重劣势或正在快速失分。Hold 表示留在保护区，适合双方已经进入10格互动范围并且保护区就在3.5格内。没有保护区时不能固守。只回答一个英文标签。"
		pad := fmt.Sprintf("最近的有效保护区距蓝队 %.1f 格。", q.Pad)
		if q.Pad < 0 {
			pad = "全部保护区已耗尽（距离标记为 −1）。"
		}
		x := fmt.Sprintf("蓝方生命值 %d，%d 人。红方生命值 %d，%d 人。双方相距 %.1f 格。%s", q.Blue, q.Allies, q.Red, q.Rivals, q.Range, pad)
		if q.History {
			x += fmt.Sprintf(" 最近两秒的趋势 trend 是蓝方相对生命值变化 %+d，双方距离缩短 %+.1f 格。", q.Net, q.Closing)
		}
		return s, x
	}
	if variant == "v6d" {
		s := "Choose one immediate move in an arena video game for Blue. Return the exact move name. Read the final facts including any momentum. Strong losses in a very close contest or a severe HP deficit justify Retreat. When out of reach, or far ahead with momentum, choose Push. Protection is usable only if nearby. Consider Hold on a nearby live pad with rivals in reach. With distant or unavailable protection, prefer Surround in a very close cluster or Flank at medium range. Preserve HP and contest the center. A negative pad distance means none."
		return s, en + trend
	}
	s := "Pick a move for BLUE in a five-unit game. Win HP balance and control the center. Match the pattern of these examples, adapting to momentum. The optional trend is change in HP lead and decrease in separation.\nEVEN LONG FAR => Push\nBEHIND CLOSE NONE => Retreat\nEVEN MID NEAR => Hold\nEVEN MID FAR => Flank\nEVEN CLOSE FAR => Surround\nAHEAD MID NEAR => Push\nBEHIND CLOSE NEAR => Retreat\nEVEN MID NONE => Flank\nEVEN CLOSE NEAR plus GAINING => Surround\nEVEN CLOSE NEAR plus LOSING => Hold\nReturn the move name only."
	return s, card(q)
}
