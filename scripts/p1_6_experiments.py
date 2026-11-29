"""
Assignment 3 - Experiments A-E: why each post-processing choice was made (every choice backed by an experiment)

Baseline = the provided method (p1_2_post_processing.create_height_corrected_target: per-frame height correction only).

  A  Smoothing filter type   hand-designed 1D convolution kernels (week 6) after the provided method:
                             moving average / Gaussian / median / Savitzky-Golay, same window (9 frames)
  B  Outlier removal         A showed that smoothing spreads a glitch to its neighbouring frames -> remove glitches first.
                             Detectors compared on synthetic glitches (single-frame and 3-frame bursts), 3 seeds.
  C  Window size             trade-off between jitter (smoothness) and shift from the raw data (fidelity)
  D  Learn the filter?       week 6: "learn the filter values from data". No ground truth, so learn by predicting a
                             hidden frame from its neighbours (Noise2Self). Ridge regression (= 1-layer 1D conv, week 2),
                             per-joint MLP, whole-body MLP (weeks 4-5, numpy backprop + Adam), 3 seeds.
  E  Raw -> MLP -> target    week 9: the post-processed data is the target (GT) for a model that maps raw -> clean.
                             Train on one clip, test on the other (unseen) clip, 3 seeds.

usage:  python scripts/p1_6_experiments.py [--out results]
out:    experiments.json, exp_ABC.png, exp_B.png, exp_DE.png
"""
import os
import sys
import json
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.signal import medfilt, savgol_filter
from scipy.ndimage import gaussian_filter1d, uniform_filter1d, median_filter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from p1_3_post_processing_bonus import (load_raw_keypoints, fill_missing_frames, remove_outliers,
                                        create_height_corrected_target, jitter, spike_ratio, bone_cv, foot_height,
                                        full_pipeline)

CLIPS = {"404": "k404.npz", "Addicted": "addicted.npz"}
SEEDS = (0, 1, 2)
TRAIN_RATIO = 0.7
BLUE, GREY = "#006CB8", "#9AA5B1"


# ============================================================ common
def summary(seq, ref):
    d = np.linalg.norm(seq - ref, axis=2) * 1000
    return {"jitter": jitter(seq), "spike_percent": spike_ratio(seq), "shift_median_mm": float(np.median(d)),
            "shift_p95_mm": float(np.percentile(d, 95)), "bone_cv": bone_cv(seq)}


def ms(vals):
    return {"mean": float(np.mean(vals)), "std": float(np.std(vals))}


FILTERS = {   # all = 1D convolution / window operation over time, window w frames
    "Moving average": lambda x, w: uniform_filter1d(x, w, axis=0, mode="nearest"),
    "Gaussian": lambda x, w: gaussian_filter1d(x, sigma=w / 4.5, axis=0, mode="nearest", truncate=2.0),
    "Median": lambda x, w: median_filter(x, size=(w, 1, 1), mode="nearest"),
    "Savitzky-Golay": lambda x, w: savgol_filter(x, w, 3 if w > 5 else 2, axis=0, mode="interp"),
}


# ============================================================ A: filter type
def exp_a(Y, w=9):
    res = {}
    for n, y in Y.items():
        prov = create_height_corrected_target(y)
        r = {"Provided only (baseline)": {"jitter": jitter(prov), "spike_percent": spike_ratio(prov),
                                          "shift_median_mm": 0.0, "shift_p95_mm": 0.0, "bone_cv": bone_cv(prov)}}
        for name, f in FILTERS.items():
            r[name] = summary(f(y, w), y)
        res[n] = r
    # glitch spreading: one joint jumps 50 cm for a single frame, everything else still
    base = np.zeros((41, 1, 3)); base[20, 0, 1] = 0.5
    spread = {}
    for name, f in FILTERS.items():
        out = f(base, w)[:, 0, 1]
        spread[name] = {"frames_moved_over_2cm": int((np.abs(out) > 0.02).sum()), "peak_left_cm": float(np.abs(out).max() * 100),
                        "profile_cm": (out[12:29] * 100).round(1).tolist()}
    return res, spread


