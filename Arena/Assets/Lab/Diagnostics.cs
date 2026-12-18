using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using UnityEngine;
using V=UnityEngine.Vector2;

namespace Lab
{
    public static class Diagnostics
    {
        public static void Capacity(string dir, int start,int n, Actor actor)
        {
            using var f=File.CreateText(Path.Combine(dir,"capacity.csv"));
            f.WriteLine("capacity,group,train_seed,scenario,opponent,result,blue_hp,red_hp,blue_live,red_live,control,ticks,protected_fraction,first_switch,changes,digest");
            foreach(int cap in new[]{0,4,16,32})
            foreach(string g in actor==null?new[]{"B1"}:new[]{"B2","B3"})
            foreach(Style o in Enum.GetValues(typeof(Style)))
            for(int s=start;s<start+n;s++)
            {
                var w=new World(s,o);
                for(int k=0;k<6;k++) w.charge[k]=cap;
                int sheltered=0,live=0;
                Z z=Z.Push;
                Func<int,int> policy=actor==null?null:i=>actor.Pick(w,i,z);
                while(!w.Done)
                {
                    if(g=="B3")z=Experiment.Rule(w);
                    w.BlueStep(policy);w.Advance(true);
                    for(int i=0;i<5;i++)if(w.a[i].Alive)
                    {
                        live++;
                        if(w.Sheltered(w.a[i].pos,w.Pad(w.a[i].pos)))sheltered++;
                    }
                }
                f.WriteLine($"{cap},{g},{actor?.seed??0},{s},{o},{w.Outcome},{w.blue:R},{w.red:R},{w.blueLive},{w.redLive},{w.control:R},{w.tick},{(float)sheltered/live:R},{w.firstSwitch},{w.switches},{w.hash:x16}");
            }
        }

        public static void Middle(string dir,int start,int n,Actor policy,string filename="middle.csv",Func<int,Style,World> factory=null)
        {
            using var csv=File.CreateText(Path.Combine(dir,filename));
            csv.WriteLine("train_seed,scenario,opponent,origin,z,prefix,eligible,ended,spread,progress,lateral,cover,disengage,active_n,non_preempted,trace");
            foreach(Style o in Enum.GetValues(typeof(Style)))
            for(int s=start;s<start+n;s++)
            foreach(int origin in new[]{40,80})
            foreach(Z z in Enum.GetValues(typeof(Z)))
            {
                var w=factory==null?new World(s,o):factory(s,o);
                while(w.tick<origin && !w.Done){w.BlueStep(null);w.Advance(true);}
                string key=$"{policy.seed},{s},{o},{origin},{z},{w.hash:x16}";
                if(w.Done || w.blueLive<2 || w.redLive<2)
                {
                    csv.WriteLine(key+",0,,,,,,,,,");continue;
                }
                int[] group=Enumerable.Range(0,5).Where(i=>w.a[i].Alive).ToArray();
                V focus=w.Center(5),blue=w.Center(0),red=focus;
                V axis=(focus-blue).normalized;
                float startGap=group.Average(i=>V.Distance(w.a[i].pos,focus));
                float cover=0;int calls=0;
                for(int turn=0;turn<5;turn++)
                {
                    if(!w.Done)
                    {
                        w.BlueStep(i=>{calls++;return policy.Pick(w,i,z);});
                        w.Advance(true);
                        if(w.redLive>0) red=w.Center(5);
                    }
                    int live=Math.Max(1,w.blueLive);
                    float hits=group.Count(i=>w.a[i].Alive && w.Sheltered(w.a[i].pos,w.Pad(w.a[i].pos)));
                    cover+=hits/live;
                }
                V centroid=V.zero,angular=V.zero;
                foreach(int i in group)
                {
                    centroid+=w.a[i].pos/group.Length;
                    angular+=(w.a[i].pos-red).normalized/group.Length;
                }
                float spread=1-angular.magnitude;
                float push=startGap-group.Average(i=>V.Distance(w.a[i].pos,focus));
                float lateral=Mathf.Abs(V.Dot(centroid-blue,new V(-axis.y,axis.x)));
                float away=group.Average(i=>V.Distance(w.a[i].pos,red))-startGap;
                csv.WriteLine($"{key},1,{(w.Done?1:0)},{spread:R},{push:R},{lateral:R},{cover/5:R},{away:R},{group.Length},{calls},{w.hash:x16}");
            }
        }

