package main

import (
	"testing"
	"time"
)

func TestPaidOpportunityOnly(t *testing.T) {
	d := delays{}
	before := *shortPause
	defer func() { *shortPause = before }()
	*shortPause = false
	d.expired("x")
	if d.skip("x", true) || patience() != 1400*time.Millisecond || len(d.left) != 0 {
		t.Fatal("unexpected suspension in long mode")
	}
	*shortPause = true
	if d.skip("x", true) || patience() != 350*time.Millisecond {
		t.Fatal("spurious delay before a timeout")
	}
	d.expired("x")
	if d.skip("y", true) || d.skip("x", false) || !d.skip("x", true) {
		t.Fatal("first eligible opportunity")
	}
	d.expired("z")
	if !d.skip("x", true) || d.skip("x", true) || d.skip("z", false) {
		t.Fatal("must retry after exactly two eligible requests")
	}
	if !d.skip("z", true) || !d.skip("z", true) || len(d.left) != 0 {
		t.Fatal("independent episode countdown")
	}
}
