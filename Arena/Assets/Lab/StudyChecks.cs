using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using V=UnityEngine.Vector2;
using static Lab.LabEntry;

namespace Lab
{
    internal sealed partial class Study
    {
        // Discontinuous fixtures use real arbitration. Their frequencies are not match estimates.
        static void Cases(string dir,Actor actor)
        {
            using var file=File.CreateText(Path.Combine(dir,"cases.csv"));
            file.WriteLine("case_id,arm,tag,initial,arrival,first_micro,admission,resolution,activated,withdrawn,snapshot_check,final_check,micro1,micro2,source,active,owner,actions");
            foreach(string scenario in new[]{"last_pad","other_pad","dead_focus","drift","late","timeout_edge","timeout_before",
                "no_cover","retreat","bad_order","cooldown","cooldown_edge","flank_y","flank_x","replace","end","continue","ttl_edge","ttl_after"})
            foreach(string arm in new[]{"Legacy","Bound","Receipt","Full","Watch","A1","A3"})
            {
                var w=new World(1004000,Style.Aggressive);
                w.tick=120;
                for(int i=0;i<10;i++)
                {
                    w.a[i].pos=new V(i<5?-2.5f:2.5f,(i%5-2)*.3f);
                    if(i<5)w.a[i].hp=10;
                }
                w.blue=50;
                Array.Clear(w.charge,0,6);
                if(scenario!="no_cover")w.charge[1]=1;
                if(scenario=="other_pad")w.charge[4]=1;
                if(scenario=="continue"){w.a[0].hp=60;w.blue+=50;}
                if(scenario=="flank_x" || scenario=="flank_y")
                    for(int i=5;i<10;i++)w.a[i].pos=scenario=="flank_x"?new V(-14.8f,0):new V(2.5f,5);
                var z=scenario=="retreat"?Z.Retreat:scenario=="dead_focus"?Z.Push:
                    scenario.StartsWith("flank")?Z.Flank:Z.Hold;
                var orig=new View(w);
                var gate=new StudyGate(arm);
                var c=new Ticket(1,orig,z);
                if(scenario=="cooldown")gate.lastChange=115;
                if(scenario=="cooldown_edge")gate.lastChange=110;
                w.tick+=scenario=="timeout_before"?40:scenario=="late"?35:scenario=="timeout_edge"?30:
                    scenario=="ttl_edge"?15:scenario=="ttl_after"?20:5;
                var received=new View(w);
                gate.StartDecision(w,received,c,scenario=="bad_order"?2:1);
                int m1=gate.Step(w,received,actor);
                w.tick+=5;
                if(scenario=="dead_focus")
                {
                    w.a[orig.focus].hp=0;w.red-=100;w.redLive--;
                }
                if(scenario=="last_pad" || scenario=="other_pad" || scenario=="continue" || scenario=="retreat")w.charge[1]=0;
                if(scenario=="drift")for(int i=5;i<10;i++)w.a[i].pos=new V(15,8);
                if(scenario!="end" && scenario!="continue")w.a[0].pos=new V(-7.5f,0);
                var last=new View(w);
                Ticket next=scenario=="replace"?new Ticket(2,received,Z.Hold):null;
                gate.StartDecision(w,last,next,2);
                int m2=gate.Step(w,last,actor);
                gate.Finish(w.tick+5);
                file.WriteLine($"{scenario},{arm},{z},{orig.tick},{c.received},{c.opportunity},{c.admission},{c.resolution},{c.activated},{c.withdrawn},{orig.Invalid(last,z)},{StudyGate.Current(last,z)},{m1},{m2},{gate.source},{gate.current},{gate.OwnerId},{string.Join("",w.picked)}");
            }
        }

        static void Forks(string dir,Actor actor,int start,int n)
        {
            using var file=File.CreateText(Path.Combine(dir,"branches.csv"));
            file.WriteLine("case_id,kind,scene,opponent,profile,tick,hash,tag,first,actions,micro,baseline,score,elapsed,digest");
            foreach(var line in File.ReadLines(Arg("branches")).Skip(1))
            {
                var x=line.Split(',');
                int scene=int.Parse(x[2]);
                if(scene<start || scene>=start+n || int.Parse(x[9])!=actor.seed)throw new InvalidDataException("branch range");
                var style=(Style)Enum.Parse(typeof(Style),x[3]);
                foreach(var label in x[7].Split('|'))
                {
                    var w=Create(scene,style,x[4]);
                    foreach(char code in x[8])
                    {
                        if(code=='b')w.BlueStep(null);
                        else w.BlueStep(i=>actor.Pick(w,i,(Z)(code-'0')));
                        w.Advance(true);
                    }
                    if(w.tick!=int.Parse(x[5]) || w.hash.ToString("x16")!=x[6] || w.Done)throw new InvalidDataException("bad branch prefix");
                    string first="",moves="";
                    int t=w.tick,micro=0;
                    float baseline=w.Advantage;
                    while(!w.Done && w.tick<t+25)
                    {
                        var v=new View(w);
                        Z z=label!="Rule"?(Z)Enum.Parse(typeof(Z),label):Arg("wire")=="shared"?
                            View.Rule(View.CommonPrecision(v.ToQuery("rule",1,Z.Push,v,false))):Experiment.Rule(w);
                        w.BlueStep(i=>{if(w.tick==t)micro++;return actor.Pick(w,i,z);});
                        if(w.tick==t){first=z.ToString();moves=string.Join("",w.picked);}
                        w.Advance(true);
                    }
                    file.WriteLine($"{x[0]},{x[1]},{scene},{style},{x[4]},{t},{x[6]},{label},{first},{moves},{micro},{baseline:R},{w.Advantage:R},{w.tick-t},{w.hash:x16}");
                }
            }
        }
    }
}
