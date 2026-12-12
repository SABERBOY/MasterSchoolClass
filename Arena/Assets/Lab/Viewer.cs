using System;
using System.IO;
using UnityEngine;
using UnityEngine.InputSystem;
using static Lab.LabEntry;
namespace Lab
{
    // Optional render-only view. Evaluation never enters this component.
    public sealed class Viewer:MonoBehaviour
    {
        World w;
        float accumulator;
        readonly Transform[] units=new Transform[10], health=new Transform[10], pads=new Transform[6];
        readonly Actor[] actors=new Actor[3];
        readonly int[] seeds={17,43,97};
        readonly Color blue=new Color(.18f,.78f,1), red=new Color(1,.43f,.25f);
        int seed=1000000, slot, group=1, capacity=16;
        Style style=Style.Balanced;
        bool pause, matched;
        float speed=1;
        string capture,notice="";
        int phase=0;
        Camera cam;
        Material mat;
        RenderTexture target;
        Z z;
        static Vector3 At(Vector2 p,float y)=>new Vector3(p.x,y,p.y);

        Transform Piece(PrimitiveType shape,Vector3 pos,Vector3 size,Color color)
        {
            var g=GameObject.CreatePrimitive(shape);
            Destroy(g.GetComponent<Collider>());
            g.transform.position=pos;g.transform.localScale=size;
            var r=g.GetComponent<Renderer>();r.sharedMaterial=mat;r.material.color=color;
            r.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            return g.transform;
        }
        void Start()
        {
            Application.targetFrameRate=60;
            mat=Resources.Load<Material>("LabSurface");
            if(!mat) mat=new Material(Shader.Find("Universal Render Pipeline/Lit"));
            cam=new GameObject("Arena Camera").AddComponent<Camera>();
            cam.orthographic=true;
            cam.transform.position=new Vector3(0,33,-15);cam.transform.LookAt(Vector3.zero);
            cam.clearFlags=CameraClearFlags.SolidColor;cam.backgroundColor=new Color(.024f,.049f,.087f);
            var l=new GameObject("Sun").AddComponent<Light>();l.type=LightType.Directional;l.intensity=1.7f;
            l.transform.rotation=Quaternion.Euler(58,-30,0);
            RenderSettings.ambientMode=UnityEngine.Rendering.AmbientMode.Flat;RenderSettings.ambientLight=Color.gray;
            Piece(PrimitiveType.Cube,Vector3.down*.15f,new Vector3(30,.3f,24),new Color(.105f,.17f,.235f));
            for(int i=-15;i<=15;i+=3)
                Piece(PrimitiveType.Cube,new Vector3(i,.006f,0),new Vector3(.026f,.012f,24),new Color(.2f,.29f,.37f));
            for(int i=-12;i<=12;i+=3)
                Piece(PrimitiveType.Cube,new Vector3(0,.006f,i),new Vector3(30,.012f,.026f),new Color(.2f,.29f,.37f));
            Piece(PrimitiveType.Cylinder,Vector3.zero,new Vector3(8,.03f,8),new Color(.2f,.33f,.39f));
            Piece(PrimitiveType.Cylinder,Vector3.zero,new Vector3(7.8f,.039f,7.8f),new Color(.14f,.227f,.29f));
            for(int k=0;k<6;k++)
            {
                Piece(PrimitiveType.Cylinder,At(World.Pads[k],.025f),new Vector3(3.7f,.032f,3.7f),new Color(.17f,.29f,.32f));
                pads[k]=Piece(PrimitiveType.Cylinder,At(World.Pads[k],.05f),new Vector3(3.58f,.05f,3.58f),new Color(.19f,.51f,.48f));
            }
            for(int i=0;i<10;i++)
            {
                Color col=i<5?blue:red;
                units[i]=Piece(i<5?PrimitiveType.Capsule:PrimitiveType.Cube,Vector3.zero,new Vector3(.88f,i<5?.71f:1.14f,.88f),col);
                health[i]=Piece(PrimitiveType.Cube,Vector3.zero,Vector3.one,Color.white);
            }
            LoadModels();
            group=Mathf.Clamp(Number("group",1),1,3);
            slot=Mathf.Clamp(Number("model-index",0),0,2);
            style=(Style)Mathf.Clamp(Number("style",2),0,3);
            capacity=Number("capacity",16)==4?4:16;
            seed=Mathf.Clamp(Number("start",1000000),1000000,1099999);
            matched=Arg("wire")=="shared";
            capture=Arg("capture-file");
            ResetWorld();
            if(capture!="")
            {
                if(Application.isBatchMode || Number("offscreen",0)==1)
                {
                    target=new RenderTexture(1280,800,24,RenderTextureFormat.ARGB32);
                    target.Create();cam.targetTexture=target;
                }
                while(!w.Done && w.tick<Number("capture-tick",45))Step();
                pause=true;
            }
        }
        void LoadModels()
        {
            for(int i=0;i<seeds.Length;i++)
            {
                var folder=Directory.GetParent(Application.dataPath);
                for(int level=0;level<3 && folder!=null;level++,folder=folder.Parent)
                {
                    string p=Path.Combine(folder.FullName,"results",$"ppo{seeds[i]}","policy.bin");
                    if(!File.Exists(p) || !File.Exists(p+".check"))continue;
                    var a=new Actor(p);a.Check(p+".check");
                    if(a.seed!=seeds[i])throw new InvalidDataException("checkpoint id");
                    actors[i]=a;break;
                }
            }
        }
        void ResetWorld()
        {
            notice="";
            if(group>1 && actors[slot]==null){group=1;notice="   /   No checkpoint found. Showing B1.";}
            w=new World(seed,style,Setup.Match,capacity);accumulator=0;pause=false;z=Z.Push;
        }
        void Step()
        {
            if(group==1)w.BlueStep(null);
            else
            {
                if(group==3)
                {
                    if(matched)
                    {
                        var v=new View(w);
                        z=View.Rule(View.CommonPrecision(v.ToQuery("rule",1,z,v,true)));
                    }
                    else z=Experiment.Rule(w);
                }
                w.BlueStep(i=>actors[slot].Pick(w,i,z));
            }
            w.Advance(true);
        }
        void Update()
        {
            cam.orthographicSize=Mathf.Max(15.7f,17/cam.aspect);
            var kb=Keyboard.current;
            if(kb!=null && capture=="")
            {
                if(kb.escapeKey.wasPressedThisFrame) Application.Quit();
                if(kb.spaceKey.wasPressedThisFrame)pause=!pause;
                if(kb.rKey.wasPressedThisFrame)ResetWorld();
                if(kb.nKey.wasPressedThisFrame){seed=seed<1099999?seed+1:1000000;ResetWorld();}
                if(kb.tabKey.wasPressedThisFrame){style=(Style)(((int)style+1)%4);ResetWorld();}
                if(kb.fKey.wasPressedThisFrame)speed=speed==1?4:1;
                if(kb.cKey.wasPressedThisFrame){capacity=capacity==16?4:16;ResetWorld();}
                if(kb.qKey.wasPressedThisFrame){slot=(slot+1)%3;ResetWorld();}
                if(kb.pKey.wasPressedThisFrame){matched=!matched;ResetWorld();}
                for(int i=0;i<3;i++)if(kb[(Key)((int)Key.Digit1+i)].wasPressedThisFrame){group=i+1;ResetWorld();}
                if(kb.rightArrowKey.wasPressedThisFrame && !w.Done){pause=true;Step();accumulator=0;}
            }
            if(!pause && !w.Done)accumulator+=Time.unscaledDeltaTime*speed;
            while(accumulator>=.5f && !w.Done){Step();accumulator-=.5f;}
            for(int i=0;i<10;i++)
            {
                var a=w.a[i];
                units[i].gameObject.SetActive(a.Alive);health[i].gameObject.SetActive(a.Alive);
                units[i].position=At(a.pos,.85f);health[i].position=At(a.pos,1.75f)+Vector3.forward*.36f;
                health[i].localScale=new Vector3(a.hp*.012f,.11f,.085f);
            }
            for(int k=0;k<6;k++)pads[k].gameObject.SetActive(w.charge[k]>0);
            if(capture!="" && (target!=null || (Time.realtimeSinceStartup>3f && UnityEngine.Rendering.SplashScreen.isFinished)) && ++phase==15)
            {
                Debug.Log($"VIEWER B{group} {w.tick} {w.hash:x16} {cam.pixelWidth}x{cam.pixelHeight}");
                if(!target)ScreenCapture.CaptureScreenshot(capture);
                else
                {
                    var old=RenderTexture.active;
                    // A hidden Windows player may omit presentation. Render explicitly into
                    // an offscreen target even when there is no swap chain to present to.
                    cam.Render();
                    RenderTexture.active=target;
                    var frame=new Texture2D(target.width,target.height,TextureFormat.RGB24,false);
                    frame.ReadPixels(new Rect(0,0,target.width,target.height),0,0);
                    frame.Apply();
                    var pixels=frame.GetPixels32();
                    int lit=0;
                    for(int i=0;i<pixels.Length;i+=23)
                        if(pixels[i].r>60 || pixels[i].g>60 || pixels[i].b>60) lit++;
                    Debug.Log($"VIEWER_RENDER samples={lit} material={mat.shader.name} pipeline={UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline}");
                    File.WriteAllBytes(capture,frame.EncodeToPNG());
                    RenderTexture.active=old;
                    Destroy(frame);
                    if(lit<100){Debug.LogError("Scene capture has no visible surfaces");Application.Quit(5);enabled=false;return;}
                }
            }
            if(capture!="" && phase>=24 && File.Exists(capture))Application.Quit(0);
            else if(capture!="" && (phase>300 || Time.realtimeSinceStartup>30f))Application.Quit(4);
        }
        GUIStyle label;
        void Text(string value,float x,float y,float wide,int size,Color color,TextAnchor align=TextAnchor.MiddleCenter)
        {
            label.fontSize=size;label.normal.textColor=color;label.alignment=align;
            GUI.Label(new Rect(x,y,wide,32),value,label);
        }
        void OnGUI()
        {
            if(w==null)return;
            label??=new GUIStyle(GUI.skin.label);
            float width=Screen.width;
            int size=Mathf.Clamp(Mathf.RoundToInt(width/66),12,21);
            var dim=new Color(.66f,.76f,.815f);
            string state=w.Done?(w.Outcome>0?"BLUE WIN":w.Outcome==0?"DRAW":"RED WIN"):pause?"PAUSED":$"{speed}x";
            string policy=group==1?"BT":$"{z}   /   {seeds[slot]}";
            Text($"B{group}   {policy}     {w.blue:0.0} HP",0,10,width*.36f,size,blue);
            Text($"{w.tick/10f:0.0} s     {state}     {w.control:+0.0;-0.0;0} pts",width*.3f,10,width*.40f,size,Color.white);
            Text($"{w.red:0.0} HP    {style}   /   {w.mode}",width*.64f,10,width*.36f,size,red);
            Text($"Scene {seed}     /     Pad capacity {capacity}     /     B3 {(matched?"shared precision":"native precision")}     /     Switches {w.switches}"+notice,0,39,width,Math.Max(11,size-4),dim);
            if(width>=800)
            for(int i=0;i<6;i++)
            {
                var p=cam.WorldToScreenPoint(At(World.Pads[i],.15f)-Vector3.forward*1.32f);
                Text(w.charge[i].ToString(),p.x-24,Screen.height-p.y-16,48,Math.Max(11,size-6),Color.white);
            }
            Text("1 / 2 / 3   controller      Q   model      Tab   opponent      N   scene      C   capacity      P   precision",0,Screen.height-69,width,Mathf.Clamp((int)(width/64),10,16),dim);
            Text("Space   pause      Right   one step      R   restart      F   speed      Esc   exit",0,Screen.height-40,width,Mathf.Clamp((int)(width/64),10,16),Color.white);
        }
    }
}
