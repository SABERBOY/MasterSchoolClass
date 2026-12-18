using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using UnityEngine;
using V = UnityEngine.Vector2;
using static Lab.LabEntry;

namespace Lab
{
    public static class Experiment
    {
        public static void Run()
        {
            string dir=Arg("out"); string job=Arg("job","base");
            int start=Number("start",1000000), count=Number("count",32);
            if(count<1 || count>5000 || (start<1000000 || start+count>1100000) && (start<2000000 || start+count>2100000))
                throw new ArgumentException("Use only development or validation seeds");
            if(Directory.Exists(dir)) throw new IOException("Output exists: "+dir);
            Directory.CreateDirectory(dir);
            Actor actor=null;
            if(Arg("actor")!="")
            {
                actor=new Actor(Arg("actor"));
                actor.Check(Arg("actor")+".check");
            }
            var sw=Stopwatch.StartNew();
            if(job=="base") Base(dir,start,count,actor);
            else if(job.StartsWith("study-") && actor!=null) Study.Run(job,dir,start,count,actor);
            else if(job=="capacity" && start<1100000) Diagnostics.Capacity(dir,start,count,actor);
            else if(job=="middle" && actor!=null && start>=2000000) Diagnostics.Middle(dir,start,count,actor);
            else if(job=="replay") Diagnostics.Replay(dir,start,actor);
            else if(job=="consequences" && actor!=null && start<1100000) Consequences.Run(dir,start,count,actor);
            else if(job=="timing-controls" && actor!=null && start<1100000) SelectorControls.Run(dir,start,count,actor);
            else if(job=="audit") Audit.Check(dir);
            else if(job=="calibrate" && actor!=null) Gate.Calibration(dir,start,count,actor);
            else if(job=="align" && actor!=null) Alignment(dir,start,count,actor);
            else throw new ArgumentException("Unknown job or actor missing");
            sw.Stop();
            File.WriteAllText(Path.Combine(dir,"complete.txt"),$"{job},{start},{count},{actor?.seed??0},{sw.Elapsed.TotalSeconds:R},{Application.unityVersion}\n");
        }
        public static Z Rule(World w)
        {
            float d=V.Distance(w.Center(0),w.Center(5));
            if(w.blue<w.red*.65f && d<5) return Z.Retreat;
            if(d>10 || w.blue>w.red+70) return Z.Push;
            int k=w.Pad(w.Center(0));
            if(k>=0 && V.Distance(World.Pads[k],w.Center(0))<3.6f) return Z.Hold;
            if(d<5) return Z.Surround;
            return Z.Flank;
        }
        static double Quantile(List<long> times,double q)
        {
            times.Sort();
            return times[(int)Math.Ceiling(q*times.Count)-1]*1000.0/Stopwatch.Frequency;
        }
        public static void Base(string dir,int start,int count,Actor actor)
        {
            bool shared=Arg("wire")=="shared";
            int capacity=Number("capacity",16);
            using var details=(shared || Number("details",0)==1)?File.CreateText(Path.Combine(dir,"decisions.csv")):null;
            details?.WriteLine("group,train_seed,scenario,opponent,tick,active,switched,blue_hp,red_hp,micro_count,red_mode,blue_live,red_live,control,trace");
            using var summary=File.CreateText(Path.Combine(dir,"matches.csv"));
            using var changes=File.CreateText(Path.Combine(dir,"switches.csv"));
            using var trace=File.CreateText(Path.Combine(dir,"trace.csv"));
            summary.WriteLine("group,train_seed,scenario,opponent,result,end,ticks,blue_hp,red_hp,control,blue_live,red_live,switches,first_switch,preemptions,releases,preempt_steps,ai_p50_ms,ai_p99_ms,ai_max_ms,digest");
            changes.WriteLine("group,train_seed,scenario,opponent,tick,reason,mode,blue_hp,red_hp");
            trace.WriteLine("group,train_seed,scenario,opponent,tick,z,mode,blue_hp,red_hp,control,actions,preempt,digest");
            using var ticks=File.CreateText(Path.Combine(dir,"timing.csv"));
            ticks.WriteLine("group,train_seed,scenario,opponent,tick,ai_ms");
            foreach(string group in actor==null?new[]{"B1"}:new[]{"B2","B3"})
            foreach(Style style in Enum.GetValues(typeof(Style)))
            for(int seed=start-1;seed<start+count;seed++)
            {
                bool warm=seed<start;
                var w=new World(warm?1000999:seed,style,Setup.Match,capacity);
                var views=new List<View>();
                var times=new List<long>(100);
                string key=$"{group},{actor?.seed??0},{seed},{style}";
                Z z=Z.Push;
                Func<int,int> pick=actor==null?null:i=>actor.Pick(w,i,z);
                while(!w.Done)
                {
                    long t=Stopwatch.GetTimestamp();
                    if(group=="B3")
                    {
                        if(shared)
                        {
                            var current=new View(w);views.Add(current);
                            z=View.Rule(View.CommonPrecision(current.ToQuery("rule",1,z,views[Math.Max(0,views.Count-5)],true)));
                        }
                        else z=Rule(w);
                    }
                    w.BlueStep(pick);
                    long elapsed=Stopwatch.GetTimestamp()-t;
                    times.Add(elapsed);
                    float b=w.blue,r=w.red;
                    int eligible=actor==null?0:w.blueLive-w.emergency.Count(x=>x);
                    if(!warm) ticks.WriteLine($"{key},{w.tick},{elapsed*1000.0/Stopwatch.Frequency:R}");
                    w.Advance(true);
                    if(warm) continue;
                    details?.WriteLine($"{key},{w.tick-5},{(actor==null?"BT":z.ToString())},{(w.reason==""?0:1)},{w.blue:R},{w.red:R},{eligible},{w.mode},{w.blueLive},{w.redLive},{w.control:R},{w.hash:x16}");
                    if(w.reason!="") changes.WriteLine($"{key},{w.lastSwitch},{w.reason},{w.mode},{b:R},{r:R}");
                    if(seed==start) trace.WriteLine($"{key},{w.tick},{(group=="B1"?"BT":z.ToString())},{w.mode},{w.blue:R},{w.red:R},{w.control:R},{string.Join("",w.picked)},{w.emergency.Count(x=>x)},{w.hash:x16}");
                }
                if(warm) continue;
                summary.WriteLine($"{key},{w.Outcome},{w.Finish},{w.tick},{w.blue:R},{w.red:R},{w.control:R},{w.blueLive},{w.redLive},{w.switches},{w.firstSwitch},{w.preemptions},{w.releases},{w.preemptSteps},{Quantile(times,.5):R},{Quantile(times,.99):R},{Quantile(times,1):R},{w.hash:x16}");
            }
        }

