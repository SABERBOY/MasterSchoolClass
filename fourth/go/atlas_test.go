package main

import (
    "encoding/json"
    "os"
    "math"
    "testing"
)

func TestAtlasBoundary(t *testing.T) {
    if guard4("Strong",3,9,0,19,.01) || !guard4("Strong",3,9,0,20,.01) {t.Fatal("mitigation")}
    if !guard4("Margin",3,9,1,10,-.02) || guard4("Margin",3,9,1,10,-.02000002) {t.Fatal("margin")}
    if !guard4("Extend",2,10,3.5,10,.02) || guard4("Extend",2,10,3.6,10,.02) {t.Fatal("distance")}
    if guard4("Forecast",2,10,5,10,.02) || !guard4("Forecast",2,10,4.9,10,.02) {t.Fatal("reach")}
    if guard4("Hard",3,9,-1,30,.1) || guard4("Forecast",2,9,-1,30,.1) {t.Fatal("exhausted")}
    if _,err:=atlasInfo(Query{Episode:"a"});err==nil {t.Fatal("absent fields")}
}

func TestAtlasParity(t *testing.T) {
    var s struct {
        Programs []string
        Cases []struct {
            Obs public
            Cover atlasPublic
            Scores []float64
            Path []string
            Values [][]float64
            Picks []int
        }
    }
    b,e:=os.ReadFile(os.Getenv("ATLAS_TESTS"));if e!=nil{t.Fatal(e)}
    if e=json.Unmarshal(b,&s);e!=nil{t.Fatal(e)}
    if len(s.Cases)<500 || len(s.Programs)<2 {t.Fatal("claims")}
    for j,file:=range s.Programs {
        if e=openAtlas(file);e!=nil{t.Fatal(e)}
        for _,r:=range s.Cases {
            src:=atlas.source(r.Obs,r.Cover)
            if src!=r.Path[j] {t.Fatal("selection",src,r.Path[j])}
            v:=atlas.ranked(r.Obs,r.Cover,src,r.Scores)
            if pick3(v)!=r.Picks[j] {t.Fatal("tag",src)}
            for i,n:=range v { if math.Abs(r.Values[j][i]-n)>1e-9{t.Fatal("ranking",n,r.Values[j][i])} }
        }
    }
    t.Log("verified",len(s.Programs)*len(s.Cases),"map decisions")
}