# ============================================================ B: outlier detection (synthetic glitches)
def inject(y, seed, rate=0.01):
    r = np.random.default_rng(seed)
    T = len(y); z = y.copy(); truth = np.zeros((T, 33), bool); burst = np.zeros((T, 33), bool)
    for i in range(int(rate * T * 33)):
        t, j = r.integers(3, T - 4), r.integers(0, 33)
        d = r.normal(size=3); d *= r.uniform(0.15, 0.6) / np.linalg.norm(d)
        L = 1 if i % 3 else 3
        z[t:t + L, j] += d; truth[t:t + L, j] = True
        if L == 3:
            burst[t:t + L, j] = True
    return z, truth, burst


def med_seq(seq, ker):
    m = np.stack([[medfilt(seq[:, j, c], ker) for c in range(3)] for j in range(33)])
    return np.transpose(m, (2, 0, 1))


def detectors(z):
    T = len(z); out = {}
    v = np.linalg.norm(np.diff(z, axis=0), axis=2)
    a = np.zeros((T, 33), bool); a[1:] = v > 0.3; out["Velocity > 30 cm/frame"] = a
    zs = (v - v.mean(0)) / (v.std(0) + 1e-9)
    b = np.zeros((T, 33), bool); b[1:] = zs > 3; out["Velocity z-score > 3"] = b
    m7 = med_seq(z, 7); mad = med_seq(np.abs(z - m7), 7) * 1.4826
    out["Hampel (3 MAD, 7 frames)"] = (np.abs(z - m7) > 3 * mad + 1e-3).any(axis=2)
    for ker in (5, 9):
        dist = np.linalg.norm(z - med_seq(z, ker), axis=2)
        for th in (0.10, 0.15, 0.20):
            out[f"Median {ker} frames, > {int(th * 100)} cm"] = dist > th
    return out


def exp_b(y):
    rows = {}
    repair = {"no removal": [], "median 5 / 10 cm (first version)": [], "median 9 / 15 cm (final)": []}
    for s in SEEDS:
        z, truth, burst = inject(y, s)
        single = truth & ~burst
        for name, d in detectors(z).items():
            tp, fp, fn = (d & truth).sum(), (d & ~truth).sum(), (~d & truth).sum()
            p, r = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
            R = rows.setdefault(name, {"precision": [], "recall": [], "f1": [], "recall_single": [], "recall_burst3": []})
            R["precision"].append(p); R["recall"].append(r); R["f1"].append(2 * p * r / max(p + r, 1e-9))
            R["recall_single"].append((d & single).sum() / single.sum()); R["recall_burst3"].append((d & burst).sum() / burst.sum())
        err = lambda q: float(np.linalg.norm(q - y, axis=2)[truth].mean() * 1000)
        repair["no removal"].append(err(z))
        repair["median 5 / 10 cm (first version)"].append(err(remove_outliers(z, kernel=5, thresh=0.10)[0]))
        repair["median 9 / 15 cm (final)"].append(err(remove_outliers(z, kernel=9, thresh=0.15)[0]))
    return ({k: {m: ms(v) for m, v in d.items()} for k, d in rows.items()}, {k: ms(v) for k, v in repair.items()})


def exp_b_real(Y):
    """effect on the real clips: smoothing only vs outlier removal + smoothing"""
    res = {}
    sg = lambda x: savgol_filter(x, 9, 3, axis=0, mode="interp")
    for n, y in Y.items():
        c5, r5 = remove_outliers(y, 5, 0.10)
        c9, r9 = remove_outliers(y, 9, 0.15)
        res[n] = {"SG only": summary(sg(y), y),
                  "median 5/10 cm + SG": {**summary(sg(c5), y), "replaced_percent": r5 * 100},
                  "median 9/15 cm + SG (final)": {**summary(sg(c9), y), "replaced_percent": r9 * 100}}
    return res


