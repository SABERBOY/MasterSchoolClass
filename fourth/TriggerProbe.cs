// Execute the unmodified Lab.Gate.Trigger from the Field player assembly.
// The first row uses the team totals and separation at a recorded control point.
// Other rows concentrate on half-ulp boundaries of the two independent thresholds.
using System;
using System.IO;
using Lab;
using UnityEngine;
class TriggerProbe
{
    static View Set(World w,int tick,float hp,float other,float gap)
    {
        w.tick=tick;w.blue=hp;w.red=other;
        w.blueLive=w.redLive=1;
        for(int i=0;i<10;i++) w.a[i].hp=i==0?hp:i==5?other:0;
        w.a[0].pos=Vector2.zero;w.a[5].pos=new Vector2(gap,0);
        return new View(w);
    }
    static void Row(BinaryWriter f,View prev,View now)
    {
        f.Write(prev.blue);f.Write(prev.red);f.Write(prev.range);
        f.Write(now.blue);f.Write(now.red);f.Write(now.range);
        f.Write(Gate.Trigger(now,prev,false,false)?1f:0f);
    }
    public static void Main(string[] args)
    {
        World w=new World(1,Style.Evasive);
        var rng=new System.Random(20261221);
        Func<float> u=()=>(float)rng.NextDouble();
        using (var f=new BinaryWriter(File.Open(args[0],FileMode.CreateNew,FileAccess.Write)))
        {
            Row(f,Set(w,120,119.10000610351562f,77.69999694824219f,8.615960121154785f),
                  Set(w,140,104.10000610351562f,12.69999885559082f,7.0782341957092285f));
            for(int i=0;i<500000;i++)
            {
                float b=5+480*u(),r=5+480*u(),x=1+85*u();
                float y=x+50+(u()-.5f)*.00006f;
                if (i%2==1) {float swap=x;x=y;y=swap;}
                if(b<x+1)b=x+9;
                if(r<y+1)r=y+8;
                Row(f,Set(w,120,b,r,10f),Set(w,140,b-x,r-y,9f));
            }
            for(int i=0;i<500000;i++)
            {
                float a=1+9*u(),b=a+4f+(u()-.5f)*.000002f;
                Row(f,Set(w,120,30f,28f,a),Set(w,140,28f,25f,b));
            }
        }
        Console.WriteLine("COMPLETE 1 witness and 1000000 artificial calls to Lab.Gate.Trigger");
    }
}