        public static void Replay(string dir,int seed,Actor actor)
        {
            int capacity=LabEntry.Number("capacity",16);
            bool shared=LabEntry.Arg("wire")=="shared";
            using var csv=File.CreateText(Path.Combine(dir,"replay.csv"));
            csv.WriteLine("episode,tick,active,mode,control,pads,pawns,trace,eligible,policy_actions,emergency");
            int available=0;
            void Record(World w,string key,string z)
            {
                string pads=string.Join(" ",w.charge);
                string pawns=string.Join(" ",w.a.Select(p=>$"{p.pos.x:R} {p.pos.y:R} {p.hp:R}"));
                string actions=w.tick>0?string.Join("",w.picked):"";
                string emergency=w.tick>0?string.Join("",w.emergency.Select(x=>x?"1":"0")):"";
                string eligible=w.tick>0?available.ToString():"";
                csv.WriteLine($"{key},{w.tick},{z},{w.mode},{w.control:R},{pads},{pawns},{w.hash:x16},{eligible},{actions},{emergency}");
            }
            string file=LabEntry.Arg("trace");
            if(file!="")
            {
                foreach(var series in File.ReadLines(file).Skip(1).Select(r=>r.Split(',')).GroupBy(r=>r[0]))
                {
                    var f=series.First();
                    int scenario=int.Parse(f[3]);
                    if(int.Parse(f[2])!=actor.seed || scenario<seed || scenario>=seed+LabEntry.Number("count",1))throw new InvalidDataException("wrong actor or scenario");
                    var w=new World(scenario,(Style)Enum.Parse(typeof(Style),f[4]),Setup.Match,capacity);
                    Record(w,series.Key,"initial");
                    foreach(var row in series)
                    {
                        Z z=(Z)Enum.Parse(typeof(Z),row[8]);
                        if(w.tick!=int.Parse(row[7]))throw new InvalidDataException("misaligned replay clock");
                        available=0;
                        w.BlueStep(i=>{available++;return actor.Pick(w,i,z);});w.Advance(true);
                        if(Math.Abs(w.blue-float.Parse(row[12]))>.0001f || Math.Abs(w.red-float.Parse(row[13]))>.0001f || w.mode.ToString()!=row[10])
                            throw new InvalidDataException("diverging replay");
                        Record(w,series.Key,row[8]);
                    }
                    if(!w.Done)throw new InvalidDataException("truncated replay");
                }
            }
            else for(int scenario=seed;scenario<seed+LabEntry.Number("count",1);scenario++)
            foreach(Style o in Enum.GetValues(typeof(Style)))
            foreach(string g in actor==null?new[]{"B1"}:new[]{"B2","B3"})
            {
                var w=new World(scenario,o,Setup.Match,capacity);
                string key=$"e{actor?.seed??0}_{scenario}_{(int)o}_0_{g}";
                Record(w,key,"initial");
                while(!w.Done)
                {
                    Z z=g=="B3"?Experiment.Rule(w):Z.Push;
                    if(g=="B3" && shared)
                    {
                        var v=new View(w);
                        z=View.Rule(View.CommonPrecision(v.ToQuery("rule",1,z,v,true)));
                    }
                    available=0;
                    if(actor==null)w.BlueStep(null);else w.BlueStep(i=>{available++; return actor.Pick(w,i,z);});
                    w.Advance(true);Record(w,key,actor==null?"BT":z.ToString());
                }
            }
        }
    }
}