# ============================================================ C: window size
def exp_c(Y):
    """every filter at several windows, after outlier removal: which one removes jitter with the least change of the motion?"""
    res = {}
    for name, f in FILTERS.items():
        rows = []
        for w in (5, 7, 9, 11, 15, 21):
            row = {"window": w}
            for n, y in Y.items():
                c, _ = remove_outliers(y)
                row[n] = summary(f(c, w), y)
            rows.append(row)
        res[name] = rows
    # selection rule: no glitch left (spike 0% on BOTH clips), then the smallest change of the motion (shift from raw)
    cands = [(np.mean([r[n]["shift_median_mm"] for n in Y]), name, r["window"]) for name, rows in res.items() for r in rows
             if all(r[n]["spike_percent"] == 0 for n in Y)]
    cands.sort()
    sel = {"rule": "spike 0% on both clips, then minimum median shift from raw (mean of the two clips)",
           "ranking": [{"filter": f, "window": w, "mean_shift_mm": round(float(m), 2)} for m, f, w in cands[:5]]}
    return res, sel


# ============================================================ MLP (numpy, manual backprop, Adam)
class MLP:
    def __init__(self, n_in, n_hidden, n_out, seed):
        r = np.random.default_rng(seed)
        self.p = {"W1": r.normal(0, np.sqrt(2 / n_in), (n_in, n_hidden)), "b1": np.zeros(n_hidden),
                  "W2": r.normal(0, np.sqrt(1 / n_hidden), (n_hidden, n_out)), "b2": np.zeros(n_out)}
        self.m = {k: np.zeros_like(v) for k, v in self.p.items()}
        self.v = {k: np.zeros_like(v) for k, v in self.p.items()}
        self.t = 0

    def forward(self, X):
        self.X = X; self.hp = X @ self.p["W1"] + self.p["b1"]; self.h = np.maximum(self.hp, 0)   # ReLU
        return self.h @ self.p["W2"] + self.p["b2"]

    def backward(self, d):          # chain rule (week 5): d = dL/d(output)
        g = {"W2": self.h.T @ d, "b2": d.sum(0)}
        dh = d @ self.p["W2"].T * (self.hp > 0)
        g["W1"], g["b1"] = self.X.T @ dh, dh.sum(0)
        return g

    def step(self, g, lr=1e-3, b1=0.9, b2=0.999, eps=1e-8, wd=1e-5):     # Adam (week 5)
        self.t += 1
        for k in self.p:
            gk = g[k] + wd * self.p[k]
            self.m[k] = b1 * self.m[k] + (1 - b1) * gk; self.v[k] = b2 * self.v[k] + (1 - b2) * gk ** 2
            self.p[k] -= lr * (self.m[k] / (1 - b1 ** self.t)) / (np.sqrt(self.v[k] / (1 - b2 ** self.t)) + eps)


def fit(Xtr, Ytr, Xva, Yva, hidden, seed, epochs, batch):
    """MSE loss, Adam, keep the epoch with the lowest validation loss (early stopping, week 6)"""
    sx, sy = Xtr.std() + 1e-8, Ytr.std() + 1e-8
    net = MLP(Xtr.shape[1], hidden, Ytr.shape[1], seed); r = np.random.default_rng(seed)
    best, bp, hist = np.inf, None, []
    for ep in range(epochs):
        idx = r.permutation(len(Xtr))
        for i in range(0, len(idx), batch):
            b = idx[i:i + batch]
            net.step(net.backward(2 * (net.forward(Xtr[b] / sx) - Ytr[b] / sy) / len(b)))
        tl = float(((net.forward(Xtr / sx) - Ytr / sy) ** 2).mean()); vl = float(((net.forward(Xva / sx) - Yva / sy) ** 2).mean())
        hist.append((tl, vl))
        if vl < best:
            best, bp = vl, {k: v.copy() for k, v in net.p.items()}
    net.p = bp
    return (lambda X: net.forward(X / sx) * sy), hist


# ============================================================ D: learn the filter (Noise2Self hold-out)
K = 4                                           # half window -> 9-frame window, same as the SG filter we use
OFFS = np.array([o for o in range(-K, K + 1) if o != 0])


