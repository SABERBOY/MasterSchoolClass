using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using Clock=System.Diagnostics.Stopwatch;
using static Lab.LabEntry;

namespace Lab
{
    internal sealed partial class Study
    {
        static void Bench(string dir,Actor actor,int first,int n)
        {
            bool all=Arg("fixed","yes")=="yes",middle=Arg("middle","yes")=="yes";
            using var records=File.CreateText(Path.Combine(dir,"cells.csv"));
            using var decisions=File.CreateText(Path.Combine(dir,"timeline.csv"));
            using var timing=File.CreateText(Path.Combine(dir,"timing.csv"));
            records.WriteLine("episode,profile,capacity,damage,method,seed,scene,opponent,result,finish,ticks,blue,red,control,bl,rl,switches,first_switch,protected_blue,protected_red,raw_blue,raw_red,remaining,sheltered,live_steps,digest");
            decisions.WriteLine("episode,tick,active,micro,mode,switched,blue_hp,red_hp,control,bl,rl,protected_blue,protected_red,remaining,hash");
            timing.WriteLine("episode,tick,ai_ms");
            var groups=new List<string>{"B2","B3"};
            if(actor.seed==17)groups.Insert(0,"B1");
            if(all)groups.AddRange(new[]{"Surround","Flank","Hold","Retreat"});
            foreach(string profile in Arg("profiles","base").Split(','))
            {
                if(middle)Diagnostics.Middle(dir,first,n,actor,"middle-"+profile+".csv",(s,o)=>Create(s,o,profile));
                foreach(string g in groups)
                foreach(Style o in Enum.GetValues(typeof(Style)))
                for(int scene=first;scene<first+n;scene++)
                {
                    int seed=g=="B1"?0:actor.seed;
                    string name=$"b{seed}_{scene}_{(int)o}_{profile}_{g}";
                    var w=Create(scene,o,profile);
                    int cap=w.charge[0],live=0,shield=0;
                    var history=new List<View>();
                    Z z=Z.Push;
                    if(!g.StartsWith("B"))z=(Z)Enum.Parse(typeof(Z),g);
                    int micro=0;
                    Func<int,int> choose=g=="B1"?null:i=>{micro++;return actor.Pick(w,i,z);};
                    while(!w.Done)
                    {
                        int tick=w.tick;micro=0;
                        long start=Clock.GetTimestamp();
                        if(g=="B3")
                        {
                            var current=new View(w);history.Add(current);
                            z=View.Rule(View.CommonPrecision(current.ToQuery("rule",1,z,history[Math.Max(0,history.Count-5)],true)));
                        }
                        w.BlueStep(choose);
                        double ms=(Clock.GetTimestamp()-start)*1000.0/Clock.Frequency;
                        w.Advance(true);
                        for(int j=0;j<5;j++)if(w.a[j].Alive)
                        {
                            live++;if(w.Sheltered(w.a[j].pos,w.Pad(w.a[j].pos)))shield++;
                        }
                        timing.WriteLine($"{name},{tick},{ms:R}");
                        decisions.WriteLine($"{name},{tick},{(g=="B1"?"BT":z.ToString())},{micro},{w.mode},{(w.reason==""?0:1)},{w.blue:R},{w.red:R},{w.control:R},{w.blueLive},{w.redLive},{w.protectedBlue},{w.protectedRed},{w.charge.Sum()},{w.hash:x16}");
                    }
                    records.WriteLine($"{name},{profile},{cap},{w.coveredFactor:R},{g},{seed},{scene},{o},{w.Outcome},{w.Finish},{w.tick},{w.blue:R},{w.red:R},{w.control:R},{w.blueLive},{w.redLive},{w.switches},{w.firstSwitch},{w.protectedBlue},{w.protectedRed},{w.rawBlue},{w.rawRed},{w.charge.Sum()},{shield},{live},{w.hash:x16}");
                }
                records.Flush();decisions.Flush();timing.Flush();
            }
        }
    }
}
