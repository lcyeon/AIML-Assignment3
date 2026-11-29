"""
Assignment 3 - 3D Motion Data Post-Processing
------------------------------------------------
raw BlazePose world landmarks (p1_create_raw_keypoints.py)
    -> problem identification (metrics)
    -> provided post-processing (height correction, p1_2_post_processing.py)
    -> bonus post-processing (gap interpolation + outlier removal + Gaussian smoothing)
    -> before / after comparison (table + figures)

usage:  python p1_3_post_processing_bonus.py <raw_keypoints.npz> [more.npz ...] [--out OUT_DIR] [--fps 30]
"""
import os
import sys
import json
import argparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ----------------------------------------------------------------------------
# BlazePose landmark ids
# ----------------------------------------------------------------------------
L_SHOULDER, R_SHOULDER = 11, 12
L_ELBOW, R_ELBOW = 13, 14
L_WRIST, R_WRIST = 15, 16
L_HIP, R_HIP = 23, 24
L_KNEE, R_KNEE = 25, 26
L_ANKLE, R_ANKLE = 27, 28
L_FOOT, R_FOOT = 31, 32
BONES = {"L thigh": (L_HIP, L_KNEE), "R thigh": (R_HIP, R_KNEE),
         "L shin": (L_KNEE, L_ANKLE), "R shin": (R_KNEE, R_ANKLE),
         "L upper arm": (L_SHOULDER, L_ELBOW), "R upper arm": (R_SHOULDER, R_ELBOW),
         "L forearm": (L_ELBOW, L_WRIST), "R forearm": (R_ELBOW, R_WRIST)}
SKELETON = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24),
            (23, 25), (25, 27), (27, 29), (29, 31), (27, 31), (24, 26), (26, 28), (28, 30),
            (30, 32), (28, 32)]


# ----------------------------------------------------------------------------
# 1) loading  (same layout as p1_2_post_processing.load_raw_keypoints, but we also keep frame ids / visibility)
# ----------------------------------------------------------------------------
def load_raw_keypoints(npz_path):
    data = np.load(npz_path, allow_pickle=True)["data"]
    df = pd.DataFrame(data, columns=["frame", "landmark", "x", "y", "z", "visibility"])
    frame_ids, pts, vis = [], [], []
    for f, g in df.groupby("frame"):
        g = g.sort_values("landmark")
        frame_ids.append(int(f))
        pts.append(g[["x", "y", "z"]].values)
        vis.append(g["visibility"].values)
    return np.array(pts), np.array(vis), np.array(frame_ids)      # (T,33,3), (T,33), (T,)


# ----------------------------------------------------------------------------
# 2) provided method (copied from p1_2_post_processing.py): per-frame height correction
# ----------------------------------------------------------------------------
def create_height_corrected_target(raw_seq, return_clamp_ratio=False):
    seq = raw_seq.copy()
    foot_y = np.minimum(seq[:, L_FOOT, 1], seq[:, R_FOOT, 1])
    seq[:, :, 1] -= foot_y[:, None]
    clamped = (seq[:, :, 1] < 0).mean()
    seq[:, :, 1] = np.maximum(seq[:, :, 1], 0)
    return (seq, clamped) if return_clamp_ratio else seq


# ----------------------------------------------------------------------------
# 3) bonus methods
# ----------------------------------------------------------------------------
def fill_missing_frames(pts, frame_ids):
    """Frames where BlazePose found no person are absent from the npz. Re-create the full 0..N-1 time axis
    and fill the gaps by linear interpolation (keeps the 30 fps timing)."""
    full = np.arange(frame_ids.min(), frame_ids.max() + 1)
    out = np.empty((len(full), 33, 3))
    for j in range(33):
        for c in range(3):
            out[:, j, c] = np.interp(full, frame_ids, pts[:, j, c])
    return out, full


