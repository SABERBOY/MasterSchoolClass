package main

import (
    "context"
    "crypto/sha256"
    "encoding/binary"
    "encoding/json"
    "fmt"
    "math"
    "os"
)

type routeSet struct {
    State, Fusion, Lex, Placebo head3
}
type contextChoice struct {
    Choice string
    Trigger string
    Bonus float64
    Backend string
}
var scenario contextChoice
var regressors routeSet
var drawPool [][]float64

func readContext(arm, path, pool string) error {
    for name, dest := range map[string]any{arm: &scenario, path: &regressors} {
        b, e := os.ReadFile(name)
        if e != nil { return e }
        if e = json.Unmarshal(b, dest); e != nil { return e }
    }
    if scenario.Choice == "Placebo" {
        b,e := os.ReadFile(pool)
        if e!=nil { return e }
        if e=json.Unmarshal(b,&drawPool); e!=nil { return e }
        if len(drawPool)!=15418 { return fmt.Errorf("invalid empirical pool") }
    }
    if (scenario.Bonus!=0 && scenario.Bonus!=0.02) || len(regressors.State.Linear)!=66 ||
        len(regressors.Fusion.Linear)!=231 || len(regressors.Lex.Linear)!=231 || len(regressors.Placebo.Linear)!=231 {
        return fmt.Errorf("invalid B configuration")
    }
    return nil
}

func class4(o public) string {
    switch {
    case o[0]*100 < o[1]*65 || o[6]<=-30:return "Distress"
    case o[0]>o[1]+70:return "Lead"
    case o[4]>10:return "Approach"
    case o[5]>=0 && o[5]<3.6:return "Cover"
    case o[4]<5:return "Close"
    default:return "Mid"
    }
}

func substitute(o public) []float64 {
    var key [32]byte
    for i,v:= range o {
        binary.LittleEndian.PutUint32(key[4*i:], uint32(int32(math.RoundToEven(10*v))))
    }
    h:=sha256.Sum256(key[:])
    idx:=binary.BigEndian.Uint64(h[:8])%uint64(len(drawPool))
    return drawPool[idx]
}

func lex4(o public) []float64 {
    behind, near := 100*o[0]<65*o[1], o[4]<5
    flags:=[]bool{behind,o[0]>o[1]+70,near,o[4]>10,o[5]<0,o[5]>=0 && o[5]<3.6,
        o[6]<=-30,o[6]>=30,o[7]>0,behind && near}
    ans:=state3(o)
    for _,v:=range flags {
        if v { ans=append(ans,1.) } else { ans=append(ans,0.) }
    }
    return ans
}

func route4(o public, c contextChoice) string {
    if c.Trigger=="" {return c.Choice}
    if c.Trigger==class4(o){return "Fusion"}
    return "State"
}

func evaluate4(o public, score []float64, c contextChoice) []float64 {
    var r []float64
    switch route4(o,c) {
    case "State":r=regressors.State.value(state3(o))
    case "Fusion":r=regressors.Fusion.value(features3(o,score,"Fusion"))
    case "Placebo":r=regressors.Placebo.value(features3(o,substitute(o),"Fusion"))
    case "Lex":r=regressors.Lex.value(lex4(o))
    default:panic("invalid policy configuration")
    }
    r[rule3(o)]+=c.Bonus
    return r
}

func (s *bridge) contextHead(ctx context.Context, q Query,r *Reply) ([]byte,error) {
    o:=observe(q)
    r.Source=route4(o,scenario)
    r.Backend=scenario.Backend
    var wire []byte
    var scores []float64
    if r.Source=="Fusion" {
        var e error
        wire,e=s.probe(ctx,q,"v9e",r)
        if e!=nil{return wire,e}
        r.Original=r.Tag
        for _,p:=range r.Probes { scores=append(scores,p.Value) }
    }else{r.Original=tags[rule3(o)]}
    r.Ranks=evaluate4(o,scores,scenario)
    r.Tag=tags[pick3(r.Ranks)]
    return wire,nil
}
