using System;
using System.IO;
using UnityEngine;
namespace Lab
{
    [AttributeUsage(AttributeTargets.Field)]
    public class ContractAttribute:Attribute
    {
        public readonly string guard, requires, ends, interrupts;
        public ContractAttribute(string guard,string requires,string ends="next decision",string interrupts="higher priority on reevaluation")
        {this.guard=guard;this.requires=requires;this.ends=ends;this.interrupts=interrupts;}
    }
    public enum Leaf
    {
        [Contract("absent","inactive or no live rival","both available","reset only")] Idle,
        [Contract("urgent","HP <= 18 and nearby rival","distance >= 9 or inactive","absence only")] Escape,
        [Contract("policy","active actor and live rival","one action","emergency or absence")] Micro,
        [Contract("covered","on live pad within 9.5 of rival")] Guard,
        [Contract("near","live pad nearer than 4.2 and within 9 of rival")] Seek,
        [Contract("far","rival farther than 7.5")] Advance,
        [Contract("weak","HP < 45 and rival closer than 4")] Back,
        [Contract("always","no higher guard selected")] Wait
    }
    public static partial class Safety
    {
        readonly struct Branch
        {
            public readonly int bit; public readonly Leaf leaf;
            public Branch(int index,Leaf kind){bit=1<<index;leaf=kind;}
        }
        public static Leaf Select(int inputs)
        {
            foreach(var branch in Tree) if(((inputs|128)&branch.bit)!=0) return branch.leaf;
            throw new InvalidOperationException("No fallback");
        }
        public static int Resolve(World w,int i,int j,Func<int,int> actor)
        {
            int flags=0,k=-1;var p=w.a[i].pos;
            if(!w.a[i].Alive || j<0) flags|=1;
            if(w.emergency[i]) flags|=2;
            if(actor!=null) flags|=4;
            if(j>=0)
            {
                k=w.Pad(p);
                float distance=Vector2.Distance(p,w.a[j].pos);
                if(w.Sheltered(p,k) && distance<9.5f) flags|=8;
                if(k>=0 && (World.Pads[k]-p).magnitude<4.2f && (World.Pads[k]-w.a[j].pos).magnitude<9) flags|=16;
                if(distance>7.5f) flags|=32;
                if(w.a[i].hp<45 && distance<4) flags|=64;
            }
            var leaf=Select(flags);
            switch(leaf)
            {
                case Leaf.Idle:case Leaf.Wait:case Leaf.Guard:return 0;
                case Leaf.Escape:return Escape(w,i,j);
                case Leaf.Micro:return actor(i);
                case Leaf.Seek:return World.Quantize(World.Pads[k]-p);
                case Leaf.Advance:return World.Quantize(w.a[j].pos-p);
                case Leaf.Back:return World.Quantize(p-w.a[j].pos);
                default:throw new InvalidOperationException();
            }
        }
        public static void WriteAudit(string dir)
        {
            using var reg=File.CreateText(Path.Combine(dir,"registry.csv"));
            reg.WriteLine("order,guard,action,requires,ends,interrupts");
            foreach(Leaf a in Enum.GetValues(typeof(Leaf)))
            {
                var field=typeof(Leaf).GetField(a.ToString());
                var c=(ContractAttribute)Attribute.GetCustomAttribute(field,typeof(ContractAttribute));
                reg.WriteLine($"{(int)a},{c.guard},{a},{c.requires},{c.ends},{c.interrupts}");
            }
            using var cases=File.CreateText(Path.Combine(dir,"cases.csv"));
            cases.WriteLine("mask,selected");
            for(int i=0;i<128;i++) cases.WriteLine($"{i},{Select(i)}");
            File.WriteAllText(Path.Combine(dir,"tree.sha256"),FrozenId);
        }
    }
}
