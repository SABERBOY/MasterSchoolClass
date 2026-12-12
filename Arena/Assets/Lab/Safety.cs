using UnityEngine;
namespace Lab
{
    // Reactive selector, evaluated anew every 0.5 s. Only the emergency latch has memory.
    public static class Safety
    {
        public static bool Urgent(bool alive,float hp,float nearest,bool latched)
            => alive && hp<=18 && nearest<(latched?9f:6.5f);

        public static int Escape(World w,int i,int j)
        {
            var p=w.a[i].pos;
            float best=-1; int action=0;
            for(int m=0;m<9;m++) if(w.Allowed(i,m))
            {
                var pos=World.Clamp(p+World.Moves[m]*(World.Speed*World.Every/World.Hz));
                float score=(pos-w.a[j].pos).sqrMagnitude;
                if(score>best){best=score; action=m;}
            }
            return action;
        }

        public static int Reference(World w,int i,int j)
        {
            var me=w.a[i]; var p=me.pos;
            var d=w.a[j].pos-p;
            int k=w.Pad(p);
            if(w.Sheltered(p,k) && d.magnitude<9.5f) return 0;
            if(k>=0 && (World.Pads[k]-p).magnitude<4.2f && (World.Pads[k]-w.a[j].pos).magnitude<9)
                return World.Quantize(World.Pads[k]-p);
            if(d.magnitude>7.5f) return World.Quantize(d);
            if(me.hp<45 && d.magnitude<4) return World.Quantize(-d);
            return 0;
        }
    }
}
