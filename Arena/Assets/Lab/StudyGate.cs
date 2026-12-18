using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using V=UnityEngine.Vector2;

namespace Lab
{
    // A ticket owns one proposal, even if its label equals the current one.
    internal sealed class Ticket
    {
        public readonly int id;
        public readonly View origin;
        public Z z;
        public int received=-1,opportunity=-1,activated=-1,withdrawn=-1,closed=-1;
        public string admission="",resolution="";
        public Ticket(int n,View v,Z tag=Z.Push){id=n;origin=v;z=tag;}
        public void Close(int t,string how)
        {
            if(resolution!="")throw new InvalidOperationException("ticket closed twice");
            resolution=how;closed=t;
            if(how=="executed")activated=t;
        }
    }

    internal sealed class StudyGate
    {
        public const float Theta=.266f;
        public readonly string arm;
        public readonly bool shared;
        public Z current=Z.Push;
        public string source="startup";
        public Ticket owner;
        public int lastSeen,lastChange=-100,changes;
        public int OwnerId=>owner==null?0:owner.id;
        public StudyGate(string group,bool precision=false){arm=group;shared=precision;}
        // Clamp is the training reference on this obstacle-free, convex map.
        // A missing binding is not a command failure if the policy can retarget.
        public static string Current(View v,Z z)
        {
            if(z==Z.Retreat)return "";
            if(z==Z.Hold)return v.usable==0?"cover":"";
            if(v.rivalCount==0)return "target";
            if(z==Z.Flank)
            {
                V point=World.Clamp(v.r+new V(-1,8));
                if(!(Mathf.Abs(point.x)<=15 && Mathf.Abs(point.y)<=12))return "path";
            }
            return "";
        }
        string Condition(Ticket c,View v) => arm=="Legacy" || arm=="Bound" ?
            c.origin.Invalid(v,c.z) : Current(v,c.z);
        string Fresh(Ticket c,View v)
        {
            if(v.tick-c.origin.tick>Gate.Timeout)return "timeout";
            string problem=Condition(c,v);
            if(problem!="")return problem;
            return c.origin.Drift(v)>=Theta?"drift":"";
        }
        string Admit(Ticket c,View v,int expected)
        {
            int age=v.tick-c.origin.tick;
            if(arm=="A3")return "";
            if(arm=="A1")return age>Gate.TTL?"ttl":"";
            if(c.id!=expected || c.id<=lastSeen || age<0)return "order";
            lastSeen=c.id;
            string problem=Fresh(c,v);
            if(problem!="")return problem;
            if(c.z!=current && v.tick-lastChange<Gate.Cooldown)return "cooldown";
            return "";
        }
        void Set(Z z,int tick)
        {
            if(z!=current){lastChange=tick;changes++;current=z;}
        }
        public Z Rule(World w,View now)=>shared ?
            View.Rule(View.CommonPrecision(now.ToQuery("rule",1,current,now,false))) : Experiment.Rule(w);
        public void StartDecision(World w,View v,Ticket c,int expected)
        {
            if(c!=null)
            {
                if(c.received>=0)throw new InvalidOperationException("duplicate");
                if(owner!=null && owner.activated<0)owner.Close(v.tick,"replaced");
                owner=null;
                c.received=v.tick;
                string why=Admit(c,v,expected);
                c.admission=why==""?"accepted":why;
                if(why==""){source="proposal";owner=c;Set(c.z,v.tick);}
                else {source="fallback";c.Close(v.tick,"rejected");}
            }
            if(owner==null)Set(Rule(w,v),v.tick);
        }
        // Called from the first real micro-policy callback only, never inferred from a tag.
        public Z FirstMember(World w,View v)
        {
            Ticket c=owner;
            if(c==null)return current;
            if(c.activated<0)
            {
                c.opportunity=v.tick;
                bool verify=arm!="Legacy" && arm!="Receipt" && arm!="A1" && arm!="A3";
                string why=verify?Fresh(c,v):"";
                if(why==""){c.Close(v.tick,"executed");return current;}
                c.Close(v.tick,"blocked_"+why);
            }
            else if((arm=="Watch" || arm=="B4" || arm=="A2") && Condition(c,v)!="")c.withdrawn=v.tick;
            else return current;
            source="fallback";owner=null;
            Set(Rule(w,v),v.tick);
            return current;
        }
        public void Finish(int end)
        {
            if(owner!=null && owner.activated<0)owner.Close(end,"no_member");
        }
        public int Step(World w,View v,Actor actor)
        {
            int micro=0;
            w.BlueStep(i=>{
                if(micro++==0)FirstMember(w,v);
                return actor.Pick(w,i,current);
            });
            return micro;
        }
    }
}
