package main

import (
	"encoding/json"
	"math"
	"os"
	"testing"
)

func TestRouter(t *testing.T) {
	raw, err := os.ReadFile(os.Getenv("BUDGET_CASES"))
	if err != nil {
		t.Fatal(err)
	}
	var cases []struct {
		Obs    public
		Margin float64
		Mode   string
		Source string
	}
	if err = json.Unmarshal(raw, &cases); err != nil {
		t.Fatal(err)
	}
	for _, x := range cases {
		if route != x.Mode {
			if err := loadPlan(os.Getenv("BUDGET_PLAN"), x.Mode); err != nil {
				t.Fatal(err)
			}
		}
		source, _ := expense.source(x.Obs, route)
		if source != x.Source || math.Abs(margin3(expense.Student.predict(x.Obs, nil))-x.Margin) > 1e-11 {
			t.Fatalf("route mismatch: %v", x)
		}
	}
	if len(cases) < 1000 || margin3([]float64{-1, -1, -2, -3, -4}) != 0 {
		t.Fatal("insufficient tests")
	}
	if loadPlan(os.Getenv("BUDGET_PLAN"), "bad") == nil {
		t.Fatal("unexpected mode accepted")
	}
	t.Log("verified routing", len(cases))
}
