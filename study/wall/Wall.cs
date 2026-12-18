using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;
using Clock=System.Diagnostics.Stopwatch;
using static Lab.LabEntry;

namespace Lab
{
    // Added only to the stand-alone real-time measurement project.
    // Do not wait for unfinished network work in a live game.
    internal sealed partial class Study
    {
        internal sealed class Wall:IDisposable
        {
            readonly Study io;
            readonly Actor policy;
            readonly int start,n;
            readonly StreamWriter frames,times,deliver;
            readonly string dir;
            readonly Queue<(int,Style)> schedule=new Queue<(int,Style)>();
            readonly Dictionary<string,int> releases=new Dictionary<string,int>();
            readonly Clock batch=Clock.StartNew();
            readonly List<View> history=new List<View>();
            readonly List<Ticket> tickets=new List<Ticket>();
            World w;
            StudyGate gate;
            View previous;
            Ticket pending;
            Task<(string json,long completed)> rpcTask;
            string key;
            long epoch,frameStart;
            int frame;
            double issuedAt;
            bool disposed;

            public Wall()
            {
                dir=Arg("out");start=Number("start",-1);n=Number("count",-1);
                if(start<1000000 || start+n>1100000 || n<1 || n>16)throw new ArgumentException("development only");
                if((Arg("port")=="")==(Arg("replies")=="") || Arg("wire")!="shared" || Arg("timing")!="yes")
                    throw new ArgumentException("one live service or one recorded stream");
                if(Directory.Exists(dir))throw new IOException(dir);
                Directory.CreateDirectory(dir);
                policy=new Actor(Arg("actor"));policy.Check(Arg("actor")+".check");
                Application.targetFrameRate=60;
                io=new Study(dir,policy);
                if(Arg("replies")!="")
                    foreach(string line in File.ReadLines(Arg("replies")).Skip(1))
                    {
                        string[] r=line.Split(',');
                        releases.Add($"{r[0]}:{r[1]}:{r[2]}",int.Parse(r[4]));
                    }
                frames=File.CreateText(Path.Combine(dir,"frames.csv"));
                times=File.CreateText(Path.Combine(dir,"decision.csv"));
                deliver=File.CreateText(Path.Combine(dir,"delivery.csv"));
                frames.WriteLine("episode,frame,start_ms,delta_ms");
                times.WriteLine("episode,tick,frame,decision_ms,poll_ms,after_poll_ms,end_ms,arrived,submitted");
                deliver.WriteLine("episode,id,snap,receive,issued_ms,ready_ms,handled_ms");
                for(int i=start;i<start+n;i++)
                    foreach(Style o in new[]{Style.Aggressive,Style.Evasive,Style.Balanced,Style.Counter})schedule.Enqueue((i,o));
            }
            static double Ms(long ticks)=>ticks*1000.0/Clock.Frequency;
            double At(long stamp)=>Ms(stamp-epoch);
            double Now()=>At(Clock.GetTimestamp());
            void Begin()
            {
                var row=schedule.Dequeue();
                w=Create(row.Item1,row.Item2,"p16d90");gate=new StudyGate("Watch",true);
                key=$"s{policy.seed}_{row.Item1}_{(int)row.Item2}_p16d90_Model_Watch_-1";
                io.known.Clear();history.Clear();tickets.Clear();pending=null;rpcTask=null;
                frame=0;previous=default;frameStart=epoch=Clock.GetTimestamp();
            }
            string Lookup()=>key+":"+pending.id+":"+pending.origin.tick;
            void Send(View v)
            {
                pending=new Ticket(tickets.Count+1,v);tickets.Add(pending);previous=v;
                if(io.rpc==null)
                {
                    issuedAt=Now();
                    pending.z=io.replay[Lookup()];
                    return;
                }
                var prior=history[Math.Max(0,history.Count-5)];
                var q=View.CommonPrecision(v.ToQuery(key,pending.id,gate.current,prior,true));
                string payload=JsonUtility.ToJson(q);
                issuedAt=Now();
                rpcTask=io.rpc.Request(payload).ContinueWith(job=>
                    (job.GetAwaiter().GetResult(),Clock.GetTimestamp()),CancellationToken.None,
                    TaskContinuationOptions.ExecuteSynchronously,TaskScheduler.Default);
            }
            bool Ready(bool ended=false)
            {
                if(pending==null)return false;
                return io.rpc!=null?rpcTask.IsCompleted:releases[Lookup()]==(ended?-1:w.tick);
            }
            Ticket Take(out double completed,bool ended=false)
            {
                var c=pending;
                if(io.rpc!=null)
                {
                    if(!rpcTask.IsCompleted)throw new InvalidOperationException("premature read");
                    var result=rpcTask.GetAwaiter().GetResult();
                    completed=At(result.completed);
                    var r=JsonUtility.FromJson<Reply>(result.json);
                    if(r.episode!=key || r.request_id!=c.id || r.snapshot_tick!=c.origin.tick || r.backend!="vllm" ||
                        !Enum.TryParse<Z>(r.tag,out var tag) || r.tag!=tag.ToString() || !Enum.IsDefined(typeof(Z),tag))
                        throw new InvalidDataException("route");
                    c.z=tag;rpcTask=null;
                }
                else
                {
                    completed=-1;
                    if(!Ready(ended) || !io.replay.Remove(Lookup()) || !releases.Remove(Lookup()))throw new InvalidDataException("recorded delivery");
                }
                pending=null;
                if(ended){c.admission="ended";c.Close(w.tick,"ended");}
                return c;
            }
            void LogDelivery(Ticket c,double sent,double finished,double handled)
            {
                deliver.WriteLine($"{key},{c.id},{c.origin.tick},{c.received},{sent:R},{finished:R},{handled:R}");
            }
            void End()
            {
                gate.Finish(w.tick);
                foreach(var c in tickets)
                {
                    if(c.resolution=="")throw new InvalidDataException("unclosed");
                    io.calls.WriteLine($"{key},{c.id},{c.origin.tick},{c.z},{c.received},{c.admission},{c.opportunity},{c.activated},{c.resolution},{c.closed},{c.withdrawn},{c.origin.focus},{c.origin.pad},{StudyGate.Current(c.origin,c.z)}");
                }
                io.games.WriteLine($"{key},{policy.seed},{w.seed},{w.style},p16d90,Model,Watch,-1,{w.Outcome},{w.Finish},{w.tick},{w.switches},{w.firstSwitch},{gate.changes},{w.preemptions},{tickets.Count},{w.hash:x16}");
                io.games.Flush();io.steps.Flush();io.states.Flush();io.calls.Flush();io.cpu.Flush();frames.Flush();times.Flush();deliver.Flush();
                w=null;
            }
            public bool Pump()
            {
                if(w==null)
                {
                    if(schedule.Count==0)
                    {
                        if(io.replay.Count!=0 || releases.Count!=0)throw new InvalidDataException("unused labels");
                        Dispose();
                        File.WriteAllText(Path.Combine(dir,"complete.txt"),$"study-wall,{start},{n},{policy.seed},{batch.Elapsed.TotalSeconds:R},{Application.unityVersion}\n");
                        return true;
                    }
                    Begin();
                }
                long stamp=Clock.GetTimestamp();
                double time=At(stamp);
                if(frame>0 && (!w.Done || At(frameStart)<w.tick*100.0))frames.WriteLine($"{key},{frame},{time:R},{Ms(stamp-frameStart):R}");
                frame++;frameStart=stamp;
                if(time<w.tick*100.0)return false;
                if(w.Done)
                {
                    if(pending!=null)
                    {
                        if(!Ready(true))
                        {
                            if(io.rpc==null)throw new InvalidDataException("missed recorded message");
                            return false;
                        }
                        var late=Take(out double ready,true);
                        LogDelivery(late,issuedAt,ready,Now());
                    }
                    End();return false;
                }
                int before=io.State(w);
                // The two timestamps bracket the non-blocking readiness test.
                long t0=Clock.GetTimestamp();
                var current=new View(w);history.Add(current);
                double poll=Now();
                bool received=Ready();
                double after=Now(),readyTime=-1,oldIssue=issuedAt;
                Ticket arrival=received?Take(out readyTime):null;
                gate.StartDecision(w,current,arrival,tickets.Count);
                int members=gate.Step(w,current,policy);
                int issued=0;
                if(pending==null && Gate.Trigger(current,previous,tickets.Count==0,false))
                {
                    Send(current);issued=pending.id;
                }
                long t1=Clock.GetTimestamp();
                if(received)LogDelivery(arrival,oldIssue,readyTime,At(t1));
                io.cpu.WriteLine($"{key},{w.tick},{Ms(t1-t0):R},0");
                times.WriteLine($"{key},{w.tick},{frame-1},{At(t0):R},{poll:R},{after:R},{At(t1):R},{arrival?.id??0},{issued}");
                string emerg=string.Join("",w.emergency.Select(x=>x?"1":"0"));
                string condition=StudyGate.Current(current,gate.current);
                string legacy=gate.owner==null?"":gate.owner.origin.Invalid(current,gate.current);
                w.Advance(true);
                io.steps.WriteLine($"{key},{current.tick},{before},{io.State(w)},{gate.current},{gate.source},{gate.OwnerId},{members},{emerg},{string.Join("",w.picked)},{w.mode},{(w.reason==""?0:1)},{condition},{legacy}");
                return false;
            }
            public void Dispose()
            {
                if(disposed)return;
                disposed=true;frames.Dispose();times.Dispose();deliver.Dispose();io.Dispose();
            }
        }
    }
}
