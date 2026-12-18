using System;
using UnityEngine;
using V = UnityEngine.Vector2;

namespace Lab
{
    public enum Style { Aggressive, Evasive, Balanced, Counter }
    public enum Z { Surround, Push, Flank, Hold, Retreat }
    public enum RedMode { Chase, Kite, Pressure }
    public enum Setup { Match, Train, Probe }
    public struct Pawn
    {
        public V pos;
        public float hp;
        public bool Alive => hp > 0;
    }

    // This is a discrete game. Rendering and Unity's physics clock cannot change the state.
    public sealed class World
    {
        public const int N=5, Hz=10, Every=5, Limit=450, Inputs=23;
        public const float Speed=3.6f, Range=10, Radius=1.85f;
        public static readonly V[] Pads={new V(-6,-6),new V(-6,0),new V(-6,6),new V(6,-6),new V(6,0),new V(6,6)};
        public static readonly V[] Moves={V.zero,V.right,new V(1,1).normalized,V.up,new V(-1,1).normalized,V.left,new V(-1,-1).normalized,V.down,new V(1,-1).normalized};
        public readonly Pawn[] a=new Pawn[10];
        public readonly int[] charge=new int[6], target=new int[10], picked=new int[5];
        public readonly V[] move=new V[10];
        public readonly bool[] emergency=new bool[5];
        readonly float[] delta=new float[10];
        readonly int[] drain=new int[6];
        public readonly Style style;
        public readonly int seed;
        public RedMode mode;
        public int tick, switches, firstSwitch=-1, lastSwitch=-1, preemptions, releases, preemptSteps;
        public int blueLive=5, redLive=5;
        public float blue=500,red=500, control;
        // Study-only diagnostics for both teams. Never included in policy observations.
        internal float coveredFactor=.55f;
        internal int protectedBlue,protectedRed,rawBlue,rawRed;
        public float Advantage => blue-red+control;
        public bool Done => tick>=Limit || blueLive==0 || redLive==0;
        public int Outcome => blueLive*redLive==0 ? Math.Sign(blueLive-redLive) : Math.Sign(Advantage);
        public string Finish => blueLive*redLive==0 ? (blueLive+redLive==0?"mutual":"elimination") : "clock";
        public string reason="";
        float lastNet;
        int losses;
        public int Decisions => tick/Every;
        public ulong hash=14695981039346656037UL;

