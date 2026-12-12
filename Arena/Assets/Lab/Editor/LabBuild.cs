using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Lab
{
    public static class LabBuild
    {
        [MenuItem("Lab/Build Windows Player")]
        public static void Windows()
        {
            const string scene="Assets/Scenes/DelayArena.unity";
            if(!File.Exists(scene))
            {
                var s=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
                var root=new GameObject("Experiment");
                root.AddComponent<LabEntry>();
                if(!EditorSceneManager.SaveScene(s,scene)) throw new IOException(scene);
            }
            EditorBuildSettings.scenes=new[]{new EditorBuildSettingsScene(scene,true)};
            const string materialPath="Assets/Resources/LabSurface.mat";
            if(!File.Exists(materialPath))
            {
                if(!AssetDatabase.IsValidFolder("Assets/Resources"))AssetDatabase.CreateFolder("Assets","Resources");
                var material=new Material(Shader.Find("Universal Render Pipeline/Lit"));
                material.SetFloat("_Smoothness",.23f);
                AssetDatabase.CreateAsset(material,materialPath);
            }
            PlayerSettings.runInBackground=true;
            PlayerSettings.companyName="LocalResearch";
            PlayerSettings.productName="Delay Arena";
            PlayerSettings.fullScreenMode=FullScreenMode.Windowed;
            PlayerSettings.defaultScreenWidth=1280;PlayerSettings.defaultScreenHeight=800;
            AssetDatabase.SaveAssets();
            var build=BuildPipeline.BuildPlayer(new BuildPlayerOptions{
                scenes=new[]{scene}, locationPathName=Path.GetFullPath(System.Environment.GetEnvironmentVariable("LAB_DIAGNOSTIC")=="1" ? "../build/diagnostic/Probe.exe" : "../build/Arena.exe"),
                target=BuildTarget.StandaloneWindows64, options=BuildOptions.None});
            if(build.summary.result!=BuildResult.Succeeded) throw new System.Exception("Windows player build failed");
            Debug.Log($"LAB_BUILD_OK warnings={build.summary.totalWarnings} errors={build.summary.totalErrors}");
        }
    }
}