def remove_outliers(seq, kernel=9, thresh=0.15):
    """Tracking glitches (e.g. left/right limb swaps) make a joint jump >0.5 m, often for several frames.
    Compare each joint with its temporal median (kernel frames); if it is farther than `thresh` metres,
    treat it as an outlier and re-create it by linear interpolation over time.
    median = the middle value of the 9 sorted frames, so a few wrong frames do not move it.
    kernel 9 / 15 cm chosen in p1_6_experiments.py (experiment B, synthetic glitches): a 5-frame median (first version)
    misses 3-frame glitches, because 3 of the 5 frames are wrong and the median itself becomes wrong."""
    from scipy.signal import medfilt
    out = seq.copy()
    med = np.stack([[medfilt(seq[:, j, c], kernel) for c in range(3)] for j in range(33)], axis=0)   # (33,3,T)
    med = np.transpose(med, (2, 0, 1))                                                               # (T,33,3)
    bad = np.linalg.norm(seq - med, axis=2) > thresh                                                 # (T,33)
    t = np.arange(len(seq))
    for j in range(33):
        if bad[:, j].any() and (~bad[:, j]).sum() > 2:
            for c in range(3):
                out[bad[:, j], j, c] = np.interp(t[bad[:, j]], t[~bad[:, j]], seq[~bad[:, j], j, c])
    return out, float(bad.mean())


def gaussian_kernel(size):
    """1D Gaussian kernel over time (like the 3x3 filters of week 6, but 1D): weight exp(-k^2 / 2 sigma^2), sum = 1.
    sigma = (size - 1) / 4, so the kernel covers +-2 sigma. size 7 -> sigma 1.5 frames."""
    k = np.arange(size) - size // 2
    sigma = (size - 1) / 4
    w = np.exp(-k ** 2 / (2 * sigma ** 2))
    return w / w.sum()


def smooth_kernel(seq, kernel):
    """slide the kernel along time: out[t] = sum_k w[k] * seq[t + k]  (edges: repeat the first / last frame)"""
    r = len(kernel) // 2
    pad = np.concatenate([np.repeat(seq[:1], r, axis=0), seq, np.repeat(seq[-1:], r, axis=0)], axis=0)
    return sum(w * pad[i:i + len(seq)] for i, w in enumerate(kernel))


def smooth_gaussian(seq, size=7):
    """size 7 frames (0.23 s at 30 fps) chosen in p1_6_experiments.py (experiment C)"""
    return smooth_kernel(seq, gaussian_kernel(size))


def full_pipeline(pts, frame_ids, size=7):
    """interpolate gaps -> remove outliers -> Gaussian smoothing -> height correction (provided). Returns every stage."""
    filled, _ = fill_missing_frames(pts, frame_ids)
    cleaned, outlier_ratio = remove_outliers(filled)
    smooth = smooth_gaussian(cleaned, size)
    corrected = create_height_corrected_target(smooth)
    return {"filled": filled, "cleaned": cleaned, "smooth": smooth, "corrected": corrected,
            "outlier_ratio": outlier_ratio}


# ----------------------------------------------------------------------------
# 4) metrics
# ----------------------------------------------------------------------------
def jitter(seq):
    """mean || x[t+1] - 2 x[t] + x[t-1] ||  over all joints (mm / frame^2). high = noisy."""
    acc = np.linalg.norm(seq[2:] - 2 * seq[1:-1] + seq[:-2], axis=2)
    return float(acc.mean() * 1000)


def bone_cv(seq):
    cvs = []
    for a, b in BONES.values():
        length = np.linalg.norm(seq[:, a] - seq[:, b], axis=1)
        cvs.append(length.std() / length.mean() * 100)
    return float(np.mean(cvs))


def spike_ratio(seq, thresh=0.3):
    """fraction of joint-frames that move more than `thresh` metres between two frames (~9 m/s at 30 fps:
    physically implausible for a slow dance tutorial -> tracking glitch)."""
    return float((np.linalg.norm(np.diff(seq, axis=0), axis=2) > thresh).mean() * 100)