def neigh(y, ts):
    return np.stack([y[ts + o] for o in OFFS], axis=1)          # (n, 8, 33, 3): the frame itself is hidden


def exp_d(Y):
    split = {n: int(len(y) * TRAIN_RATIO) for n, y in Y.items()}
    tr = {n: np.arange(K, split[n] - K) for n in Y}
    te = {n: np.arange(split[n] + K, len(Y[n]) - K) for n in Y}

    def score(pred):
        out = {}
        for n, y in Y.items():
            p = pred(y, te[n])
            out[n] = {"err": float(np.median(np.linalg.norm(p - y[te[n]], axis=2)) * 1000), "jitter": jitter(p)}
        return out

    res = {}
    V = np.vander(OFFS.astype(float), 4, increasing=True)
    w = np.linalg.pinv(V)[0]                    # SG: cubic fit through the 8 neighbours, value at the hidden frame
    lin = lambda wt: (lambda y, ts: np.tensordot(neigh(y, ts), wt, axes=([1], [0])))
    res["Savitzky-Golay (hand-designed)"] = {n: {k: ms([v]) for k, v in d.items()} for n, d in score(lin(w)).items()}
    X = np.concatenate([neigh(y, tr[n]).transpose(0, 2, 3, 1).reshape(-1, 2 * K) for n, y in Y.items()])
    t = np.concatenate([y[tr[n]].reshape(-1) for n, y in Y.items()])
    wl = np.linalg.solve(X.T @ X + 1e-3 * np.eye(2 * K), X.T @ t)     # ridge regression, closed form
    res["Learned linear filter (ridge)"] = {n: {k: ms([v]) for k, v in d.items()} for n, d in score(lin(wl)).items()}
    weights = {"offsets": OFFS.tolist(), "savgol": w.round(3).tolist(), "learned": wl.round(3).tolist()}

    def per_joint(y, ts):
        nb = neigh(y, ts).transpose(0, 2, 1, 3); m = nb.mean(axis=2)
        return (nb - m[:, :, None]).reshape(-1, 2 * K * 3), (y[ts] - m).reshape(-1, 3), m

    def whole(y, ts):
        nb = neigh(y, ts); m = nb.mean(axis=1)
        return (nb - m[:, None]).reshape(len(ts), -1), (y[ts] - m).reshape(len(ts), -1), m

    curves = {}
    for name, mk, hidden, epochs, batch in (("Per-joint MLP (shared weights)", per_joint, 64, 40, 256),
                                            ("Whole-body MLP", whole, 256, 150, 64)):
        runs = {n: {"err": [], "jitter": []} for n in Y}
        parts = [mk(y, tr[n]) for n, y in Y.items()]
        Xa = np.concatenate([p[0] for p in parts]); Ya = np.concatenate([p[1] for p in parts])
        for s in SEEDS:
            idx = np.random.default_rng(100 + s).permutation(len(Xa)); cut = int(len(Xa) * 0.85)
            f, hist = fit(Xa[idx[:cut]], Ya[idx[:cut]], Xa[idx[cut:]], Ya[idx[cut:]], hidden, s, epochs, batch)
            if s == 0:
                curves[name] = hist
            for n, y in Y.items():
                Xt, _, m = mk(y, te[n])
                p = m + f(Xt).reshape(len(te[n]), 33, 3)
                runs[n]["err"].append(float(np.median(np.linalg.norm(p - y[te[n]], axis=2)) * 1000)); runs[n]["jitter"].append(jitter(p))
        res[name] = {n: {k: ms(v) for k, v in d.items()} for n, d in runs.items()}
        res[name]["n_parameters"] = int(Xa.shape[1] * hidden + hidden + hidden * Ya.shape[1] + Ya.shape[1])
        res[name]["n_train_samples"] = int(len(Xa) * 0.85)
    res["raw_test_jitter"] = {n: jitter(Y[n][te[n]]) for n in Y}
    return res, weights, curves


