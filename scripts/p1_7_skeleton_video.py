"""
Assignment 3 - skeleton comparison video: raw | provided method (height only) | modified p1_2 (ours).
No extra smoothing (unlike the Unity loader), so jitter and glitches are visible. Wrist trails = last 12 frames.
song highlight (real speed):
  python scripts/p1_7_skeleton_video.py --clip k404 --start 0 --frames 300 --out report/skeleton_404.mp4                       # 0-10 s
  python scripts/p1_7_skeleton_video.py --clip addicted --start 660 --frames 300 --step 2 --src_fps 60 --out report/skeleton_addicted.mp4   # 11-21 s (60 fps video) [--out report/skeleton_404.mp4]
"""
import os, sys, argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import imageio.v2 as imageio
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from p1_2_post_processing import load_raw_keypoints, load_frame_ids, create_height_corrected_target, create_refined_target

E = [(11,12),(11,13),(13,15),(12,14),(14,16),(11,23),(12,24),(23,24),(23,25),(25,27),(24,26),(26,28),(27,29),(29,31),(27,31),(28,30),(30,32),(28,32)]
ap = argparse.ArgumentParser()
ap.add_argument("--clip", default="k404"); ap.add_argument("--start", type=int, default=0); ap.add_argument("--frames", type=int, default=300)
ap.add_argument("--step", type=int, default=1)      # 2 for the 60 fps Addicted video -> real speed at 30 fps
ap.add_argument("--src_fps", type=float, default=30)
ap.add_argument("--out", default=os.path.join(ROOT, "report", "skeleton_404.mp4"))
a = ap.parse_args()
path = os.path.join(ROOT, "data", "raw_keypoints", f"{a.clip}.npz")
ref = create_refined_target(load_raw_keypoints(path), load_frame_ids(path))
raw = ref["filled"]                                   # raw with the missing frames filled (so all three share frame numbers)
seqs = [("raw (extracted)", raw, "#E07B39"), ("provided (height only)", create_height_corrected_target(raw), "#9AA5B1"),
        ("modified p1_2 (ours)", ref["corrected"], "#006CB8")]
ys = np.concatenate([s[1][a.start:a.start + a.frames * a.step, :, 1] for s in seqs])
fig, axes = plt.subplots(1, 3, figsize=(12, 5), dpi=100)
w = imageio.get_writer(a.out, fps=30, codec="libx264", quality=7, macro_block_size=8,
                       ffmpeg_params=["-profile:v", "main", "-movflags", "+faststart"])
for t in range(a.start, a.start + a.frames * a.step, a.step):
    for ax, (name, s, col) in zip(axes, seqs):
        ax.clear(); P = s[t]
        ax.axhline(0, color="#bbb", lw=1)
        for i, j in E:
            ax.plot([P[i, 0], P[j, 0]], [P[i, 1], P[j, 1]], color=col, lw=2.5)
        for j, c in ((15, "red"), (16, "blue")):
            tr = s[max(a.start, t - 12 * a.step):t + 1:a.step, j]
            ax.plot(tr[:, 0], tr[:, 1], color=c, lw=1, alpha=.6); ax.scatter(P[j, 0], P[j, 1], s=25, color=c, zorder=5)
        ax.set_xlim(-1.0, 1.0); ax.set_ylim(ys.min() - .1, ys.max() + .1); ax.set_aspect("equal")
        ax.set_xticks([]); ax.set_yticks([]); ax.set_title(name, fontsize=12, color=col)
    fig.suptitle(f"{a.clip.replace('k404', '404').replace('addicted', 'Addicted')} song highlight   {t / a.src_fps:4.1f} s (frame {t})   grey = floor y=0, red/blue = wrist trails", fontsize=11)
    fig.canvas.draw(); w.append_data(np.asarray(fig.canvas.buffer_rgba())[:, :, :3])
w.close(); print("saved", a.out)