def foot_height(seq):
    return np.minimum(seq[:, L_FOOT, 1], seq[:, R_FOOT, 1])


def pelvis_height(seq):
    return (seq[:, L_HIP, 1] + seq[:, R_HIP, 1]) / 2


def metrics(seq):
    fh, ph = foot_height(seq), pelvis_height(seq)
    return {"frames": int(len(seq)),
            "jitter_mm_per_frame2": round(jitter(seq), 2),
            "spike_percent": round(spike_ratio(seq), 2),
            "bone_length_cv_percent": round(bone_cv(seq), 2),
            "lowest_foot_mean_m": round(float(fh.mean()), 3),
            "lowest_foot_std_m": round(float(fh.std()), 3),
            "pelvis_height_mean_m": round(float(ph.mean()), 3),
            "pelvis_height_std_m": round(float(ph.std()), 3)}


# ----------------------------------------------------------------------------
# 5) figures
# ----------------------------------------------------------------------------
def draw_skeleton(ax, frame, color, label=None, view="side"):
    """side view: horizontal = z (depth), vertical = y; front view: horizontal = x."""
    h = 0 if view == "front" else 2
    for a, b in SKELETON:
        ax.plot([frame[a, h], frame[b, h]], [frame[a, 1], frame[b, 1]], "-", color=color, lw=2)
    ax.scatter(frame[:, h], frame[:, 1], s=8, color=color, zorder=3, label=label)


def make_figures(name, raw, st, vis, frame_ids, out_dir, fps):
    filled, smooth, corrected = st["filled"], st["smooth"], st["corrected"]
    os.makedirs(out_dir, exist_ok=True)
    blue, gray, green, red = "#006CB8", "#8a8f98", "#49A09A", "#c0392b"
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    # (a) skeleton before / after (front view, one frame)
    t = len(raw) // 2
    fig, ax = plt.subplots(1, 3, figsize=(9, 4), dpi=200, sharey=True)
    draw_skeleton(ax[0], raw[t], gray)
    ax[0].set_title("Raw (pelvis at origin)")
    draw_skeleton(ax[1], create_height_corrected_target(raw)[t], blue)
    ax[1].set_title("Provided: height correction")
    draw_skeleton(ax[2], corrected[min(t, len(corrected) - 1)], green)
    ax[2].set_title("Interp + smoothing + height")
    for a in ax:
        a.axhline(0, color="k", lw=0.8, ls="--")
        a.set_aspect("equal")
        a.set_xlabel("z (m)")
    ax[0].set_ylabel("y (m)")
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, f"{name}_skeleton_compare.png"))
    plt.close()

    # (b) lowest foot height vs time
    t_raw = frame_ids / fps
    t_full = np.arange(len(filled)) / fps + frame_ids.min() / fps
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.2), dpi=200)
    ax[0].plot(t_raw, foot_height(raw), color=gray, lw=1, label="raw")
    ax[0].plot(t_full, foot_height(corrected), color=green, lw=1.2, label="after")
    ax[0].axhline(0, color="k", lw=0.8, ls="--")
    ax[0].set_xlabel("time (s)")
    ax[0].set_ylabel("lowest foot y (m)")
    ax[0].set_title("Ground contact")
    ax[0].legend(frameon=False, fontsize=8)
    # (c) right wrist y before / after smoothing (zoom 3 s)
    j = R_WRIST
    spikes = (np.linalg.norm(np.diff(filled, axis=0), axis=2)[:, 15:23] > 0.3).sum(1)
    w = int(3 * fps)
    z0 = int(np.argmax(np.convolve(spikes, np.ones(w), mode="valid")))
    z1 = min(z0 + w, len(filled))
    ax[1].plot(t_full[z0:z1], filled[z0:z1, j, 1], color=gray, lw=1, label="raw (interpolated)")
    ax[1].plot(t_full[z0:z1], smooth[z0:z1, j, 1], color=blue, lw=1.6, label="outlier removal + Gaussian")
    ax[1].set_xlabel("time (s)")
    ax[1].set_ylabel("right wrist y (m)")
    ax[1].set_title("Glitch / jitter reduction")
    ax[1].legend(frameon=False, fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, f"{name}_foot_wrist.png"))
    plt.close()

    # (d) detection coverage / visibility
    missing = np.ones(frame_ids.max() + 1, dtype=bool)
    missing[frame_ids] = False
    fig, ax = plt.subplots(1, 2, figsize=(9, 2.6), dpi=200)
    ax[0].imshow(missing[None, :], aspect="auto", cmap="Reds", extent=[0, len(missing) / fps, 0, 1])
    ax[0].set_yticks([])
    ax[0].set_xlabel("time (s)")
    ax[0].set_title(f"Frames with no pose (red): {missing.sum()}/{len(missing)}")
    ax[1].bar(["head", "shoulders", "wrists", "hips", "knees", "ankles", "feet"],
              [vis[:, [0]].mean(), vis[:, [11, 12]].mean(), vis[:, [15, 16]].mean(), vis[:, [23, 24]].mean(),
               vis[:, [25, 26]].mean(), vis[:, [27, 28]].mean(), vis[:, [31, 32]].mean()], color=blue)
    ax[1].set_ylim(0, 1)
    ax[1].set_ylabel("mean visibility")
    ax[1].set_title("Landmark confidence")
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, f"{name}_coverage.png"))
    plt.close()
    return int(missing.sum()), float(vis[:, [27, 28, 29, 30, 31, 32]].mean())


