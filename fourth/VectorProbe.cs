// Diagnostic only. Use the unmodified UnityEngine.CoreModule that ships with Atlas.
// Synthetic coordinates never contribute to a metric. Store float bit patterns for Python.
using UnityEngine;
using System;
using System.IO;

class VectorProbe
{
    static void Line(BinaryWriter writer, Vector2 site, Vector2 blue, Vector2 red)
    {
        float dot = Vector2.Dot(site-blue,red-blue);
        float d = Vector2.Distance(blue,red);
        float advance = dot/Mathf.Max(d,1e-5f);
        float scaled = advance*10f;
        writer.Write(site.x);
        writer.Write(site.y);
        writer.Write(blue.x);
        writer.Write(blue.y);
        writer.Write(red.x);
        writer.Write(red.y);
        writer.Write(d);
        writer.Write(dot);
        writer.Write(scaled);
        writer.Write((float)Mathf.RoundToInt(advance*10f));
    }

    public static void Main(string[] args)
    {
        var r = new System.Random(20261221);
        Func<Vector2> pair=()=>new Vector2(30f*(float)r.NextDouble()-15f,24f*(float)r.NextDouble()-12f);
        using (var writer = new BinaryWriter(File.Create(args[0])))
        {
            Line(writer,new Vector2(-5,-7),new Vector2(-5.698974609375f,-3.716287851333618f),
                    new Vector2(-2.54563307762146f,4.999035358428955f));
            for (int i=0;i<1000000;i++) Line(writer,pair(),pair(),pair());
        }
        Console.WriteLine("COMPLETE 1 recorded boundary and 1000000 artificial vector triples");
    }
}
