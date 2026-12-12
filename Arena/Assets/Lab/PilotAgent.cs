using System;
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Policies;
using Unity.MLAgents.Sensors;
using UnityEngine;
using V = UnityEngine.Vector2;

namespace Lab
{
    public sealed class PilotAgent:Agent
    {
        [NonSerialized] public TrainingArena arena;
        public int slot, action;
        readonly float[] obs=new float[World.Inputs];
        public override void CollectObservations(VectorSensor sensor)
        {
            arena.w.Observe(slot,arena.z,obs);
            sensor.AddObservation(obs);
        }
        public override void WriteDiscreteActionMask(IDiscreteActionMask mask)
        {
            for(int i=1;i<9;i++) if(!arena.w.Allowed(slot,i)) mask.SetActionEnabled(0,i,false);
        }
        public override void OnActionReceived(ActionBuffers acts){action=acts.DiscreteActions[0];}
    }

    public sealed class TrainingArena
    {
        public World w;
        public Z z;
        readonly System.Random rng;
        readonly PilotAgent[] team=new PilotAgent[5];
        readonly V[] goal=new V[5], old=new V[5];
        readonly float[] hp=new float[5];
        int nextChange;
        public TrainingArena(int stream)
        {
            rng=new System.Random(stream);
            Reset();
            for(int i=0;i<5;i++)
            {
                var go=new GameObject("Pilot-"+i);
                go.SetActive(false);
                var brain=go.AddComponent<BehaviorParameters>();
                brain.BehaviorName="Posture";
                brain.BrainParameters.VectorObservationSize=World.Inputs;
                brain.BrainParameters.ActionSpec=ActionSpec.MakeDiscrete(9);
                team[i]=go.AddComponent<PilotAgent>();
                team[i].arena=this; team[i].slot=i;
                go.SetActive(true);
            }
        }
        void Change(){z=(Z)rng.Next(5);nextChange=w.tick+5*rng.Next(8,21);}
        public void Reset(){w=new World(rng.Next(1,1000000),(Style)rng.Next(4),Setup.Train);Change();}
        public void Request()
        {
            for(int i=0;i<5;i++) if(w.a[i].Alive) team[i].RequestDecision();
        }
        // Training-only shaping potentials. Neither these targets nor scripted red state enter the actor.
        V Goal(int i, V enemies)
        {
            V p=w.a[i].pos, delta=enemies-p;
            int k=w.Pad(p);
            switch(z)
            {
                case Z.Push: return delta.magnitude>2?enemies:p;
                case Z.Retreat: return p-delta.normalized*5;
                case Z.Hold: return k>=0?World.Pads[k]:p;
                case Z.Flank: return World.Clamp(enemies+new V(-1,8));
                default:
                    float angle=(i-2)*1.18f;
                    return World.Clamp(enemies+6f*new V(-Mathf.Cos(angle),Mathf.Sin(angle)));
            }
        }
        public void Step()
        {
            V e=w.Center(5);
            for(int i=0;i<5;i++){goal[i]=Goal(i,e);old[i]=w.a[i].pos;hp[i]=w.a[i].hp;}
            float adv=w.Advantage;
            w.BlueStep(i=>team[i].action);
            w.Advance(false);
            for(int i=0;i<5;i++) if(hp[i]>0)
            {
                V now=w.a[i].pos;
                float before=V.Distance(old[i],goal[i]), after=V.Distance(now,goal[i]);
                float r=(before-after)/(World.Speed*World.Every/World.Hz);
                if(before<.95f) r=after<=before+.01f?.75f:-.65f;
                if(z==Z.Hold && w.Sheltered(now,w.Pad(now))) r+=.20f;
                if(w.emergency[i]) r=0;
                r=.18f*r + .0025f*(w.Advantage-adv) - .003f*(hp[i]-w.a[i].hp);
                if(!w.a[i].Alive) r-=.35f;
                if(w.Done) r+=.8f*w.Outcome;
                team[i].AddReward(r);
                if(!w.a[i].Alive || w.Done) team[i].EndEpisode();
            }
            if(w.Done) Reset();
            else if(w.tick>=nextChange) Change();
        }
    }

    public sealed class Trainer
    {
        readonly TrainingArena[] arenas;
        readonly Academy academy;
        public Trainer(int seed,int count)
        {
            academy=Academy.Instance;
            academy.AutomaticSteppingEnabled=false;
            if(!academy.IsCommunicatorOn) throw new InvalidOperationException("No ML-Agents trainer connected");
            arenas=new TrainingArena[count];
            for(int i=0;i<count;i++) arenas[i]=new TrainingArena(1009*seed+i);
            academy.OnEnvironmentReset+=()=>{foreach(var x in arenas) x.Reset();};
            academy.AgentPreStep+=_=>{foreach(var x in arenas) x.Request();};
        }
        public void Step()
        {
            academy.EnvironmentStep();
            foreach(var x in arenas) x.Step();
        }
    }
}
