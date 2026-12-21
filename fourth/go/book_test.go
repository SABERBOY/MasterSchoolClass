package main

import("os";"encoding/json";"math";"testing";"context";"bytes")

func TestBook(t *testing.T) {
    before:=lookupChoice
    defer func(){lookupChoice=before}()
    var v struct {
        Config,Index string
        Arms []contextChoice
        Cases []struct{
           Input Query
           Text string
           Picks []int
           Source []string
           Values [][]float64
        }
    }
    b,e:=os.ReadFile(os.Getenv("BOOK_FIXTURE"))
    if e!=nil{t.Fatal(e)}
    if e=json.Unmarshal(b,&v);e!=nil{t.Fatal(e)}
    if e=readBook(v.Config,v.Index);e!=nil{t.Fatal(e)}
    if len(v.Arms)!=14 || len(v.Cases)<240 {t.Fatal("fixture sizes")}
    count:=map[string]int{}
    for _,x:=range v.Cases{
        for i,want:=range book.Systems {
            sys,text:=probeText(x.Input,"v9e",i)
            if sys!=want || text!=x.Text{t.Fatal("exact questions")}
        }
        for i,c:=range v.Arms{
            r:=Reply{}
            withBook(x.Input,&r,c)
            count[r.Source]++
            if r.Backend!="local" || r.Tag!=tags[x.Picks[i]] || r.Source!=x.Source[i] || len(r.Probes)!=0 || len(r.Ranks)!=5 {t.Fatalf("%s %+v",x.Text,r)}
            if count[r.Source]==1 {
                lookupChoice=c
                var buf bytes.Buffer
                handler:=bridge{busy:map[string]bool{},log:json.NewEncoder(&buf)}
                got,err:=handler.Select(context.Background(),&x.Input)
                if err!=nil || got.Tag!=r.Tag || got.Source!=r.Source || got.Backend!="local" || got.Input!=0 || got.Output!=0 {t.Fatalf("local select %v %v",got,err)}
                var event map[string]json.RawMessage
                if err=json.Unmarshal(buf.Bytes(),&event);err!=nil || string(event["wire"])!="null" {t.Fatalf("local request recorded for %s",r.Source)}
            }
            for j,z:=range r.Ranks{if math.Abs(z-x.Values[i][j])>1e-9{t.Fatal("ranks")}}
        }
    }
    if len(count)!=3 || count["Stored"]<100 || count["Unseen"]<100 || count["Outside"]<100 {t.Fatal(count)}
    t.Log("questions",len(v.Cases)*5,"situations",count)
}
