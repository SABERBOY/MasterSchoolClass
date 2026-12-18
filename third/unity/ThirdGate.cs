using System;
using System.IO;

namespace Lab
{
    internal sealed partial class StudyGate
    {
        // Distinguish commanded, actually dispatched and proposal-owned clocks.
        Z? actual, proposed;
        int dispatched = -100, owned = -100;
        bool Contextual => arm == "Context" || arm == "Shield" || arm == "Pulse";
        bool Third => Contextual || arm == "Dispatch" || arm == "Owned";

        void Used(int t)
        {
            if(actual != current){actual=current;dispatched=t;}
            if(owner != null && proposed != current){proposed=current;owned=t;}
        }

        bool Cooling(Z z,int t)
        {
            if(arm=="NoCooldown" || arm=="Core")return false;
            if(arm=="Dispatch")return z!=actual && t-dispatched<Gate.Cooldown;
            if(arm=="Owned" || arm=="Shield" || arm=="Pulse")
                return z!=proposed && t-owned<Gate.Cooldown;
            return z!=current && t-lastChange<Gate.Cooldown;
        }

        static bool Conflict(Ticket c,View v)
        {
            Z rule=View.Rule(View.CommonPrecision(v.ToQuery("local",1,c.z,v,false)));
            float loss=(c.origin.blue-c.origin.red)-(v.blue-v.red);
            return c.z!=rule &&
                (rule==Z.Hold || rule==Z.Retreat || v.allyCount<c.origin.allyCount || loss>=50);
        }

        string Screen(Ticket c,View v)
        {
            if(arm=="NoDrift" || arm=="Core" || c.origin.Drift(v)<Theta)return "";
            c.high=true;
            return Contextual && !Conflict(c,v) ? "" : "drift";
        }

        bool Release(Ticket c,View v)
        {
            if(Third || arm=="Watch" || arm=="B4" || arm=="A2" ||
               arm=="Core" || arm=="NoDrift" || arm=="NoCooldown")
                return Condition(c,v)!="" || (arm=="Pulse" && c.high && Conflict(c,v));
            return false;
        }

        // Deterministic boundary fixtures use actual admission and first-member paths.
        public static void ThirdCases(string dir)
        {
            using var report=File.CreateText(Path.Combine(dir,"limits.csv"));
            report.WriteLine("test,observed,expected");
            void Expect(string name,string got,string want){
                report.WriteLine($"{name},{got},{want}");
                if(got!=want)throw new InvalidDataException(name+" "+got+" != "+want);
            }
            World w=new World(1010000,Style.Aggressive);
            void Place(float a,float b,int tick,float blue=500){
                for(int i=0;i<10;i++)w.a[i].pos=new UnityEngine.Vector2(i<5?a:b,0);
                w.tick=tick;w.blue=blue;
            }
            Place(-12,12,0);
            View start=new View(w);
            foreach(string name in new[]{"Watch","Dispatch","Owned","Context","Shield","Pulse","Core"})
            {
                var g=new StudyGate(name,true);
                bool own=name=="Owned" || name=="Shield" || name=="Pulse";
                bool real=own || name=="Dispatch";
                g.Set(Z.Flank,0);
                Expect(name+"_phantom",g.Cooling(Z.Push,5).ToString(),(!real && name!="Core").ToString());
                g.Used(5);
                Expect(name+"_rule",g.Cooling(Z.Push,10).ToString(),(!own && name!="Core").ToString());
                g.owner=new Ticket(1,start,Z.Push);
                g.Set(Z.Push,15);g.Used(15);
                Expect(name+"_same",g.Cooling(Z.Push,16).ToString(),"False");
                Expect(name+"_14",g.Cooling(Z.Flank,29).ToString(),(name!="Core").ToString());
                Expect(name+"_15",g.Cooling(Z.Flank,30).ToString(),"False");
                g.Used(20);
                Expect(name+"_repeat",g.Cooling(Z.Flank,30).ToString(),"False");
                Place(-12,12,35);
                Expect(name+"_35",g.Fresh(new Ticket(2,start),new View(w)),"");
                Place(-12,12,36);
                Expect(name+"_36",g.Fresh(new Ticket(2,start),new View(w)),"timeout");
                Expect(name+"_order",g.Admit(new Ticket(2,start),new View(w),3),"order");
                Place(-12,12,30);
                var check=new StudyGate(name,true);
                Expect(name+"_route",check.Admit(new Ticket(1,start),new View(w),1),"");
                Expect(name+"_dup",check.Admit(new Ticket(1,start),new View(w),1),"order");
                Place(0,4,30);
                bool contextual=g.Contextual || name=="Core";
                var c=new Ticket(2,start,Z.Push);
                Expect(name+"_moved",g.Fresh(c,new View(w)),contextual?"":"drift");
                Place(0,4,30,451);
                Expect(name+"_49",g.Fresh(c,new View(w)),contextual?"":"drift");
                Place(0,4,30,450);
                Expect(name+"_50",g.Fresh(c,new View(w)),name=="Core"?"":"drift");
                Expect(name+"_agrees",g.Fresh(new Ticket(2,start,Z.Surround),new View(w)),contextual?"":"drift");
                Place(-6,2,30);
                Expect(name+"_hold",g.Fresh(c,new View(w)),name=="Core"?"":"drift");
                Place(0,4,30,250);
                Expect(name+"_urgent",g.Fresh(c,new View(w)),name=="Core"?"":"drift");
                Place(0,4,30);
                var delayed=new StudyGate(name,true);
                var x=new Ticket(1,start,Z.Push);
                delayed.StartDecision(w,new View(w),x,1);
                Place(0,4,40);
                delayed.FirstMember(w,new View(w));
                Expect(name+"_late",x.resolution,contextual?"blocked_timeout":"rejected");
                Place(0,4,30);
                var lease=new StudyGate(name,true);
                var y=new Ticket(1,start,Z.Push);
                lease.StartDecision(w,new View(w),y,1);lease.FirstMember(w,new View(w));
                Place(-6,2,35);
                lease.FirstMember(w,new View(w));
                Expect(name+"_continued",y.withdrawn.ToString(),name=="Pulse"?"35":"-1");
                Place(-6,2,30);
                Array.Clear(w.charge,0,w.charge.Length);
                Expect(name+"_no_pad",g.Fresh(new Ticket(2,start,Z.Hold),new View(w)),"cover");
                for(int k=0;k<w.charge.Length;k++)w.charge[k]=16;
            }
        }
    }
}
