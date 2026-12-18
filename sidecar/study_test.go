package main

import (
	"encoding/json"
	"reflect"
	"strings"
	"testing"
)

func TestStudyEncoding(t *testing.T) {
	for _, v := range []string{"v7h", "v7a", "v7n", "v7e"} {
		q := Query{Episode: "unused", Request: 12, Tick: 15, Blue: 200, Red: 199, Allies: 4, Rivals: 3, Active: "Hold", Range: 7.23, Pad: -1, History: false, Net: 45, Closing: 1.5}
		b := studyBody(q, v)
		q.Episode = "anything"
		q.Request = 1
		q.Tick = 260
		q.Active = "Push"
		q.Net = -20
		q.Closing = -200
		if string(b) != string(studyBody(q, v)) {
			t.Fatal("hidden feature")
		}
		var x struct{ Messages []map[string]string }
		if json.Unmarshal(b, &x) != nil || len(x.Messages) != 2 {
			t.Fatal("wire format")
		}
		s, u := studyText(q, v)
		q.History = true
		sh, uh := studyText(q, v)
		if sh != s || !strings.HasPrefix(uh, u) || uh == u || !strings.Contains(u, "耗尽") {
			t.Fatal("paired observation")
		}
		rev, ur := studyText(q, v+"-reverse")
		if rev == s || ur != uh || !reflect.DeepEqual(studyCodes(v), studyCodes(v+"-reverse")) {
			t.Fatal("reversal")
		}
		for _, c := range studyCodes(v) {
			if strings.Count(s, "["+c+"]") != 1 {
				t.Fatal("code map")
			}
		}
	}
}