        public static void Alignment(string dir,int start,int count,Actor actor)
        {
            using var output=File.CreateText(Path.Combine(dir,"alignment.csv"));
            output.WriteLine("train_seed,scenario,opponent,z,spread,progress,lateral,cover,disengage,first_actions,trace,blue_live,red_live,first_state");
            foreach(Style style in Enum.GetValues(typeof(Style)))
            for(int seed=start;seed<start+count;seed++)
            foreach(Z z in Enum.GetValues(typeof(Z)))
            {
                var w=new World(seed,style,Setup.Probe);
                var b=w.Center(0); var r=w.Center(5);
                V axis=(r-b).normalized;
                float initial=0, cover=0;
                var first=(Pawn[])w.a.Clone();
                string actions="";
                for(int i=0;i<5;i++) initial+=V.Distance(first[i].pos,r)/5;
                var initialState=string.Join("/",first.Select(x=>$"{x.pos.x:R}:{x.pos.y:R}:{x.hp:R}"));
                for(int j=0;j<5;j++)
                {
                    w.BlueStep(i=>actor.Pick(w,i,z));
                    if(j==0) actions=string.Join("",w.picked);
                    w.Advance(true);
                    if(w.Done) throw new Exception("probe ended before measurement");
                    foreach(var p in w.a.Take(5)) if(p.Alive && w.Sheltered(p.pos,w.Pad(p.pos))) cover+=.2f/w.blueLive;
                }
                V sum=V.zero, red=w.Center(5);
                float progress=initial, retreat=-initial;
                for(int i=0;i<5;i++)
                {
                    V p=w.a[i].pos;
                    sum+=(p-red).normalized/5; progress-=V.Distance(p,r)/5;
                    retreat+=V.Distance(p,red)/5;
                }
                float lat=Mathf.Abs(V.Dot(w.a.Take(5).Aggregate(V.zero,(v,p)=>v+p.pos)/5-b,new V(-axis.y,axis.x)));
                output.WriteLine($"{actor.seed},{seed},{style},{z},{1-sum.magnitude:R},{progress:R},{lat:R},{cover:R},{retreat:R},{actions},{w.hash:x16},{w.blueLive},{w.redLive},{initialState}");
            }
        }
    }
}
