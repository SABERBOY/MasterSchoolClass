using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using static Lab.LabEntry;
namespace Lab
{
    // Reconstruct two independent worlds, including the opponent's unobserved state, from prior decisions.
    public static class Consequences
    {
        public static void Run(string dir,int start,int count,Actor actor)
        {
            int capacity=Number("capacity",16);
            bool shared=Arg("wire")=="shared";
            using var output=File.CreateText(Path.Combine(dir,"forks.csv"));
            var histories=File.ReadLines(Arg("trace")).Skip(1).Select(s=>s.Split(',')).GroupBy(r=>r[0])
                .ToDictionary(grp=>grp.Key,grp=>grp.ToArray());
            output.WriteLine("episode,request_id,tick,capacity,prefix,precondition,proposal,fallback,proposal_actions,fallback_actions,base_score,p_score,r_score,p_end,r_end,p_ticks,r_ticks,p_hash,r_hash");
            foreach(var c in File.ReadLines(Arg("calls")).Skip(1).Select(s=>s.Split(',')))
            {
                int now=int.Parse(c[9]), snap=int.Parse(c[8]), scenario=int.Parse(c[3]);
                if(now<0)continue;
                if(int.Parse(c[2])!=actor.seed || scenario<start || scenario>=start+count)
                    throw new InvalidDataException("fork outside input cohort");
                Style style=(Style)Enum.Parse(typeof(Style),c[4]);
                Z proposal=(Z)Enum.Parse(typeof(Z),c[10]);
                var series=histories[c[0]];
                var a=new World(scenario,style,Setup.Match,capacity);
                var b=new World(scenario,style,Setup.Match,capacity);
                View origin=default;
                while(a.tick<now)
                {
                    if(a.tick==snap)origin=new View(a);
                    var row=series[a.tick/5];
                    Z prev=(Z)Enum.Parse(typeof(Z),row[8]);
                    if(a.tick!=int.Parse(row[7]))throw new InvalidDataException("invalid prefix time");
                    a.BlueStep(i=>actor.Pick(a,i,prev));a.Advance(true);
                    b.BlueStep(i=>actor.Pick(b,i,prev));b.Advance(true);
                    if(a.hash!=b.hash || Math.Abs(a.blue-float.Parse(row[12]))>.0001f || Math.Abs(a.red-float.Parse(row[13]))>.0001f)
                        throw new InvalidDataException("divergent prefix");
                }
                string why=origin.Invalid(new View(a),proposal);
                if(why!=c[13] || a.Done || snap>=now)throw new InvalidDataException("incorrect fork point");
                string prefix=a.hash.ToString("x16");
                float initial=a.Advantage;
                string pick="",basePick="",first="";
                for(int k=0;k<5;k++)
                {
                    if(!a.Done)
                    {
                        a.BlueStep(i=>actor.Pick(a,i,proposal));a.Advance(true);
                        if(k==0)pick=string.Join("",a.picked);
                    }
                    if(!b.Done)
                    {
                        Z rule;
                        if(shared)
                        {
                            var v=new View(b);
                            rule=View.Rule(View.CommonPrecision(v.ToQuery("rule",1,proposal,v,true)));
                        }
                        else rule=Experiment.Rule(b);
                        b.BlueStep(i=>actor.Pick(b,i,rule));b.Advance(true);
                        if(k==0){basePick=string.Join("",b.picked);first=rule.ToString();}
                    }
                }
                output.WriteLine($"{c[0]},{c[7]},{now},{capacity},{prefix},{why},{proposal},{first},{pick},{basePick},{initial:R},{a.Advantage:R},{b.Advantage:R},{(a.Done?1:0)},{(b.Done?1:0)},{a.tick-now},{b.tick-now},{a.hash:x16},{b.hash:x16}");
            }
        }
    }
}
