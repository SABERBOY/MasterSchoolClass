using System;
using System.IO;
using System.Text;
using System.Linq;
using System.Diagnostics;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;
using Grpc.Core;
using static Lab.LabEntry;

namespace Lab
{
    // All Unity serialization is on the main thread. gRPC and its synchronous wait live on a worker.
    sealed class Loopback
    {
        readonly Channel channel;
        readonly DefaultCallInvoker invoker;
        readonly Method<string,string> method;
        public Loopback(int port)
        {
            channel=new Channel("127.0.0.1",port,ChannelCredentials.Insecure);
            invoker=new DefaultCallInvoker(channel);
            var codec=Marshallers.Create<string>(s=>Encoding.UTF8.GetBytes(s),b=>Encoding.UTF8.GetString(b));
            method=new Method<string,string>(MethodType.Unary,"lab.Selector","Select",codec,codec);
        }
        public Task<string> Request(string json) => Task.Run(()=>invoker.BlockingUnaryCall(
            method,null,new CallOptions(deadline:DateTime.UtcNow.AddSeconds(65)),json));
        public Task Shutdown()=>channel.ShutdownAsync();
        public Task Connect()=>channel.ConnectAsync(DateTime.UtcNow.AddSeconds(10));
    }

    public sealed class NetworkPilot:IDisposable
    {
        const double TickMS=100;
        static readonly string[] Arms={"Full","B4","A1","A2","A3"};
        readonly string dir,expectedBackend;
        readonly Actor actor;
        readonly Loopback rpc;
        readonly StreamWriter events,steps,summary,frames;
        readonly List<View> history=new List<View>();
        readonly Queue<(string,Style,int,int)> schedule=new Queue<(string,Style,int,int)>();
        readonly Stopwatch batch=Stopwatch.StartNew(),clock=new Stopwatch();
        readonly float theta;
        readonly int first,n;
        readonly bool realtime,shared;
        readonly int capacity;
        readonly Task ready;
        Task closing;
        World w;
        Gate gate;
        string key,group,episode;
        int lag,id,issued,accepted,rejected,invalid,activations,bootTicks,fallbackTicks,changes,unapplied;
        long input,output;
        Task<string> pending;
        View snapshot;
        Z active;
        bool boot, fallback;
        double previousFrame;
        int frame;
        public NetworkPilot()
        {
            Application.targetFrameRate=60;
            dir=Arg("out");first=Number("start",1000000);n=Number("count",1);
            if(first<1000000 || first+n>1100000 || n<1 || n>32) throw new ArgumentException("network pilot is dev only");
            theta=float.Parse(Arg("theta"));expectedBackend=Arg("backend","vllm");
            if(expectedBackend!="fixture" && expectedBackend!="vllm")throw new ArgumentException("backend");
            realtime=Arg("clock","controlled")=="wall";
            shared=Arg("wire")=="shared";
            capacity=Number("capacity",16);
            actor=new Actor(Arg("actor"));actor.Check(Arg("actor")+".check");
            if(Directory.Exists(dir))throw new IOException("existing output");
            Directory.CreateDirectory(dir);
            events=File.CreateText(Path.Combine(dir,"calls.csv"));
            steps=File.CreateText(Path.Combine(dir,"steps.csv"));
            summary=File.CreateText(Path.Combine(dir,"online.csv"));
            frames=File.CreateText(Path.Combine(dir,"frames.csv"));
            string header="episode,group,train_seed,scenario,opponent,lag,backend,";
            events.WriteLine(header+"request_id,snapshot_tick,apply_tick,proposed,verdict,executed,objective_invalid,drift,prompt_tokens,completion_tokens,inference_ms,focus,focus_live,pad,pad_live,red_center_y,micro_count");
            steps.WriteLine(header+"tick,active,source,red_mode,switched,blue_hp,red_hp,micro_count,ai_ms,frame,wall_ms");
            summary.WriteLine(header+"result,end,ticks,changes,switches,first_switch,issued,accepted,rejected,unapplied,activations,invalid,startup_ticks,fallback_ticks,prompt_tokens,completion_tokens,wall_ms,digest");
            frames.WriteLine("episode,frame,delta_ms");
            var selected=Arg("arms",realtime?"Full":string.Join(",",Arms)).Split(',');
            var opponents=Arg("opponents","Aggressive,Evasive,Balanced,Counter").Split(',');
            var delays=realtime?new[]{-1}:Arg("lags","5,15,30").Split(',').Select(int.Parse).ToArray();
            foreach(int s in Enumerable.Range(first,n))
            foreach(string o in opponents)
            foreach(int l in delays)
            foreach(string arm in selected)
            {
                if(!Arms.Contains(arm)||(!realtime && !new[]{5,15,30}.Contains(l)))throw new ArgumentException("invalid arm");
                schedule.Enqueue((arm,(Style)Enum.Parse(typeof(Style),o),l,s));
            }
            rpc=new Loopback(Number("port",18472));ready=rpc.Connect();
        }
        void Begin()
        {
            var row=schedule.Dequeue();group=row.Item1;lag=row.Item3;
            w=new World(row.Item4,row.Item2,Setup.Match,capacity);gate=new Gate(theta);
            id=issued=accepted=rejected=invalid=activations=bootTicks=fallbackTicks=changes=unapplied=frame=0;
            input=output=0;active=Z.Push;fallback=false;boot=true;
            episode=$"e{actor.seed}_{row.Item4}_{(int)w.style}_{lag}_{group}";
            key=$"{episode},{group},{actor.seed},{w.seed},{w.style},{lag},{expectedBackend}";
            history.Clear();pending=null;previousFrame=0;clock.Restart();
        }
        bool Need(View v)
        {
            if(pending!=null)return false;
            if(id==0)return true;
            if(group=="B4")return v.tick%50==0;
            int age=v.tick-snapshot.tick;
            if(age<20)return false;
            return age>=80 || v.allyCount!=snapshot.allyCount || v.rivalCount!=snapshot.rivalCount ||
                Math.Abs(v.range-snapshot.range)>=4 || Math.Abs(v.blue-v.red-snapshot.blue+snapshot.red)>=50;
        }
        void CompleteRequest(View origin,int request,bool ended,View v,string verdict,Reply r,int micro,Z? executed)
        {
            input+=r.prompt_tokens;output+=r.completion_tokens;
            var z=(Z)Enum.Parse(typeof(Z),r.tag);
            string objective=ended?"":origin.Invalid(v,z);
            bool focus=origin.focus>=0 && (v.live&(1<<origin.focus))!=0;
            bool pad=origin.pad>=0 && (v.usable&(1<<origin.pad))!=0;
            events.WriteLine($"{key},{request},{origin.tick},{(ended?-1:v.tick)},{r.tag},{verdict},{executed?.ToString()??""},{objective},{origin.Drift(v):R},{r.prompt_tokens},{r.completion_tokens},{r.inference_ms:R},{origin.focus},{(focus?1:0)},{origin.pad},{(pad?1:0)},{v.r.y:R},{micro}");
        }
        Reply Receive()
        {
            var r=JsonUtility.FromJson<Reply>(pending.GetAwaiter().GetResult());
            if(r.episode!=episode || r.snapshot_tick!=snapshot.tick || r.request_id!=id || r.backend!=expectedBackend ||
               !Enum.TryParse<Z>(r.tag,out var z) || r.tag!=z.ToString() || !Enum.IsDefined(typeof(Z),z))
                throw new InvalidDataException("unroutable reply");
            pending=null;
            return r;
        }
        public bool Pump()
        {
            if(!ready.IsCompleted)return false;
            ready.GetAwaiter().GetResult();
            if(w==null)
            {
                if(schedule.Count==0)
                {
                    if(closing==null)closing=rpc.Shutdown();
                    if(!closing.IsCompleted)return false;
                    closing.GetAwaiter().GetResult();
                    Dispose();
                    File.WriteAllText(Path.Combine(dir,"complete.txt"),$"online,{first},{n},{actor.seed},{batch.Elapsed.TotalSeconds:R},{Application.unityVersion}\n");
                    return true;
                }
                Begin();
            }
            double now=clock.Elapsed.TotalMilliseconds;
            if(frame>0 && !w.Done)frames.WriteLine($"{episode},{frame},{now-previousFrame:F4}");
            frame++;previousFrame=now;
            if(w.Done)
            {
                if(pending!=null)
                {
                    if(!pending.IsCompleted)return false;
                    var late=Receive();unapplied++;
                    CompleteRequest(snapshot,id,true,new View(w),"ended",late,0,null);
                }
                summary.WriteLine($"{key},{w.Outcome},{w.Finish},{w.tick},{changes},{w.switches},{w.firstSwitch},{issued},{accepted},{rejected},{unapplied},{activations},{invalid},{bootTicks},{fallbackTicks},{input},{output},{now:F3},{w.hash:x16}");
                summary.Flush();events.Flush();steps.Flush();frames.Flush();w=null;
                return false;
            }
            // A controlled run waits *between* decisions for an overdue wall-clock return.
            // A wall run never waits for the response and advances on the next 0.5s decision.
            if(realtime && now<w.tick*TickMS)return false;
            if(!realtime && pending!=null && w.tick==snapshot.tick+lag && !pending.IsCompleted)return false;
            long t=Stopwatch.GetTimestamp();
            var current=new View(w);history.Add(current);
            var prior=history[Math.Max(0,history.Count-5)];
            Z before=active;
            Reply reply=null;string verdict="";
            if(pending!=null && pending.IsCompleted && (realtime || w.tick==snapshot.tick+lag))
            {
                reply=Receive();
                Z proposal=(Z)Enum.Parse(typeof(Z),reply.tag);
                verdict=gate.Judge(group,id,reply.request_id,snapshot,current,active,proposal);
                boot=false;fallback=verdict!="";
                if(fallback)rejected++;
                else {accepted++;active=proposal;verdict="accepted";}
            }
            if(fallback || boot)active=shared
                ?View.Rule(View.CommonPrecision(current.ToQuery("rule",1,active,prior,true)))
                :Experiment.Rule(w);
            if(active!=before){changes++;gate.lastChange=w.tick;}
            if(boot)bootTicks+=5;
            if(fallback)fallbackTicks+=5;
            int micro=0;
            w.BlueStep(i=>{micro++;return actor.Pick(w,i,active);});
            if(reply!=null && !fallback && micro>0)
            {
                activations++;
                if(snapshot.Invalid(current,active)!="")invalid++;
            }
            View oldSnapshot=snapshot;int oldId=id;
            if(Need(current))
            {
                id++;issued++;snapshot=current;
                var q=current.ToQuery(episode,id,active,prior,group!="A2");
                if(shared) q=View.CommonPrecision(q);
                pending=rpc.Request(JsonUtility.ToJson(q));
            }
            double ai=(Stopwatch.GetTimestamp()-t)*1000.0/Stopwatch.Frequency;
            if(reply!=null)
            {
                // Preserve the returned request even if the same tick submitted a new one.
                CompleteRequest(oldSnapshot,oldId,false,current,verdict,reply,micro,!fallback && micro>0?active:(Z?)null);
            }
            w.Advance(true);
            steps.WriteLine($"{key},{current.tick},{active},{(boot?"startup":fallback?"fallback":"llm")},{w.mode},{(w.reason==""?0:1)},{w.blue:R},{w.red:R},{micro},{ai:R},{frame},{now:F3}");
            return false;
        }
        public void Dispose(){events.Dispose();summary.Dispose();steps.Dispose();frames.Dispose();}
    }
}
