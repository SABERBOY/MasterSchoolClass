// Diagnostic reference for Lab.View.focus. No scenes, decisions or Unity files are modified.
using UnityEngine;
using System;
using System.IO;
class FocusProbe
{
    static void Row(BinaryWriter writer,Vector2 b,Vector2 p,Vector2 q)
    {
        float d=(p-b).sqrMagnitude;
        float e=(q-b).sqrMagnitude;
        writer.Write(b.x);writer.Write(b.y);
        writer.Write(p.x);writer.Write(p.y);
        writer.Write(q.x);writer.Write(q.y);
        writer.Write(d);writer.Write(e);writer.Write(e<d?9f:5f);
    }
    public static void Main(string[] args)
    {
        var rng=new System.Random(2026122105);
        Func<Vector2> random=()=>new Vector2(30f*(float)rng.NextDouble()-15f,24f*(float)rng.NextDouble()-12f);
        using(var writer=new BinaryWriter(File.Open(args[0],FileMode.CreateNew,FileAccess.Write)))
        {
            Row(writer,new Vector2(7.563965320587158f,-5.636035919189453f),
                new Vector2(-2.1816234588623047f,-1.3455816507339478f),
                new Vector2(-2.1816234588623047f,-1.345582127571106f));
            for(int i=0;i<1000000;i++)
            {
                var b=random();var p=random();
                Vector2 q=i%2==0?random():new Vector2(p.x,p.y+((i%15)-7)*0.00000025f);
                Row(writer,b,p,q);
            }
        }
        Console.WriteLine("COMPLETE 1 actual event, 500000 independent and 500000 nearby pairs");
    }
}
