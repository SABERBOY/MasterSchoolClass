package main

import (
    "encoding/json"
    "os"
    "testing"
)

func TestSpatialAddition(t *testing.T){
    var cases []struct{Q Query; Add string}
    b,e:=os.ReadFile(os.Getenv("WORD_TESTS"))
    if e!=nil{t.Fatal(e)}
    if e=json.Unmarshal(b,&cases);e!=nil{t.Fatal(e)}
    if len(cases)<512{t.Fatal("missing parity records")}
    saved:=atlas
    defer func(){atlas=saved}()
    for _,row:=range cases{
        q:=row.Q
        atlas.Kind="Fusion"
        if _,err:=atlasInfo(q);err!=nil {t.Fatal(err)}
        if spatialText(q,"v9e")!=row.Add || spatialText(q,"v9")!="" {t.Fatal("suffix")}
        for j:=0;j<5;j++{
            var v struct{Messages []struct{Role,Content string}}
            if err:=json.Unmarshal(probeWire(q,"v9e",j),&v);err!=nil{t.Fatal(err)}
            sys,obs:=probeText(q,"v9e",j)
            if len(v.Messages)!=2 || v.Messages[0].Role!="system" || v.Messages[1].Role!="user" ||
                v.Messages[0].Content!=sys || v.Messages[1].Content!=obs+row.Add{t.Fatal("wire",q)}
        }
        atlas.Kind=""
        if spatialText(q,"v9e")!="" {t.Fatal("base sidecar")}
    }
    t.Log("verified",len(cases)*5,"question payloads")
}
