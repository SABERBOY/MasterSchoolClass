using System;
using System.IO;
using System.Linq;
using UnityEngine;
using V=UnityEngine.Vector2;

namespace Lab
{
    public static class Audit
    {
        public static void Check(string outDir)
        {
            Safety.WriteAudit(outDir);
            using var log=File.CreateText(Path.Combine(outDir,"assertions.txt"));
            void Need(bool ok,string label){if(!ok)throw new Exception(label);log.WriteLine("PASS "+label);}
            Need(!Safety.Urgent(false,5,2,true),"inactive priority");
            Need(Safety.Urgent(true,18,6.49f,false) && !Safety.Urgent(true,18,6.50f,false),"entry distance");
            Need(!Safety.Urgent(true,18.1f,1,false),"HP boundary");
            Need(Safety.Urgent(true,18,8.99f,true) && !Safety.Urgent(true,18,9,true),"release distance");
            var w=new World(1000174,Style.Aggressive);
            w.a[0].hp=17; w.a[5].pos=w.a[0].pos+V.right;
            int calls=0;
            int Policy(int i){calls++;return 1;}
            w.BlueStep(Policy);
            Need(calls==4 && w.emergency[0] && w.picked[0]!=1,"BT owns emergency");
            w.a[5].pos=new V(10,0); w.BlueStep(Policy);
            Need(calls==9 && !w.emergency[0] && w.picked[0]==1 && w.releases==1,"clean actor resume");
            w.a[0].pos=new V(15,0);
            Need(!w.Allowed(0,1) && w.Allowed(0,0) && w.Allowed(0,5),"boundary mask");
            w.a[0].hp=0;w.BlueStep(Policy);
            Need(w.picked[0]==0 && !w.Allowed(0,3),"inactive cannot move");
            w=new World(1000174,Style.Balanced);
            w.tick=100;w.RedStep();w.tick=105;w.RedStep();
            Need(w.switches==1 && w.firstSwitch==100,"fixed clock one switch");
            w=new World(1000174,Style.Balanced);w.red=350;w.RedStep();
            Need(w.switches==1 && w.reason=="hp","fixed health switch");
            w=new World(1000174,Style.Counter); w.tick=10;w.red=490;w.RedStep();
            Need(w.switches==0,"one loss not enough");
            w.tick=20;w.red=480;w.RedStep();
            Need(w.switches==1 && w.reason=="two_losses","two consecutive losses");
            w.tick=30;w.red=470;w.RedStep();w.tick=40;w.red=460;w.RedStep();
            Need(w.switches==1,"switch refractory period");
            w=new World(1000000,Style.Aggressive);
            var p=new View(w);
            Gate g=new Gate(.3f);
            string Decision(string group,int id=1,Z z=Z.Push) => g.Judge(group,1,id,p,new View(w),Z.Push,z);
            Need(Decision("Full",2)=="order" && Decision("Full")=="" && Decision("Full")=="order","order and duplicate");
            w.tick=15;Need(Decision("A1")=="","TTL inclusive");
            w.tick=20;Need(Decision("A1")=="ttl","TTL expiry");
            w.tick=40;g=new Gate(.3f);Need(Decision("Full")=="timeout","hard timeout");
            w.tick=5; w.a[p.focus].hp=0;g=new Gate(.3f);
            Need(Decision("Full")=="target" && Decision("A1")=="" && Decision("A3")=="","stale target versus TTL and no-gate");
            w.charge[p.pad]=0;g=new Gate(.3f);
            Need(Decision("Full",1,Z.Hold)=="cover","inactive pad");
            w=new World(1000000,Style.Aggressive);for(int i=5;i<10;i++)w.a[i].pos.y=6;
            g=new Gate(.3f);Need(Decision("Full",1,Z.Flank)=="path","flank bounds");
            w=new World(1000000,Style.Aggressive);w.tick=5;w.blue=305;
            var now=new View(w);g=new Gate(p.Drift(now));
            Need(Decision("Full")=="drift" && p.Invalid(now,Z.Push)=="","strict drift, not invalid");
            g=new Gate(.3f);g.lastChange=0;
            Need(Decision("Full",1,Z.Hold)=="cooldown","hysteresis");
            w=new World(1000000,Style.Evasive);w.tick=445;w.BlueStep(null);w.Advance(false);
            Need(w.Done && w.Finish=="clock" && w.Outcome==0,"clock draw");
            bool mutual=false;
            for(int seed=1000000;seed<1000050 && !mutual;seed++)
            {
                w=new World(seed,Style.Aggressive);
                for(int i=0;i<10;i++)w.a[i].hp=i==0||i==5?1:0;
                w.a[0].pos=V.zero;w.a[5].pos=V.right;w.Advance(false);
                mutual=w.Done && w.Outcome==0 && w.Finish=="mutual";
            }
            Need(mutual,"simultaneous resolution");
            int steps=0;
            foreach(Style s in Enum.GetValues(typeof(Style)))
            for(int i=0;i<50;i++)
            {
                w=new World(1010000+i,s);
                while(!w.Done)
                {
                    w.BlueStep(null);w.Advance(false);steps++;
                    if(w.a.Any(a=>float.IsNaN(a.hp)||a.hp<0||a.hp>100||World.Clamp(a.pos)!=a.pos)
                        || w.charge.Any(q=>q<0 || q>16)) throw new Exception("bounds");
                }
            }
            Need(steps>1000,$"position and charge invariants in {steps} squad decisions");
        }
    }
}
