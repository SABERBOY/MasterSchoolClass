using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using static Lab.LabEntry;

namespace Lab
{
    internal sealed partial class Study
    {
        // Same order and unrounded policy as Gate.Calibration. The prefix is replayable.
        static void Samples(string dir,Actor actor,int start,int n)
        {
            if(start<2000000)throw new ArgumentException("holdout only");
            using var f=File.CreateText(Path.Combine(dir,"states.csv"));
            using var queries=File.CreateText(Path.Combine(dir,"queries.jsonl"));
            f.WriteLine("index,scene,opponent,profile,run,tick,hash,prefix,eligible");
            string profile=Arg("profile","base");
            int index=0;
            foreach(Style style in Enum.GetValues(typeof(Style)))
            for(int seed=start;seed<start+n;seed++)
            for(int run=0;run<2;run++)
            {
                var w=Create(seed,style,profile);
                var history=new List<View>();
                string prefix="";
                while(!w.Done)
                {
                    var current=new View(w);history.Add(current);
                    var q=current.ToQuery("val",1,Z.Push,history[Math.Max(0,history.Count-5)],true);
                    Z z=View.Rule(q);
                    ulong hash=w.hash;
                    if(run==0)w.BlueStep(null);else w.BlueStep(i=>actor.Pick(w,i,z));
                    if(w.tick%20==0)
                    {
                        queries.WriteLine(JsonUtility.ToJson(q));
                        int eligible=w.blueLive-w.emergency.Count(x=>x);
                        f.WriteLine($"{index++},{seed},{style},{profile},{run},{w.tick},{hash:x16},{prefix},{eligible}");
                    }
                    prefix+=run==0?"b":((int)z).ToString();
                    w.Advance(true);
                }
            }
        }
    }
}