        // Counter-based draws. An unused draw for one actor never changes another actor's draw.
        public static uint Mix(uint x)
        {
            unchecked { x^=x>>16; x*=0x7feb352dU; x^=x>>15; x*=0x846ca68bU; return x^(x>>16); }
        }
        public float Draw(int at,int slot,int channel)
        {
            unchecked { return (Mix((uint)seed*0x9e3779b1U ^ (uint)(at+1)*0x85ebca6bU ^ (uint)(slot*32+channel))>>8) * (1f/16777216); }
        }
        public World(int seed, Style style, Setup setup=Setup.Match, int capacity=16)
        {
            this.seed=seed; this.style=style;
            mode=style==Style.Evasive?RedMode.Kite:style==Style.Balanced?RedMode.Pressure:RedMode.Chase;
            if(capacity!=16 && capacity!=4) throw new ArgumentOutOfRangeException(nameof(capacity));
            for(int k=0;k<6;k++) charge[k]=capacity;
            float x=setup==Setup.Probe?5.8f:setup==Setup.Train?2.5f+8*Draw(-1,12,1):10;
            float y=setup==Setup.Train?4*Draw(-1,13,2)-2:0;
            for(int i=0;i<10;i++)
            {
                float side=i<5?-1:1;
                float px=x+(Draw(-1,i,0)-.5f)*1.4f;
                if(setup==Setup.Probe && i>=5) px-=2;
                a[i]=new Pawn { pos=new V(side*px,(i%5-2)*3+y*side+(Draw(-1,i,1)-.5f)*1.4f), hp=100 };
                target[i]=-1;
            }
        }
        public V Center(int start)
        {
            V p=V.zero; int n=0;
            for(int i=start;i<start+5;i++) if(a[i].Alive){ p+=a[i].pos; n++; }
            return p/Math.Max(1,n);
        }
        public int Nearest(int i)
        {
            int start=i<5?5:0, id=-1; float d=float.PositiveInfinity;
            for(int j=start;j<start+5;j++) if(a[j].Alive)
            {
                float dd=(a[j].pos-a[i].pos).sqrMagnitude;
                if(dd<d){ d=dd; id=j; }
            }
            return id;
        }
        public int Pad(V p)
        {
            int id=-1; float best=float.PositiveInfinity;
            for(int k=0;k<6;k++) if(charge[k]>0)
            {
                float d=(Pads[k]-p).sqrMagnitude;
                if(d<best){best=d;id=k;}
            }
            return id;
        }
        public bool Sheltered(V p, int k) => k>=0 && charge[k]>0 && (Pads[k]-p).sqrMagnitude<=Radius*Radius;
        public static V Clamp(V p) => new V(Mathf.Clamp(p.x,-15,15),Mathf.Clamp(p.y,-12,12));
        public static int Quantize(V v)
        {
            if(v.sqrMagnitude<.01f) return 0;
            int best=0; float max=0;
            for(int i=1;i<Moves.Length;i++){ float f=V.Dot(v,Moves[i]); if(f>max){best=i;max=f;} }
            return best;
        }
        public bool Allowed(int i,int action)
        {
            if(action==0) return true;
            if(!a[i].Alive || action<0 || action>8) return false;
            var dest=a[i].pos+Moves[action]*(Speed*Every/Hz);
            return (Clamp(dest)-a[i].pos).sqrMagnitude>.01f;
        }
        public void Observe(int i,Z z,float[] b)
        {
            var me=a[i]; V p=me.pos, e=Center(5)-p, t=Center(0)-p;
            int j=Nearest(i), k=Pad(p);
            V rel=j<0?V.zero:a[j].pos-p, pad=k<0?V.zero:Pads[k]-p;
            b[0]=p.x/15;b[1]=p.y/12;b[2]=me.hp/100;
            b[3]=e.x/10;b[4]=e.y/10;b[5]=e.magnitude/10;
            b[6]=rel.x/10;b[7]=rel.y/10;b[8]=j<0?0:a[j].hp/100;
            b[9]=t.x/6;b[10]=t.y/6;b[11]=pad.x/4;b[12]=pad.y/4;
            b[13]=Sheltered(p,k)?1:0;b[14]=(i-2)*.5f;
            b[15]=blue/500;b[16]=red/500;b[17]=tick/(float)Limit;
            for(int s=0;s<5;s++) b[18+s]=(int)z==s?1:0;
        }
        public void BlueStep(Func<int,int> policy)
        {
            for(int i=0;i<5;i++)
            {
                int j=Nearest(i); var p=a[i].pos;
                bool urgent=Safety.Urgent(a[i].Alive,a[i].hp,j<0?float.PositiveInfinity:(p-a[j].pos).magnitude,emergency[i]);
                if(urgent!=emergency[i]){if(urgent) preemptions++; else if(a[i].Alive) releases++;}
                emergency[i]=urgent;
                if(urgent) preemptSteps++;
                int action=Safety.Resolve(this,i,j,policy);
                picked[i]=Allowed(i,action)?action:0;
                move[i]=Moves[picked[i]];
            }
        }
        public void RedStep()
        {
            reason="";
            if(style==Style.Balanced && switches==0 && (tick>=100 || red<=350))
                Switch(RedMode.Kite,red<=350?"hp":"time");
            if(style==Style.Counter && tick>0 && tick%10==0)
            {
                float net=red-blue;
                losses=net-lastNet<=-3 ? losses+1:0;
                lastNet=net;
                if(losses>=2 && (lastSwitch<0 || tick-lastSwitch>=40))
                {
                    Switch(mode==RedMode.Kite?RedMode.Chase:RedMode.Kite,"two_losses");
                    losses=0;
                }
            }
            for(int i=5;i<10;i++)
            {
                int j=Nearest(i); move[i]=V.zero;
                if(!a[i].Alive || j<0) continue;
                V p=a[i].pos, d=a[j].pos-p;
                var u=d.normalized;
                var side=new V(-u.y,u.x)*(((i+tick/30+seed)%2==0)?1:-1);
                float range=mode==RedMode.Chase?2.5f:mode==RedMode.Kite?8.6f:5.5f;
                V dir=u*(d.magnitude-range);
                if(mode==RedMode.Kite) dir+=side*1.4f;
                if(mode==RedMode.Pressure) dir+=(-p)*.32f;
                if(mode==RedMode.Chase && d.magnitude<3.2f) dir=V.zero;
                move[i]=Moves[Quantize(dir)];
            }
        }
        void Switch(RedMode m,string why)
        {
            if(switches==0) firstSwitch=tick;
            switches++; mode=m; lastSwitch=tick; reason=why;
        }
        public void Advance(bool digest)
        {
            if(Done || tick%Every!=0) throw new InvalidOperationException("invalid step");
            RedStep();
            for(int k=0;k<Every;k++)
            {
                tick++;
                int presence=0;
                for(int i=0;i<10;i++) if(a[i].Alive)
                {
                    a[i].pos=Clamp(a[i].pos+move[i]*(Speed/Hz));
                    if(a[i].pos.sqrMagnitude<16) presence+=i<5?1:-1;
                }
                control+=Math.Sign(presence)*.25f;
            }
            Array.Clear(delta,0,10); Array.Clear(drain,0,6);
            for(int i=0;i<10;i++)
            {
                target[i]=-1;
                if(!a[i].Alive) continue;
                int j=Nearest(i);
                if(j<0) continue;
                float d=V.Distance(a[j].pos,a[i].pos);
                if(d>Range || Draw(tick,i,2)>.90f-.033f*d) continue;
                target[i]=j;
                int k=Pad(a[j].pos);
                bool cover=Sheltered(a[j].pos,k);
                float amount=5+Mathf.Floor(4*Draw(tick,i,3));
                if(cover)
                {
                    drain[k]++;
                    if(j<5){protectedBlue++;rawBlue+=(int)amount;}
                    else {protectedRed++;rawRed+=(int)amount;}
                }
                delta[j]+=(cover?coveredFactor:1f)*amount;
            }
            for(int k=0;k<6;k++) charge[k]=Math.Max(0,charge[k]-drain[k]);
            blue=red=0; blueLive=redLive=0;
            for(int i=0;i<10;i++)
            {
                a[i].hp=Mathf.Max(0,a[i].hp-delta[i]);
                if(i<5){blue+=a[i].hp;if(a[i].Alive)blueLive++;}
                else {red+=a[i].hp;if(a[i].Alive)redLive++;}
                if(digest){Hash(a[i].pos.x);Hash(a[i].pos.y);Hash(a[i].hp);Hash(target[i]);}
            }
            if(digest){Hash(control); Hash((int)mode); foreach(int q in charge) Hash(q);}
        }
        void Hash(float f) { unchecked {hash=(hash^(uint)BitConverter.SingleToInt32Bits(f))*1099511628211UL;} }
    }
}
