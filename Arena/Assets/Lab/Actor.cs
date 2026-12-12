using System;
using System.IO;
using UnityEngine;

namespace Lab
{
    public sealed class Actor
    {
        const int H=64;
        readonly float[] obs=new float[World.Inputs], a=new float[H], b=new float[H], logits=new float[9];
        readonly float[][] weights=new float[6][];
        public readonly int seed;
        public Actor(string file)
        {
            using var reader=new BinaryReader(File.OpenRead(file));
            if(reader.ReadInt32()!=0x50504f31) throw new InvalidDataException("bad actor header");
            seed=reader.ReadInt32();
            int index=0;
            foreach(int n in new[]{H*World.Inputs,H,H*H,H,9*H,9})
            {
                var arr=new float[n];
                for(int i=0;i<n;i++) arr[i]=reader.ReadSingle();
                weights[index++]=arr;
            }
            if(reader.BaseStream.Position!=reader.BaseStream.Length) throw new InvalidDataException("wrong actor size");
        }
        void Layer(float[] x,float[] y,int part)
        {
            float[] w=weights[part], bias=weights[part+1];
            int k=0;
            for(int i=0;i<y.Length;i++)
            {
                float s=bias[i];
                for(int j=0;j<x.Length;j++) s+=w[k++]*x[j];
                y[i]=part==4?s:s/(1+Mathf.Exp(-s));
            }
        }
        public float[] Forward(float[] x)
        {
            Layer(x,a,0);Layer(a,b,2);Layer(b,logits,4);
            return logits;
        }
        public int Pick(World w,int slot,Z z)
        {
            w.Observe(slot,z,obs);
            Forward(obs);
            int best=0;
            for(int i=1;i<9;i++) if(logits[i]>logits[best] && w.Allowed(slot,i)) best=i;
            return best;
        }
        public void Check(string vectors)
        {
            using var r=new BinaryReader(File.OpenRead(vectors));
            int count=0;float max=0;
            while(r.BaseStream.Position<r.BaseStream.Length)
            {
                for(int i=0;i<obs.Length;i++) obs[i]=r.ReadSingle();
                Forward(obs);
                for(int j=0;j<9;j++) max=Math.Max(max,Math.Abs(logits[j]-r.ReadSingle()));
                count++;
            }
            if(count<128 || !(max<.0002f)) throw new InvalidDataException("Actor differs from PyTorch");
            Debug.Log($"ACTOR_PARITY seed={seed} n={count} max_logit_delta={max:R}");
        }
    }
}