# ============================================================ E: Raw -> MLP -> target (week 9), unseen clip
def windows(raw, ts, k=K):
    return np.stack([raw[ts + o] for o in range(-k, k + 1)], axis=1).reshape(len(ts), -1)    # 9 raw frames


def exp_e(Y, T, residual=False):
    """residual=False (E1): MLP outputs the whole target pose.
       residual=True  (E2): input = 9 raw frames minus the raw centre frame + the raw centre frame,
                            MLP outputs only the correction  target - provided(raw centre)."""
    res, curves = {}, {}
    for tr_n, te_n in (("Addicted", "404"), ("404", "Addicted")):
        ts_tr = np.arange(K, len(Y[tr_n]) - K); ts_te = np.arange(K, len(Y[te_n]) - K)
        if residual:
            def mk(raw, ts):
                c = raw[ts]; nb = np.stack([raw[ts + o] - c for o in range(-K, K + 1) if o != 0], axis=1)
                base = create_height_corrected_target(raw)[ts]
                return np.concatenate([nb.reshape(len(ts), -1), c.reshape(len(ts), -1)], axis=1), base
            X, b_tr = mk(Y[tr_n], ts_tr); Xte, b_te = mk(Y[te_n], ts_te)
            Yt = (T[tr_n][ts_tr] - b_tr).reshape(len(ts_tr), -1)
        else:
            X, Yt = windows(Y[tr_n], ts_tr), T[tr_n][ts_tr].reshape(len(ts_tr), -1)
            Xte = windows(Y[te_n], ts_te); b_tr = np.zeros((len(ts_tr), 33, 3)); b_te = np.zeros((len(ts_te), 33, 3))
        Yte = T[te_n][ts_te]
        cut = int(len(X) * 0.85)                                         # last 15% of the train clip = validation
        runs = {"err_mm": [], "jitter": [], "foot_y_abs_mm": [], "val_err_mm": []}
        preds = []
        for s in SEEDS:
            f, hist = fit(X[:cut], Yt[:cut], X[cut:], Yt[cut:], 256, s, 120, 64)
            if s == 0:
                curves[f"train {tr_n}"] = hist
            p = b_te + f(Xte).reshape(-1, 33, 3); preds.append(p)
            runs["err_mm"].append(float(np.linalg.norm(p - Yte, axis=2).mean() * 1000))
            runs["jitter"].append(jitter(p))
            runs["foot_y_abs_mm"].append(float(np.abs(foot_height(p)).mean() * 1000))
            pv = b_tr[cut:] + f(X[cut:]).reshape(-1, 33, 3)
            runs["val_err_mm"].append(float(np.linalg.norm(pv - T[tr_n][ts_tr[cut:]], axis=2).mean() * 1000))
        base = create_height_corrected_target(Y[te_n])[ts_te]
        key = f"train {tr_n} -> test {te_n}"
        res[key] = {**{k: ms(v) for k, v in runs.items()},
                    "provided_only_err_mm": float(np.linalg.norm(base - Yte, axis=2).mean() * 1000),
                    "target_jitter": jitter(Yte), "raw_jitter": jitter(Y[te_n][ts_te]),
                    "train_frames": int(cut), "test_frames": int(len(ts_te))}
        # failure analysis: error vs motion speed of the test clip (seed 0)
        e = np.linalg.norm(preds[0] - Yte, axis=2).mean(axis=1) * 1000
        speed = np.linalg.norm(T[te_n][ts_te] - T[te_n][ts_te - 1], axis=2).mean(axis=1) * 1000
        q = np.quantile(speed, [.5, .9])
        res[key]["err_by_speed_mm"] = {"slowest 50%": float(e[speed <= q[0]].mean()),
                                       "50-90%": float(e[(speed > q[0]) & (speed <= q[1])].mean()),
                                       "fastest 10%": float(e[speed > q[1]].mean())}
        res[key]["worst_frame"] = int(ts_te[np.argmax(e)])
    return res, curves


