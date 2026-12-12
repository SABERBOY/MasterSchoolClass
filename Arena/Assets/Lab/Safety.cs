using UnityEngine;
namespace Lab
{
    // Reactive selector, evaluated anew every 0.5 s. Only the emergency latch has memory.
    public static partial class Safety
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
    }
}
