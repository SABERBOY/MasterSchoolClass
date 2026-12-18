using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Lab
{
    public static class WallBuild
    {
        public static void Windows()
        {
            const string scene="Assets/Scenes/DelayArena.unity";
            if(!File.Exists(scene))throw new FileNotFoundException(scene);
            string dest=LabEntry.Arg("wall-destination");
            if(!Path.IsPathRooted(dest) || File.Exists(dest))throw new IOException(dest);
            var build=BuildPipeline.BuildPlayer(new BuildPlayerOptions{
                scenes=new[]{scene},locationPathName=dest,
                target=BuildTarget.StandaloneWindows64,options=BuildOptions.None});
            if(build.summary.result!=BuildResult.Succeeded)throw new Exception("wall build failed");
            Debug.Log($"WALL_BUILD_OK warnings={build.summary.totalWarnings} errors={build.summary.totalErrors}");
        }
    }
}
