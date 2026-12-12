using UnityEditor;
using UnityEditor.PackageManager;
using UnityEditor.PackageManager.Requests;
using UnityEngine;
public static class InstallML {
    static AddAndRemoveRequest req;
    static double deadline;
    public static void Run(){
        req=Client.AddAndRemove(new[]{"com.unity.ml-agents@4.0.3"},new string[0]);
        deadline = EditorApplication.timeSinceStartup + 600;
        EditorApplication.update += Poll;
    }
    static void Poll(){
        if (!req.IsCompleted && EditorApplication.timeSinceStartup<deadline) return;
        EditorApplication.update -= Poll;
        var ok=req.IsCompleted && req.Status==StatusCode.Success;
        Debug.Log("ML-Agents install: "+ok+" "+req.Error?.message);
        EditorApplication.Exit(ok?0:1);
    }
}
