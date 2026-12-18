using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Lab
{
    public static class StudyBuild
    {
        public static void Windows()
        {
            const string scene="Assets/Scenes/DelayArena.unity";
            if(!File.Exists(scene))throw new FileNotFoundException(scene);
            var build=BuildPipeline.BuildPlayer(new BuildPlayerOptions{
                scenes=new[]{scene}, locationPathName=Path.GetFullPath("../build/study/Study.exe"),
                target=BuildTarget.StandaloneWindows64, options=BuildOptions.None});
            if(build.summary.result!=BuildResult.Succeeded)throw new Exception("study player");
            Debug.Log($"STUDY_BUILD_OK warnings={build.summary.totalWarnings} errors={build.summary.totalErrors}");
        }
    }
}
