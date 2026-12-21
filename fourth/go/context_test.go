package main

import (
    "encoding/json"
    "os"
    "math"
    "testing"
)

func TestVisibleConditions(t *testing.T) {
    var v struct {
        Config string
        Regressors string
        Pool string
        Arms []contextChoice
        Cases []struct {
            Obs public
            Probes []float64
            Class string
            Source []string
            Values [][]float64
            Picks []int
        }
    }
    b,e:=os.ReadFile(os.Getenv("FOURTH_FIXTURE"))
    if e!=nil {t.Fatal(e)}
    if e=json.Unmarshal(b,&v);e!=nil {t.Fatal(e)}
    if len(v.Arms)!=20 || len(v.Cases)<500 {t.Fatal("fixture size")}
    if e=readContext(v.Config,v.Regressors,v.Pool);e!=nil {t.Fatal(e)}
    if scenario.Choice!="Placebo" || len(drawPool)==0 {t.Fatal("control")}
    count:=0
    labels:=map[string]bool{}
    for _,r:=range v.Cases {
        labels[r.Class]=true
        if class4(r.Obs)!=r.Class {t.Fatalf("wrong class %s",r.Class)}
        for i,a:=range v.Arms {
            if route4(r.Obs,a)!=r.Source[i]{t.Fatal("wrong payment trigger")}
            z:=evaluate4(r.Obs,r.Probes,a)
            if pick3(z)!=r.Picks[i]{t.Fatalf("wrong action %v",a)}
            for j,v:=range z {
                if math.Abs(v-r.Values[i][j])>1e-9 {t.Fatalf("wrong rank %v",a)}
            }
            if r.Source[i]!="Fusion" {
                other:=evaluate4(r.Obs,nil,a)
                for j,v:=range z {
                    if v!=other[j]{t.Fatal("a local route depends on model response")}
                }
            }
            count++
        }
    }
    if len(labels)!=6 {t.Fatal("support")}
    t.Log("validated 6 classes",count,"decisions")
}
