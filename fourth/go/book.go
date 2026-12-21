package main

import(
    "fmt"
    "os"
    "encoding/json"
)

type memoryTable struct {
    State,Fusion head3
    Systems []string
    Rows map[string][]float64
}
var book memoryTable
var lookupChoice contextChoice

func readBook(config,index string) error {
    for name,dest:=range map[string]any{config:&lookupChoice,index:&book} {
        b,err:=os.ReadFile(name)
        if err!=nil{return err}
        if err=json.Unmarshal(b,dest);err!=nil{return err}
    }
    if lookupChoice.Choice!="Book" || lookupChoice.Backend!="local" ||
        (lookupChoice.Bonus!=0 && lookupChoice.Bonus!=0.02) ||
        len(book.State.Linear)!=66 || len(book.Fusion.Linear)!=231 ||
        len(book.Rows)!=14835 || len(book.Systems)!=5 {return fmt.Errorf("invalid B8 library")}
    for i,want:=range book.Systems{
        system,_:=probeText(Query{},"v9e",i)
        if system!=want{return fmt.Errorf("changed system text %d",i)}
    }
    for k,v:=range book.Rows{
        if k=="" || len(v)!=5{return fmt.Errorf("invalid B8 row")}
    }
    return nil
}

func withBook(q Query,r *Reply,c contextChoice) {
    o:=observe(q)
    kind:=class4(o)
    rule:=rule3(o)
    r.Source="Outside"
    r.Backend="local"
    r.Original=tags[rule]
    if c.Trigger=="" || kind==c.Trigger {
        _,obs:=probeText(q,"v9e",0)
        if values,hit:=book.Rows[obs];hit {
            r.Source="Stored"
            r.Ranks=book.Fusion.value(features3(o,values,"Fusion"))
        }else{
            r.Source="Unseen"
        }
    }
    if r.Source!="Stored"{r.Ranks=book.State.value(state3(o))}
    r.Ranks[rule]+=c.Bonus
    r.Tag=tags[pick3(r.Ranks)]
}