# ----------------------------------------------------------------------------
# 6) Unity csv (same format as p1_2_post_processing.export_unity_csv)
# ----------------------------------------------------------------------------
def export_unity_csv(motion, output_path):
    T = motion.shape[0]
    rows = [[t, j, *map(float, motion[t, j]), 1.0] for t in range(T) for j in range(33)]
    pd.DataFrame(rows, columns=["frame", "landmark", "x", "y", "z", "visibility"]).to_csv(output_path, index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("npz", nargs="+")
    ap.add_argument("--out", default="results")
    ap.add_argument("--fps", type=float, default=30.0)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    summary = {}
    for path in args.npz:
        name = os.path.basename(path).replace(".npz", "")
        raw, vis, ids = load_raw_keypoints(path)
        st = full_pipeline(raw, ids)
        filled, cleaned, smooth, corrected = st["filled"], st["cleaned"], st["smooth"], st["corrected"]
        provided, clamp_ratio = create_height_corrected_target(raw, return_clamp_ratio=True)
        n_missing, foot_vis = make_figures(name, raw, st, vis, ids, args.out, args.fps)

        res = {"detected_frames": int(len(raw)), "missing_frames": n_missing,
               "foot_visibility_mean": round(foot_vis, 3),
               "clamped_joint_ratio_provided": round(float(clamp_ratio), 4),
               "raw": metrics(raw), "provided": metrics(provided),
               "provided+bonus": metrics(corrected),
               "ablation": {"raw": metrics(raw), "+interpolate": metrics(filled), "+outlier removal": metrics(cleaned),
                            "+smoothing": metrics(smooth), "+height (provided)": metrics(corrected)},
               "outlier_joint_frames_percent": round(st["outlier_ratio"] * 100, 2),
               "fidelity_mean_joint_shift_mm": round(float(np.linalg.norm(smooth - filled, axis=2).mean() * 1000), 1),
               "fidelity_median_joint_shift_mm": round(float(np.median(np.linalg.norm(smooth - filled, axis=2)) * 1000), 1)}
        summary[name] = res
        np.save(os.path.join(args.out, f"{name}_bonus_target.npy"), corrected)
        export_unity_csv(corrected, os.path.join(args.out, f"{name}_bonus_target.csv"))
        print(name)
        print(json.dumps(res, indent=2))
    json.dump(summary, open(os.path.join(args.out, "summary.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