# ============================================================ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "results"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    Y, T = {}, {}
    for n, fn in CLIPS.items():
        pts, vis, ids = load_raw_keypoints(os.path.join(ROOT, "data", "raw_keypoints", fn))
        Y[n], _ = fill_missing_frames(pts, ids)
        c, _ = remove_outliers(Y[n])
        T[n] = full_pipeline(pts, ids)["corrected"]                                            # = final pipeline (p1_3)

    A, spread = exp_a(Y); print("A done", flush=True)
    B, repair = exp_b(Y["Addicted"]); Breal = exp_b_real(Y); print("B done", flush=True)
    C, Csel = exp_c(Y); print("C done", Csel["ranking"][:3], flush=True)
    D, wts, dcurves = exp_d(Y); print("D done", flush=True)
    E, ecurves = exp_e(Y, T); E2, _ = exp_e(Y, T, residual=True); print("E done", flush=True)
    out = {"A_filter_type": A, "A_glitch_spreading": spread, "B_detectors_synthetic": B, "B_repair_error_mm": repair,
           "B_real_clips": Breal, "C_window": C, "C_selection": Csel, "D_learned_filters": D, "D_weights": wts, "E_raw_to_target": E, "E2_residual": E2,
           "notes": {"seeds": list(SEEDS), "D_split": "first 70% of each clip = train (15% of it = validation), last 30% = test",
                     "E_split": "train on one clip (its last 15% = validation, early stopping), test on the other clip"}}
    json.dump(out, open(os.path.join(a.out, "experiments.json"), "w"), indent=2)

    # ---------------- figure A + C
    fig, ax = plt.subplots(1, 3, figsize=(15, 3.9))
    names = list(FILTERS); x = np.arange(len(names) + 1)
    for i, (n, col) in enumerate((("404", BLUE), ("Addicted", GREY))):
        vals = [A[n]["Provided only (baseline)"]["jitter"]] + [A[n][k]["jitter"] for k in names]
        ax[0].bar(x + (i - .5) * .38, vals, .38, label=n, color=col)
    ax[0].set_xticks(x); ax[0].set_xticklabels(["Provided\nonly", "Moving\naverage", "Gaussian", "Median", "Savitzky-\nGolay"], fontsize=8)
    ax[0].set_ylabel("jitter (mm/frame²)"); ax[0].set_title("A. Filter type (window 9)"); ax[0].legend(fontsize=8)
    ax[1].bar([0], [50], color="#e3e3e3", width=.7, label="raw glitch (50 cm, 1 frame)", zorder=0)
    for k, mk in zip(names, ("s", "^", "D", "o")):
        ax[1].plot(range(-8, 9), spread[k]["profile_cm"], marker=mk, ms=3, label=k)
    ax[1].set_xlabel("frame (glitch at 0)"); ax[1].set_ylabel("displacement (cm)"); ax[1].set_ylim(-6, 52)
    ax[1].set_title("A → B. A glitch after smoothing"); ax[1].legend(fontsize=7)
    for (name, rows), mk in zip(C.items(), ("s", "^", "D", "o")):
        l, = ax[2].plot([r["404"]["shift_median_mm"] for r in rows], [r["404"]["jitter"] for r in rows], marker=mk, ms=4, label=name)
        for r in rows:
            if name in ("Savitzky-Golay", "Gaussian"):
                ax[2].annotate(str(r["window"]), (r["404"]["shift_median_mm"], r["404"]["jitter"]), fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax[2].set_xlabel("shift from raw, median (mm)  → less faithful"); ax[2].set_ylabel("jitter (mm/frame²)  → noisier")
    sg9 = [r for r in C["Savitzky-Golay"] if r["window"] == 9][0]["404"]
    ax[2].scatter([sg9["shift_median_mm"]], [sg9["jitter"]], s=160, facecolors="none", edgecolors="red", linewidths=1.5, zorder=5, label="selected: SG, 9 frames")
    ax[2].set_title("C. Windows 5–21 per filter (404, labels = window)"); ax[2].legend(fontsize=7)
    for a_ in ax: a_.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(os.path.join(a.out, "exp_ABC.png"), dpi=150); plt.close()

    # ---------------- figure B
    fig, ax = plt.subplots(figsize=(8, 3.4))
    keys = list(B); xx = np.arange(len(keys))
    for i, (m, col, lab) in enumerate((("recall_single", GREY, "recall: 1-frame glitch"), ("recall_burst3", BLUE, "recall: 3-frame burst"),
                                       ("f1", "#262B33", "F1"))):
        ax.bar(xx + (i - 1) * .27, [B[k][m]["mean"] for k in keys], .27, yerr=[B[k][m]["std"] for k in keys], color=col, label=lab, capsize=2)
    short = lambda k: (k.replace("Velocity > 30 cm/frame", "velocity\n> 30 cm").replace("Velocity z-score > 3", "velocity\nz > 3")
                       .replace("Hampel (3 MAD, 7 frames)", "Hampel\n7 frames").replace("Median ", "median ").replace(" frames, > ", "f\n> "))
    ax.set_xticks(xx); ax.set_xticklabels([short(k) for k in keys], fontsize=7.5)
    ax.set_title("B. Outlier detectors, synthetic glitches in Addicted (3 seeds, mean ± std)", fontsize=10)
    ax.legend(fontsize=7, ncol=3, loc="upper left"); ax.set_ylim(0, 1.15); ax.grid(alpha=.3, axis="y")
    plt.tight_layout(); plt.savefig(os.path.join(a.out, "exp_B.png"), dpi=150); plt.close()

    # ---------------- figure D + E
    fig, ax = plt.subplots(1, 3, figsize=(15, 3.9))
    dk = [k for k in D if k != "raw_test_jitter"]; xx = np.arange(len(dk))
    for i, (n, col) in enumerate((("404", BLUE), ("Addicted", GREY))):
        ax[0].bar(xx + (i - .5) * .38, [D[k][n]["err"]["mean"] for k in dk], .38, yerr=[D[k][n]["err"]["std"] for k in dk], color=col, label=n, capsize=3)
    ax[0].set_xticks(xx); ax[0].set_xticklabels([k.replace(" (", "\n(") for k in dk], fontsize=7)
    ax[0].set_ylabel("hold-out error, median (mm)"); ax[0].set_title("D. Hand-designed vs learned filter (test 30%, 3 seeds)", fontsize=10); ax[0].legend(fontsize=8)
    for (name, h), col in zip(dcurves.items(), (GREY, BLUE)):
        tl, vl = zip(*h); e_ = np.linspace(0, 1, len(tl))
        ax[1].plot(e_, tl, color=col, label=f"{name}: train"); ax[1].plot(e_, vl, "--", color=col, label=f"{name}: validation")
    ax[1].set_yscale("log"); ax[1].set_xlabel("training progress (fraction of epochs)"); ax[1].set_ylabel("MSE (scaled)")
    ax[1].set_title("D. Learning curves (seed 0)"); ax[1].legend(fontsize=7)
    ek = list(E); xx = np.arange(len(ek))
    ax[2].bar(xx - .27, [E[k]["provided_only_err_mm"] for k in ek], .27, color=GREY, label="provided method only")
    ax[2].bar(xx, [E[k]["err_mm"]["mean"] for k in ek], .27, yerr=[E[k]["err_mm"]["std"] for k in ek], color=BLUE, label="E1 MLP: raw → target pose", capsize=3)
    ax[2].bar(xx + .27, [E2[k]["err_mm"]["mean"] for k in ek], .27, yerr=[E2[k]["err_mm"]["std"] for k in ek], color="#262B33", label="E2 MLP: correction only", capsize=3)
    ax[2].set_xticks(xx); ax[2].set_xticklabels([k.replace(" -> ", "\n→ ") for k in ek], fontsize=8); ax[2].set_ylabel("mean error to target (mm)")
    ax[2].set_title("E. Raw → MLP → target, unseen clip (3 seeds)", fontsize=10); ax[2].legend(fontsize=8)
    for a_ in ax: a_.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(os.path.join(a.out, "exp_DE.png"), dpi=150); plt.close()
    print("saved", a.out)


if __name__ == "__main__":
    main()
