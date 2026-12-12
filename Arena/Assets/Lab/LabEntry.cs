using System;
using System.Globalization;
using System.IO;
using UnityEngine;

namespace Lab
{
    public sealed class LabEntry:MonoBehaviour
    {
        Trainer trainer;
        NetworkPilot network;
        static readonly string[] args=Environment.GetCommandLineArgs();
        public static string Arg(string name,string other="")
        {
            int i=Array.IndexOf(args,"--"+name);
            return i>=0 && i+1<args.Length?args[i+1]:other;
        }
        public static int Number(string name,int other)=>int.Parse(Arg(name,other.ToString()),CultureInfo.InvariantCulture);
        void Start()
        {
            CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
            Application.runInBackground=true;
            QualitySettings.vSyncCount=0;
            Application.targetFrameRate=-1;
            try
            {
                if(Arg("mlagents-port")!="") trainer=new Trainer(Number("lab-seed",17),Number("areas",24));
                else if(Arg("job")=="online") network=new NetworkPilot();
                else if(Arg("out")!=""){Experiment.Run();Application.Quit(0);}
                else gameObject.AddComponent<Viewer>();
            }
            catch(Exception ex){Debug.LogException(ex);Application.Quit(1);enabled=false;}
        }
        void Update()
        {
            if(network!=null)
            {
                try{if(network.Pump()){enabled=false;Application.Quit(0);}}
                catch(Exception ex){Debug.LogException(ex);network.Dispose();enabled=false;Application.Quit(3);}
                return;
            }
            if(trainer==null) return;
            try{for(int i=0;i<4;i++) trainer.Step();}
            catch(Exception ex){Debug.LogException(ex);Application.Quit(2);enabled=false;}
        }
    }
}
