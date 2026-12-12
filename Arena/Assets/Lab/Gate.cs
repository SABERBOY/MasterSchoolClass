using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using V=UnityEngine.Vector2;

namespace Lab
{
    // There is no opponent script identifier, hidden mode, random seed or future event in this message.
    [Serializable]
    public sealed class Query
    {
        public string episode,active;
        public int request_id,snapshot_tick,blue_hp,red_hp,blue_alive,red_alive,hp_swing;
        public float distance,pad_distance,closing;
        public bool history;
    }
    [Serializable]
    public sealed class Reply
    {
        public int request_id,snapshot_tick,prompt_tokens,completion_tokens;
        public string episode,tag,backend;
        public float inference_ms;
    }

    public readonly struct View
    {
        public readonly int tick,allyCount,rivalCount,focus,pad,live,usable;
        public readonly float blue,red,range,padDistance;
        public readonly V b,r;
        public View(World w)
        {
            tick=w.tick;allyCount=w.blueLive;rivalCount=w.redLive;
            blue=w.blue;red=w.red;b=w.Center(0);r=w.Center(5);
            range=V.Distance(b,r);pad=w.Pad(b);
            padDistance=pad<0?-1:V.Distance(World.Pads[pad],b);
            int who=-1,aliveMask=0,padMask=0;float best=float.PositiveInfinity;
            for(int i=5;i<10;i++) if(w.a[i].Alive)
            {
                aliveMask|=1<<i;
                float d=(w.a[i].pos-b).sqrMagnitude;
                if(d<best){best=d;who=i;}
            }
            for(int i=0;i<6;i++) if(w.charge[i]>0) padMask|=1<<i;
            focus=who;live=aliveMask;usable=padMask;
        }
        public Query ToQuery(string episode,int id,Z active,View prior,bool history)
        {
            return new Query{episode=episode,request_id=id,snapshot_tick=tick,blue_hp=Mathf.CeilToInt(blue),
                red_hp=Mathf.CeilToInt(red),blue_alive=allyCount,red_alive=rivalCount,
                distance=range,pad_distance=padDistance,history=history,active=active.ToString(),
                hp_swing=history?Mathf.RoundToInt(blue-red-prior.blue+prior.red):0,closing=history?prior.range-range:0};
        }
        public static Query CommonPrecision(Query input)
        {
            // Round before serialization so both selectors receive the same numbers.
            static float One(float x) => (float)(Math.Round((double)x*10,MidpointRounding.AwayFromZero)/10);
            input.distance=One(input.distance);
            input.pad_distance=One(input.pad_distance);
            input.closing=One(input.closing);
            return input;
        }
        public static Z Rule(Query v)
        {
            if(v.blue_hp*100<v.red_hp*65 && v.distance<5)return Z.Retreat;
            if(v.distance>10 || v.blue_hp>v.red_hp+70)return Z.Push;
            if(v.pad_distance>=0 && v.pad_distance<3.6f)return Z.Hold;
            if(v.distance<5)return Z.Surround;
            return Z.Flank;
        }
        public float Drift(View now)
        {
            float hp=(Math.Abs(blue-now.blue)+Math.Abs(red-now.red))/1000;
            float casualties=(Math.Abs(allyCount-now.allyCount)+Math.Abs(rivalCount-now.rivalCount))*.1f;
            float movement=Mathf.Min(1,(V.Distance(b,now.b)+V.Distance(r,now.r))/20);
            float spacing=Mathf.Min(1,Mathf.Abs(range-now.range)/10);
            return .30f*hp+.25f*casualties+.25f*movement+.20f*spacing;
        }
        // Conditions are evaluated again at activation, not inferred from a rejection or drift score.
        // The flat map is convex. Flank requires the unprojected lateral waypoint inside the map.
        public string Invalid(View now,Z z)
        {
            if(z==Z.Hold) return pad<0 || (now.usable&(1<<pad))==0?"cover":"";
            if(z==Z.Retreat) return "";
            if(focus<0 || (now.live&(1<<focus))==0) return "target";
            if(z==Z.Flank && now.r.y+8>12) return "path";
            return "";
        }
    }
    public sealed class Gate
    {
        public const int TTL=15,Timeout=35,Cooldown=15;
        public static bool Trigger(View v,View previous,bool first,bool periodic=false)
        {
            if(first)return true;
            if(periodic)return v.tick%50==0;
            int age=v.tick-previous.tick;
            if(age<20)return false;
            return age>=80 || v.allyCount!=previous.allyCount || v.rivalCount!=previous.rivalCount ||
                Math.Abs(v.range-previous.range)>=4 || Math.Abs(v.blue-v.red-previous.blue+previous.red)>=50;
        }
        public readonly float theta;
        public int lastSeen, lastChange=-100;
        public Gate(float threshold)
        {
            if(!(threshold>0 && threshold<=1)) throw new ArgumentOutOfRangeException("threshold");
            theta=threshold;
        }
        public string Judge(string group,int expected,int id,View past,View now,Z active,Z next)
        {
            int age=now.tick-past.tick;
            // Transport always checks routing, episode and schema before this ablation.
            if(group=="A3") return "";
            if(group=="A1") return age>TTL?"ttl":"";
            if(id!=expected || id<=lastSeen || age<0) return "order";
            lastSeen=id;
            if(age>Timeout) return "timeout";
            var invalid=past.Invalid(now,next);
            if(invalid!="") return invalid;
            if(past.Drift(now)>=theta)return "drift";
            if(next!=active && now.tick-lastChange<Cooldown) return "cooldown";
            return "";
        }
        public static void Calibration(string dir,int first,int n,Actor actor)
        {
            if(first<2000000) throw new ArgumentException("validation only");
            using var output=File.CreateText(Path.Combine(dir,"pairs.csv"));
            using var sample=File.CreateText(Path.Combine(dir,"queries.jsonl"));
            output.WriteLine("scenario,opponent,policy,tick,lag,z,invalid,drift");
            foreach(Style style in Enum.GetValues(typeof(Style)))
            for(int seed=first;seed<first+n;seed++)
            for(int run=0;run<2;run++)
            {
                var w=new World(seed,style);var hist=new List<View>();
                while(!w.Done)
                {
                    var current=new View(w); hist.Add(current);
                    Query q=current.ToQuery("val",1,Z.Push,hist[Math.Max(0,hist.Count-5)],true);
                    Z rule=View.Rule(q);
                    if(w.tick%20==0)sample.WriteLine(JsonUtility.ToJson(q));
                    foreach(int lag in new[]{5,15,30}) if(w.tick>=lag)
                    {
                        View past=hist[hist.Count-1-lag/5];
                        foreach(Z z in Enum.GetValues(typeof(Z)))
                            output.WriteLine($"{seed},{style},{run},{past.tick},{lag},{z},{past.Invalid(current,z)},{past.Drift(current):R}");
                    }
                    if(run==0) w.BlueStep(null); else w.BlueStep(i=>actor.Pick(w,i,rule));
                    w.Advance(false);
                }
            }
        }
    }
}
