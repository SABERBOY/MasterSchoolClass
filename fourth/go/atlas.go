package main

import (
    "context"
    "encoding/json"
    "fmt"
    "math"
    "os"
)

type atlasPublic [7]float64
type atlasArm struct {
    Kind, Guard, Backend string
    S0, Plus, Fusion, LocalMix, Multi, Resource, Spatial head3
}
var atlas atlasArm

func openAtlas(path string) error {
    content,err:=os.ReadFile(path)
    if err!=nil {return err}
    if err=json.Unmarshal(content,&atlas);err!=nil{return err}
    if len(atlas.S0.Linear)!=66 || len(atlas.Plus.Linear)!=66 || len(atlas.LocalMix.Linear)!=66 || len(atlas.Fusion.Linear)!=231 {
        return fmt.Errorf("invalid frozen models")
    }
    if atlas.Kind=="Spatial" || atlas.Kind=="Resource" || atlas.Kind=="Multi" || atlas.Guard=="Margin" || atlas.Guard=="Extend" || atlas.Guard=="Forecast" {
        if len(atlas.Spatial.Linear)!=171 || len(atlas.Resource.Linear)!=136 || len(atlas.Multi.Linear)!=66 {
            return fmt.Errorf("missing training coefficients")
        }
    }
    return nil
}

// Geometry fields are reported even when zero. The hardware primers predate the map extension.
func atlasInfo(q Query) (atlasPublic,error) {
    var z atlasPublic
    if q.Episode=="hardware" {return z,nil}
    for j,p:=range []*int{q.GuardPercent,q.NearestCharge,q.LiveCount,q.BlueShelter,q.RedShelter,q.Toward,q.Radial}{
        if p==nil{return z,fmt.Errorf("public field %d absent",j)}
        z[j]=float64(*p)
    }
    if (q.Pad<0)!=(z[1]==0) || (z[1]==0)!=(z[2]==0) || z[0]<0 || z[0]>100 ||
         z[3]>float64(q.Allies) || z[4]>float64(q.Rivals) {
        return z,fmt.Errorf("invalid public cover")
    }
    return z,nil
}

func atlasFeatures(o public,z atlasPublic,n int) []float64 {
    x:=state3(o)
    scales:=[]float64{50,16,6,5,5,100,100}
    for i:=0;i<n;i++{x=append(x,z[i]/scales[i])}
    return x
}

func guard4(kind string, rule int, d,p,guard,margin float64) bool {
    if p<0 || kind=="" {return false}
    h:=rule==3
    strong:=h && guard>=20
    margin=math.RoundToEven(margin*1e10)/1e10
    switch kind {
    case "Hard":return h
    case "Strong":return strong
    case "Margin":return h && margin>=-0.02
    case "Extend":return strong || (d<=10 && p<3.6 && margin>=0.02)
    case "Forecast":return (h && margin>=-0.02) || (d<=10 && p<5 && margin>=0.02)
    default:panic("unknown retention rule")
    }
}

func (m *atlasArm) source(o public,z atlasPublic) string {
    margin:=0.
    if m.Guard!="" && m.Guard!="Hard" && m.Guard!="Strong" {
        a:=m.Spatial.value(atlasFeatures(o,z,7))
        margin=a[3]-math.Max(math.Max(a[0],a[1]),math.Max(a[2],a[4]))
    }
    if guard4(m.Guard,rule3(o),o[4],o[5],z[0],margin){return "Protect"}
    if o[5]<0 && (m.Kind=="Multi" || m.Kind=="Resource" || m.Kind=="Spatial"){return "Base"}
    return m.Kind
}

func (m *atlasArm) ranked(o public,z atlasPublic,label string,scores []float64) []float64 {
    a:=make([]float64,5)
    switch label {
    case "Protect":a[3]=1
    case "SnapRule":a[rule3(o)]=1
    case "OnlyPush":a[1]=1
    case "Base":return m.S0.predict(o,nil)
    case "Plus":return m.Plus.predict(o,nil)
    case "LocalMix":return m.LocalMix.predict(o,nil)
    case "Multi":return m.Multi.value(atlasFeatures(o,z,0))
    case "Resource":return m.Resource.value(atlasFeatures(o,z,5))
    case "Spatial":return m.Spatial.value(atlasFeatures(o,z,7))
    case "Fusion":return m.Fusion.predict(o,scores)
    default:panic("unregistered map policy")
    }
    return a
}

func (s *bridge) atlasSelect(ctx context.Context,q Query,r *Reply)([]byte,error){
    o:=observe(q)
    z,err:=atlasInfo(q)
    if err!=nil{return nil,err}
    r.Source=atlas.source(o,z)
    r.Backend=atlas.Backend
    var wire []byte
    var scores []float64
    if r.Source=="Fusion" {
        wire,err=s.probe(ctx,q,"v9e",r)
        if err!=nil{return wire,err}
        r.Original=r.Tag
        for _,p:=range r.Probes {scores=append(scores,p.Value)}
    } else { r.Original=tags[rule3(o)] }
    r.Ranks=atlas.ranked(o,z,r.Source,scores)
    r.Tag=tags[pick3(r.Ranks)]
    return wire,nil
}
