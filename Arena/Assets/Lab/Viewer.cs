using UnityEngine;
using UnityEngine.InputSystem;
namespace Lab
{
    public sealed class Viewer:MonoBehaviour
    {
        World w;
        float accumulator;
        Transform[] units=new Transform[10], health=new Transform[10], pads=new Transform[6];
        int seed=1000000; Style style=Style.Balanced;
        bool pause; float speed=1;
        static Vector3 At(Vector2 p,float y)=>new Vector3(p.x,y,p.y);
        Material mat;
        Transform Piece(PrimitiveType shape,Vector3 pos,Vector3 size,Color color)
        {
            var g=GameObject.CreatePrimitive(shape);
            Destroy(g.GetComponent<Collider>());
            g.transform.position=pos;g.transform.localScale=size;
            var r=g.GetComponent<Renderer>();r.sharedMaterial=mat;r.material.color=color;
            return g.transform;
        }
        void Start()
        {
            mat=new Material(Shader.Find("Universal Render Pipeline/Lit"));
            var cam=new GameObject("Arena Camera").AddComponent<Camera>();
            cam.orthographic=true;cam.orthographicSize=Mathf.Max(14,17/cam.aspect);
            cam.transform.position=new Vector3(0,33,-13);cam.transform.LookAt(Vector3.zero);
            cam.clearFlags=CameraClearFlags.SolidColor; cam.backgroundColor=new Color(.025f,.045f,.075f);
            var l=new GameObject("Sun").AddComponent<Light>();l.type=LightType.Directional;l.intensity=2;
            l.transform.rotation=Quaternion.Euler(58,-30,0);
            RenderSettings.ambientMode=UnityEngine.Rendering.AmbientMode.Flat; RenderSettings.ambientLight=Color.gray;
            Piece(PrimitiveType.Cube,Vector3.down*.15f,new Vector3(30,.3f,24),new Color(.11f,.16f,.225f));
            Piece(PrimitiveType.Cylinder,Vector3.zero,new Vector3(8,.025f,8),new Color(.2f,.32f,.37f));
            for(int k=0;k<6;k++) pads[k]=Piece(PrimitiveType.Cylinder,At(World.Pads[k],.05f),new Vector3(3.7f,.08f,3.7f),new Color(.31f,.58f,.56f));
            for(int i=0;i<10;i++)
            {
                Color col=i<5?new Color(.19f,.63f,1):new Color(1,.35f,.19f);
                units[i]=Piece(PrimitiveType.Capsule,Vector3.zero,new Vector3(.85f,.72f,.85f),col);
                health[i]=Piece(PrimitiveType.Cube,Vector3.zero,Vector3.one,Color.white);
            }
            ResetWorld();
        }
        void ResetWorld(){w=new World(seed,style);accumulator=0;pause=false;}
        void Update()
        {
            var kb=Keyboard.current;
            if(kb!=null)
            {
                if(kb.spaceKey.wasPressedThisFrame) pause=!pause;
                if(kb.rKey.wasPressedThisFrame) ResetWorld();
                if(kb.nKey.wasPressedThisFrame){seed++;ResetWorld();}
                if(kb.tabKey.wasPressedThisFrame){style=(Style)(((int)style+1)%4);ResetWorld();}
                if(kb.fKey.wasPressedThisFrame) speed=speed==1?4:1;
            }
            if(!pause && !w.Done) accumulator+=Time.unscaledDeltaTime*speed;
            while(accumulator>=.5f && !w.Done){w.BlueStep(null);w.Advance(true);accumulator-=.5f;}
            for(int i=0;i<10;i++)
            {
                var a=w.a[i];
                units[i].gameObject.SetActive(a.Alive);health[i].gameObject.SetActive(a.Alive);
                units[i].position=At(a.pos,.9f);
                health[i].position=At(a.pos,1.8f)+Vector3.forward*.25f;
                health[i].localScale=new Vector3(a.hp*.012f,.10f,.12f);
            }
            for(int k=0;k<6;k++) pads[k].gameObject.SetActive(w.charge[k]>0);
            string state=w.Done?(w.Outcome>0?"BLUE WIN":w.Outcome==0?"DRAW":"RED WIN"):pause?"PAUSED":$"{speed}x";
            hud=$"B1    {w.blue:0}   /   {w.red:0}    {style}   {w.mode}     {w.tick/10f:0.0} s     {state}     #{seed}";
        }
        string hud="";
        void OnGUI()
        {
            GUI.Box(new Rect(0,0,Screen.width,28),hud);
            GUI.Box(new Rect(0,Screen.height-28,Screen.width,28),"Space   pause      R   replay      N   next seed      Tab   opponent      F   speed");
        }
    }
}
