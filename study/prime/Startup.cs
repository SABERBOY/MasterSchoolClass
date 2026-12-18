using System;
using System.IO;
using Clock=System.Diagnostics.Stopwatch;
using static Lab.LabEntry;

namespace Lab
{
    internal sealed partial class Study
    {
        // In the J build alone. The scheduled worlds and the timed portion of
        // the G loop are unchanged. Preparation never calls io.State or End.
        internal sealed partial class Wall
        {
            int loadStage,loadingPolls,firstMembers;
            double loadStart,firstEnd;
            string opening,digest5;

            bool PrepareDuringLoad()
            {
                if(loadStage==2)return false;
                if(loadStage==0)
                {
                    string mode=Arg("prime");
                    if(mode=="cold"){loadStage=2;return false;}
                    if(mode!="prepared")throw new ArgumentException("prime mode");
                    epoch=Clock.GetTimestamp();
                    key=$"boot_{policy.seed}";
                    w=Create(1009000,Style.Aggressive,"p16d90");
                    gate=new StudyGate("Watch",true);
                    loadStart=Now();
                    var initial=new View(w);history.Add(initial);
                    if(Ready())throw new InvalidDataException("nonempty queue");
                    gate.StartDecision(w,initial,null,tickets.Count);
                    firstMembers=gate.Step(w,initial,policy);
                    if(!Gate.Trigger(initial,previous,true,false))throw new InvalidDataException("no initial trigger");
                    Send(initial);
                    firstEnd=Now();
                    opening=string.Join("",w.picked);
                    w.Advance(true);
                    digest5=w.hash.ToString("x16");
                    loadStage=1;
                    return true;
                }
                loadingPolls++;
                if(!Ready())return true;
                double secondStart=Now();
                var next=new View(w);history.Add(next);
                var arrival=Take(out double ready);
                gate.StartDecision(w,next,arrival,tickets.Count);
                int secondMembers=gate.Step(w,next,policy);
                double secondEnd=Now();
                string following=string.Join("",w.picked);
                w.Advance(true);
                gate.Finish(w.tick);
                double elapsed=Now();
                if(w.tick!=10 || tickets.Count!=1 || arrival.id!=1 || arrival.received!=5 ||
                    rpcTask!=null || pending!=null || firstMembers==0 || secondMembers==0)
                    throw new InvalidDataException("incomplete preparation");
                File.WriteAllText(Path.Combine(dir,"startup.csv"),
                   "episode,id,snap,receive,tag,admission,activation,resolution,first_members,second_members,opening,following,digest5,digest10,polls,first_start_ms,issued_ms,first_end_ms,ready_ms,second_start_ms,second_end_ms,elapsed_ms\n"+
                   $"{key},{arrival.id},{arrival.origin.tick},{arrival.received},{arrival.z},{arrival.admission},{arrival.activated},{arrival.resolution},{firstMembers},{secondMembers},{opening},{following},{digest5},{w.hash:x16},{loadingPolls},{loadStart:R},{issuedAt:R},{firstEnd:R},{ready:R},{secondStart:R},{secondEnd:R},{elapsed:R}\n");
                // Reset the disposable world and all state used for formal play.
                tickets.Clear();history.Clear();previous=default;
                w=null;gate=null;key=null;issuedAt=0;
                epoch=frameStart=0;frame=0;
                loadStage=2;
                return true;
            }
        }
    }
}
