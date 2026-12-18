using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using Clock=System.Diagnostics.Stopwatch;
using UnityEngine;
using static Lab.LabEntry;

namespace Lab
{
    // Controlled simulation clock. Wall time can include waiting for a reply.
    internal sealed partial class Study:IDisposable
    {
        readonly Actor actor;
        readonly StreamWriter games,steps,calls,states;
        readonly StreamWriter cpu;
        readonly Dictionary<ulong,int> known=new Dictionary<ulong,int>();
        readonly Dictionary<string,Z> replay=new Dictionary<string,Z>();
        readonly bool shared;
        readonly Loopback rpc;
        int nextState;
        public static void Run(string job,string dir,int first,int n,Actor actor)
        {
            if(job=="study-cases"){Cases(dir,actor);return;}
            if(job=="study-samples"){Samples(dir,actor,first,n);return;}
            if(job=="study-bench"){Bench(dir,actor,first,n);return;}
            if(job=="study-forks"){Forks(dir,actor,first,n);return;}
            if(job!="study-run")throw new ArgumentException("study job");
            using var test=new Study(dir,actor);
            test.Series(first,n);
        }
        Study(string dir,Actor a)
        {
            actor=a;
            shared=Arg("wire")=="shared";
            if(Arg("replies")!="")
                foreach(string row in File.ReadLines(Arg("replies")).Skip(1))
                {
                    string[] x=row.Split(',');
                    replay.Add(x[0]+":"+x[1]+":"+x[2],(Z)Enum.Parse(typeof(Z),x[3]));
                }
            if(Arg("port")!="")
            {
                rpc=new Loopback(Number("port",18472));rpc.Connect().GetAwaiter().GetResult();
            }
            games=File.CreateText(Path.Combine(dir,"games.csv"));
            calls=File.CreateText(Path.Combine(dir,"calls.csv"));
            steps=File.CreateText(Path.Combine(dir,"steps.csv"));
            states=File.CreateText(Path.Combine(dir,"states.csv"));
            if(Arg("timing")=="yes")
            {
                cpu=File.CreateText(Path.Combine(dir,"cpu.csv"));
                cpu.WriteLine("episode,tick,ai_ms,controlled_wait_ms");
            }
            games.WriteLine("episode,seed,scene,opponent,profile,selector,arm,lag,result,finish,ticks,switches,first_switch,changes,preemptions,issued,digest");
            calls.WriteLine("episode,id,snap,tag,receive,admission,opportunity,activation,resolution,closed,withdrawn,focus,pad,at_issue");
            steps.WriteLine("episode,tick,pre,post,tag,source,owner,micro,emergency,actions,mode,switched,condition,legacy");
            states.WriteLine("sid,tick,pawns,pads,control,trace");
        }
        static World Create(int seed,Style style,string profile)
        {
            var w=new World(seed,style);
            if(profile=="thin")for(int i=0;i<6;i++)w.charge[i]=i==1||i==4?1:0;
            else if(profile.StartsWith("p"))
            {
                if(!"p4 p8 p4d75 p4d90 p8d75 p8d90 p16d75 p16d90".Split(' ').Contains(profile))throw new ArgumentException("resource profile");
                string[] split=profile.Substring(1).Split('d');
                Array.Fill(w.charge,int.Parse(split[0]));
                if(split.Length==2)w.coveredFactor=int.Parse(split[1])/100f;
            }
            else if(profile=="last" || profile=="spare" || profile=="sameLast" || profile=="sameSpare")
            {
                if(style!=Style.Evasive)throw new ArgumentException("handoff test");
                for(int i=0;i<10;i++)w.a[i].hp=0;
                w.a[0]=new Pawn{pos=new Vector2(-2,0),hp=18};
                w.a[5]=new Pawn{pos=new Vector2(.1f,0),hp=100};
                w.blue=18;w.red=100;w.redLive=w.blueLive=1;
                Array.Clear(w.charge,0,6);w.charge[1]=1;
                if(profile=="spare" || profile=="sameSpare")w.charge[4]=1;
                if(profile.StartsWith("same"))
                {
                    w.a[0].pos=new Vector2(-2.5f,0);
                    w.a[5].pos=Vector2.zero;
                    w.a[5].hp=25;w.red=25;
                }
            }
            else if(profile!="base")throw new ArgumentException("profile "+profile);
            return w;
        }
        // Within each scene/style/profile identical history hashes share one physical row.
        int State(World w)
        {
            if(known.TryGetValue(w.hash,out var sid))return sid;
            sid=++nextState;known.Add(w.hash,sid);
            var p=new StringBuilder();
            foreach(var unit in w.a)
            {
                if(p.Length!=0)p.Append(' ');
                p.Append(unit.pos.x.ToString("R")).Append(' ').Append(unit.pos.y.ToString("R")).Append(' ').Append(unit.hp.ToString("R"));
            }
            states.WriteLine($"{sid},{w.tick},{p},{string.Join(" ",w.charge)},{w.control:R},{w.hash:x16}");
            return sid;
        }
        void Series(int first,int n)
        {
            var profiles=Arg("profiles","base,thin").Split(',');
            var selectors=Arg("selectors","Push,Hold,Cycle").Split(',');
            var arms=Arg("arms","Legacy,Bound,Receipt,Full,Watch,A1,A3").Split(',');
            var styles=Arg("opponents","Aggressive,Evasive,Balanced,Counter").Split(',').Select(s=>(Style)Enum.Parse(typeof(Style),s)).ToArray();
            var lags=Arg("lags","5,15,30").Split(',').Select(int.Parse).ToArray();
            if(first>=2000000 && selectors.Contains("Model"))throw new ArgumentException("closed loop: development only");
            if(!lags.All(x=>x==5||x==15||x==30))throw new ArgumentException("invalid delay");
            if(!arms.All(x=>"Legacy Bound Receipt Full Watch B4 A1 A2 A3".Split(' ').Contains(x)))throw new ArgumentException("arm");
            for(int scene=first;scene<first+n;scene++)
            foreach(Style style in styles)
            foreach(string profile in profiles)
            {
                known.Clear();
                foreach(string selector in selectors)
                foreach(int lag in lags)
                foreach(string arm in arms)
                    Game(scene,style,profile,selector,arm,lag);
                games.Flush();calls.Flush();states.Flush();steps.Flush();
            }
            if(replay.Count!=0)throw new InvalidDataException("unused responses");
        }

