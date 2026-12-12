using System;
using System.IO;
using static Lab.LabEntry;

namespace Lab
{
    public static class SelectorControls
    {
        static readonly string[] Variants={"native","rounded","shared","event","delay5","delay15","delay30"};
        static Z Evaluate(View v,bool integer)
        {
            var q=v.ToQuery("rule",1,Z.Push,v,false);
            if(!integer)return View.Rule(View.CommonPrecision(q));
            q.distance=(float)Math.Round(q.distance,MidpointRounding.ToEven);
            q.pad_distance=(float)Math.Round(q.pad_distance,MidpointRounding.ToEven);
            return View.Rule(q);
        }
        public static void Run(string dir,int start,int count,Actor actor)
        {
            float threshold=float.Parse(Arg("theta"));
            using var file=File.CreateText(Path.Combine(dir,"controls.csv"));
            file.WriteLine("capacity,variant,train_seed,scenario,opponent,ticks,result,end,blue_hp,red_hp,control,issued,accepted,rejected,ended,changes,startup,fallback,digest");
            foreach(int cap in new[]{4,16})
            foreach(Style style in Enum.GetValues(typeof(Style)))
            for(int seed=start;seed<start+count;seed++)
            foreach(string variant in Variants)
            {
                int lag=variant.StartsWith("delay",StringComparison.Ordinal)?int.Parse(variant.Substring(5)):0;
                var w=new World(seed,style,Setup.Match,cap);
                View snap=default;
                var gate=new Gate(threshold);
                int calls=0,accepted=0,refused=0,changes=0,boot=0,back=0;
                bool pending=false,fallback=false,startup=lag>0;
                Z current=Z.Push,answer=Z.Push;
                while(!w.Done)
                {
                    var now=new View(w);Z before=current;
                    if(lag>0)
                    {
                        if(pending && w.tick==snap.tick+lag)
                        {
                            string verdict=gate.Judge("Full",calls,calls,snap,now,current,answer);
                            pending=false;startup=false;fallback=verdict!="";
                            if(fallback)refused++;else{accepted++;current=answer;}
                        }
                        if(startup || fallback)current=Evaluate(now,false);
                        if(startup)boot+=World.Every;
                        if(fallback)back+=World.Every;
                        if(!pending && Gate.Trigger(now,snap,calls==0))
                        {
                            snap=now;calls++;pending=true;answer=Evaluate(now,false);
                        }
                    }
                    else if(variant!="event" || Gate.Trigger(now,snap,calls==0))
                    {
                        current=variant=="native"?Experiment.Rule(w):Evaluate(now,variant=="rounded");
                        snap=now;calls++;accepted++;
                    }
                    if(current!=before){changes++;gate.lastChange=w.tick;}
                    w.BlueStep(i=>actor.Pick(w,i,current));w.Advance(true);
                }
                if(accepted+refused+(pending?1:0)!=calls)throw new InvalidDataException("rule accounting");
                file.WriteLine($"{cap},{variant},{actor.seed},{seed},{style},{w.tick},{w.Outcome},{w.Finish},{w.blue:R},{w.red:R},{w.control:R},{calls},{accepted},{refused},{(pending?1:0)},{changes},{boot},{back},{w.hash:x16}");
            }
        }
    }
}
