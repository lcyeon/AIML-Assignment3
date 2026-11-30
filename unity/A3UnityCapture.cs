// Assignment 3 - Unity capture helper (does not modify the provided Unity scripts, only drives them).
// Menu: A3 > Capture in Play Mode
// Enters Play Mode and uses the provided playback loop (BlazeDataExtraction.Feed in FixedUpdate, with the provided
// CSV loader incl. its +-2 frame moving average). For each CSV in Assets/Data/A3_csv it jumps to the frames used for
// Viser, lets one frame play, renders the Main Camera to UnityProject/A3_unity_capture/*.png, then leaves Play Mode.
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEngine;

[InitializeOnLoad]
public static class A3UnityCapture
{
    const string RUN = "A3_capture_running";
    const string VIDEO = "A3_capture_video";      // true: render every frame of a 10 s window (300 frames) for a video
    static List<string> files;
    static int clip = -1, target = 0, waitTicks = 0;
    static string phase = "";
    static BlazeDataExtraction bde;

    static A3UnityCapture() { EditorApplication.update += Tick; }

    [MenuItem("A3/Capture in Play Mode")]
    static void StartCapture()
    {
        SessionState.SetBool(VIDEO, false);
        SessionState.SetBool(RUN, true);
        if (!EditorApplication.isPlaying) EditorApplication.isPlaying = true;
    }

    [MenuItem("A3/Capture 10 s video frames")]
    static void StartVideo()
    {
        SessionState.SetBool(VIDEO, true);
        SessionState.SetBool(RUN, true);
        if (!EditorApplication.isPlaying) EditorApplication.isPlaying = true;
    }

    static int[] Frames(string name)
    {
        if (!SessionState.GetBool(VIDEO, false)) return name.Contains("404") ? new[] { 93, 365 } : new[] { 1493, 1625 };
        int start = name.Contains("404") ? 2 : 1400, n = 300;              // 10 s at 30 fps
        var f = new int[n]; for (int i = 0; i < n; i++) f[i] = start + i; return f;
    }

    static void Begin(int i)
    {
        clip = i; target = 0; phase = "import";
        bde._BlazeMotionData.selectedData = i;
        bde.Frame = bde.StartFrame;          // Feed() imports the selected CSV when Frame == StartFrame
        bde.b_play = true;
    }

    static void Tick()
    {
        if (!SessionState.GetBool(RUN, false) || !EditorApplication.isPlaying) return;
        if (bde == null)
        {
            bde = Object.FindFirstObjectByType<BlazeDataExtraction>();
            if (bde == null || bde._BlazeMotionData == null) return;
            files = new List<string>(Directory.GetFiles(Path.Combine(Application.dataPath, "Data/A3_csv"), "*.csv"));
            files.Sort();
            typeof(BlazePoseDataFile).GetField("csvFileNameList", BindingFlags.NonPublic | BindingFlags.Instance).SetValue(bde._BlazeMotionData, files);
            var skel = ScriptableObject.CreateInstance<BlazePoseSkeletonBuilder>();     // same as the "reset & play animation" button
            var anim = bde.Character.GetComponentInChildren<Animator>();
            if (anim != null && anim.isHuman) skel.BuildHumanoidMapping(bde.Character, anim); else skel.BuildMapping(bde.Character);
            bde.skel_build_bp = skel;
            Directory.CreateDirectory(OutDir());
            Begin(0);
            return;
        }
        string name = Path.GetFileNameWithoutExtension(files[clip]);
        int[] fr = Frames(name);
        if (phase == "import")
        {
            if (bde.Frame > bde.StartFrame)          // CSV imported and first frame played
            {
                bde.Frame = fr[target]; phase = "play"; waitTicks = 0;
            }
            return;
        }
        if (phase == "play" && bde.Frame > fr[target])
        {
            bde.b_play = false;                     // stop advancing; let Update/LateUpdate of the other components run
            if (++waitTicks < 3) return;
            string sub = SessionState.GetBool(VIDEO, false) ? Path.Combine(OutDir(), "video", name) : OutDir();
            Directory.CreateDirectory(sub);
            Render(Camera.main, Path.Combine(sub, $"{name}_f{fr[target]:D4}.png"));
            target++;
            if (target < fr.Length) { bde.Frame = fr[target]; bde.b_play = true; waitTicks = 0; return; }
            if (clip + 1 < files.Count) { Begin(clip + 1); return; }
            Debug.Log($"[A3] play-mode capture done: {OutDir()}");
            SessionState.SetBool(RUN, false);
            bde = null;
            EditorApplication.isPlaying = false;
        }
    }

    static string OutDir() => Path.GetFullPath(Path.Combine(Application.dataPath, "../A3_unity_capture"));

    static void Render(Camera cam, string path)
    {
        const int W = 960, H = 720;
        var rt = new RenderTexture(W, H, 24);
        cam.targetTexture = rt;
        cam.Render();
        RenderTexture.active = rt;
        var tex = new Texture2D(W, H, TextureFormat.RGB24, false);
        tex.ReadPixels(new Rect(0, 0, W, H), 0, 0);
        tex.Apply();
        cam.targetTexture = null;
        RenderTexture.active = null;
        File.WriteAllBytes(path, tex.EncodeToPNG());
        Object.DestroyImmediate(rt);
        Object.DestroyImmediate(tex);
        if (!SessionState.GetBool(VIDEO, false)) Debug.Log($"[A3] saved {path}");
    }
}