        void Game(int scene,Style style,string profile,string selector,string arm,int lag)
        {
            var w=Create(scene,style,profile);
            var gate=new StudyGate(arm,shared);
            var tickets=new List<Ticket>();
            var history=new List<View>();
            string key=$"s{actor.seed}_{scene}_{(int)style}_{profile}_{selector}_{arm}_{lag}";
            Ticket pending=null;
            Task<string> work=null;
            View previous=default;
            void FinishCall(View v,bool ended)
            {
                var c=pending;
                if(work!=null)
                {
                    var r=JsonUtility.FromJson<Reply>(work.GetAwaiter().GetResult());
                    if(r.episode!=key || r.snapshot_tick!=c.origin.tick || r.request_id!=c.id || r.backend!="vllm" ||
                       !Enum.TryParse<Z>(r.tag,out var label) || r.tag!=label.ToString() || !Enum.IsDefined(typeof(Z),label))
                        throw new InvalidDataException("wrong route or tag");
                    c.z=label;work=null;
                }
                if(ended){c.admission="ended";c.Close(v.tick,"ended");}
                pending=null;
            }
            while(!w.Done)
            {
                int pre=State(w);
                double wait=0;
                if(work!=null && w.tick==pending.origin.tick+lag)
                {
                    // Keep the wall wait outside of the measured simulation decision.
                    long waitStart=Clock.GetTimestamp();
                    work.GetAwaiter().GetResult();
                    wait=(Clock.GetTimestamp()-waitStart)*1000.0/Clock.Frequency;
                }
                long begin=Clock.GetTimestamp();
                var v=new View(w);history.Add(v);
                Ticket arrival=null;
                if(pending!=null && v.tick==pending.origin.tick+lag)
                {
                    arrival=pending;FinishCall(v,false);
                }
                gate.StartDecision(w,v,arrival,tickets.Count);
                int micro=gate.Step(w,v,actor);
                if(pending==null && Gate.Trigger(v,previous,tickets.Count==0,arm=="B4"))
                {
                    int id=tickets.Count+1;
                    var prior=history[Math.Max(0,history.Count-5)];
                    var q=v.ToQuery(key,id,gate.current,prior,arm!="A2");
                    if(shared)q=View.CommonPrecision(q);
                    previous=v;
                    pending=new Ticket(id,v);tickets.Add(pending);
                    switch(selector)
                    {
                        case "Cycle":pending.z=(Z)((id-1)%5);break;
                        case "Available":pending.z=v.usable!=0?Z.Hold:Z.Push;break;
                        case "Rule":pending.z=View.Rule(q);break;
                        case "Model":
                            if(rpc!=null)work=rpc.Request(JsonUtility.ToJson(q));
                            else
                            {
                                string token=key+":"+id+":"+v.tick;
                                pending.z=replay[token];
                                replay.Remove(token);
                            }
                            break;
                        default:pending.z=(Z)Enum.Parse(typeof(Z),selector);break;
                    }
                }
                double elapsed=(Clock.GetTimestamp()-begin)*1000.0/Clock.Frequency;
                cpu?.WriteLine($"{key},{v.tick},{elapsed:R},{wait:R}");
                string emerg=string.Join("",w.emergency.Select(x=>x?"1":"0"));
                string condition=StudyGate.Current(v,gate.current);
                string legacy=gate.owner==null?"":gate.owner.origin.Invalid(v,gate.current);
                w.Advance(true);
                steps.WriteLine($"{key},{v.tick},{pre},{State(w)},{gate.current},{gate.source},{gate.OwnerId},{micro},{emerg},{string.Join("",w.picked)},{w.mode},{(w.reason==""?0:1)},{condition},{legacy}");
            }
            if(pending!=null)FinishCall(new View(w),true);
            gate.Finish(w.tick);
            foreach(var c in tickets)
            {
                if(c.resolution=="")throw new InvalidDataException("unclosed");
                calls.WriteLine($"{key},{c.id},{c.origin.tick},{c.z},{c.received},{c.admission},{c.opportunity},{c.activated},{c.resolution},{c.closed},{c.withdrawn},{c.origin.focus},{c.origin.pad},{StudyGate.Current(c.origin,c.z)}");
            }
            games.WriteLine($"{key},{actor.seed},{scene},{style},{profile},{selector},{arm},{lag},{w.Outcome},{w.Finish},{w.tick},{w.switches},{w.firstSwitch},{gate.changes},{w.preemptions},{tickets.Count},{w.hash:x16}");
        }
        public void Dispose()
        {
            games.Dispose();calls.Dispose();steps.Dispose();states.Dispose();cpu?.Dispose();
            if(rpc!=null)rpc.Shutdown().GetAwaiter().GetResult();
        }
    }
}
