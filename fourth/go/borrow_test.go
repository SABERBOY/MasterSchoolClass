package main

import "testing"

func TestBorrow(t *testing.T) {
    d:=map[string][]int{"e":{0,2,4,3},"b":{5},"c":{-1},"empty":{}}
    for i,want:=range []int{0,2,4,3,3,3} {
        v,e:=borrow(d,"e",i+1)
        if e!=nil || pick3(v)!=want {t.Fatal(v,e)}
    }
    for _,ep:=range []string{"b","c","a","empty"} {
        if _,e:=borrow(d,ep,1);e==nil {t.Fatal(ep)}
    }
    if _,e:=borrow(d,"e",0);e==nil {t.Fatal("zero id")}
    if _,e:=borrow(d,"hardware",1);e!=nil {t.Fatal(e)}
}
