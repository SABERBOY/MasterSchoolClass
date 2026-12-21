package main

import "fmt"

// A5 control only. No combat variables are read from the recipient episode.
// One donated sequence is consumed in submission order, repeating the last
// proposal on overrun. Only synthetic warm-ups have the key "hardware".
func borrow(book map[string][]int, episode string, id int) ([]float64, error) {
    if episode == "hardware" { return []float64{0,1,0,0,0},nil }
    sequence,ok := book[episode]
    if !ok || len(sequence)==0 || id<1 { return nil,fmt.Errorf("missing script or invalid id") }
    if id>len(sequence) { id=len(sequence) }
    tag:=sequence[id-1]
    if tag<0 || tag>=5 { return nil,fmt.Errorf("invalid donor") }
    rank:=make([]float64,5)
    rank[tag]=1
    return rank,nil
}
