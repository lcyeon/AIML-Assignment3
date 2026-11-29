"""
Assignment 3 - Experiments A-E: every post-processing choice is decided by an experiment.

Baseline = the provided method (p1_2: per-frame height correction only).

  A  Which smoothing filter?   1D kernels over time (week 6 filters): moving average, Gaussian, median. Same size (9).
  B  Remove glitches first?    A showed that smoothing spreads a glitch over its neighbours. We add fake glitches
                               (known answer) to the Addicted clip and compare detectors. 3 seeds.
  C  Which kernel size?        sizes 3-21 for each filter: less jitter vs. less change of the original motion.
  D  Learn the filter?         week 6: CNNs learn their filter values from data. There is no ground truth, so we make a
                               regression problem from the data itself: hide frame t, predict it from the 6 frames around it.
                               Linear regression (week 2) vs MLP (weeks 4-5) vs MLP with shared weights (week 6 weight sharing).
  E  Raw -> MLP -> target      week 9 (p.53): our post-processed data is the target (label). Train on one clip, test on the
                               other (unseen) clip. 3 seeds.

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
from scipy.signal import medfilt
from scipy.ndimage import median_filter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from p1_3_post_processing_bonus import (load_raw_keypoints, fill_missing_frames, remove_outliers, full_pipeline,
                                        create_height_corrected_target, gaussian_kernel, smooth_kernel,
                                        jitter, spike_ratio)

CLIPS = {"404": "k404.npz", "Addicted": "addicted.npz"}
SEEDS = (0, 1, 2)
BLUE, GREY, DARK = "#006CB8", "#9AA5B1", "#262B33"


def ms(vals):
    return {"mean": float(np.mean(vals)), "std": float(np.std(vals))}


def summary(seq, ref):
    d = np.linalg.norm(seq - ref, axis=2) * 1000
    return {"jitter": jitter(seq), "spike_percent": spike_ratio(seq), "shift_median_mm": float(np.median(d))}


FILTERS = {   # every filter slides over time with the given size (number of frames)
    "Moving average": lambda x, n: smooth_kernel(x, np.ones(n) / n),
    "Gaussian": lambda x, n: smooth_kernel(x, gaussian_kernel(n)),
    "Median": lambda x, n: median_filter(x, size=(n, 1, 1), mode="nearest"),
}


# ============================================================ A
def exp_a(Y, n=9):
    res = {}
    for name, y in Y.items():
        prov = create_height_corrected_target(y)
        res[name] = {"Provided only (baseline)": {"jitter": jitter(prov), "spike_percent": spike_ratio(prov), "shift_median_mm": 0.0}}
        for f, fn in FILTERS.items():
            res[name][f] = summary(fn(y, n), y)
    base = np.zeros((41, 1, 3)); base[20, 0, 1] = 0.5          # one joint jumps 50 cm for one frame
    spread = {}
    for f, fn in FILTERS.items():
        out = fn(base, n)[:, 0, 1]
        spread[f] = {"frames_moved_over_2cm": int((np.abs(out) > 0.02).sum()), "peak_left_cm": float(np.abs(out).max() * 100),
                     "profile_cm": (out[12:29] * 100).round(1).tolist()}
    return res, spread


# ============================================================ B
def inject(y, seed, rate=0.01):
    """fake glitches: 15-60 cm jumps; 2 of 3 last one frame, 1 of 3 last three frames (like a left/right swap)"""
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


def repair(seq, bad):
    out = seq.copy(); t = np.arange(len(seq))
    for j in range(33):
        if bad[:, j].any() and (~bad[:, j]).sum() > 2:
            for c in range(3):
                out[bad[:, j], j, c] = np.interp(t[bad[:, j]], t[~bad[:, j]], seq[~bad[:, j], j, c])
    return out


def detectors(z):
    out = {}
    v = np.linalg.norm(np.diff(z, axis=0), axis=2)
    a = np.zeros((len(z), 33), bool); a[1:] = v > 0.3
    out["speed > 30 cm/frame"] = a                       # the same rule we used to count glitches
    for ker, th in ((5, .10), (9, .10), (9, .15), (9, .20)):
        m = np.transpose(np.stack([[medfilt(z[:, j, c], ker) for c in range(3)] for j in range(33)]), (2, 0, 1))
        out[f"median {ker} frames, > {int(th * 100)} cm"] = np.linalg.norm(z - m, axis=2) > th
    return out


def exp_b(y):
    rows = {}
    for s in SEEDS:
        z, truth, burst = inject(y, s)
        single, normal = truth & ~burst, ~truth
        for name, d in detectors(z).items():
            R = rows.setdefault(name, {"found_single": [], "found_burst3": [], "wrongly_fixed_percent": [], "repair_error_mm": []})
            R["found_single"].append((d & single).sum() / single.sum())
            R["found_burst3"].append((d & burst).sum() / burst.sum())
            R["wrongly_fixed_percent"].append((d & normal).sum() / normal.sum() * 100)
            R["repair_error_mm"].append(float(np.linalg.norm(repair(z, d) - y, axis=2)[truth].mean() * 1000))
        rows.setdefault("no removal", {"repair_error_mm": []})["repair_error_mm"].append(float(np.linalg.norm(z - y, axis=2)[truth].mean() * 1000))
    return {k: {m: ms(v) for m, v in d.items()} for k, d in rows.items()}


def exp_b_real(Y):
    res = {}
    g = lambda x: FILTERS["Gaussian"](x, 7)
    for n, y in Y.items():
        c, r = remove_outliers(y)
        res[n] = {"Gaussian only": summary(g(y), y), "glitch removal + Gaussian (final)": {**summary(g(c), y), "replaced_percent": r * 100}}
    return res


# ============================================================ C
def exp_c(Y):
    res = {}
    C = {n: remove_outliers(y)[0] for n, y in Y.items()}
    for f, fn in FILTERS.items():
        res[f] = [{"size": n, **{name: summary(fn(C[name], n), Y[name]) for name in Y}} for n in (3, 5, 7, 9, 11, 15, 21)]
    cands = sorted((np.mean([r[n]["shift_median_mm"] for n in Y]), f, r["size"]) for f, rows in res.items() for r in rows
                   if all(r[n]["spike_percent"] == 0 for n in Y))
    sel = {"rule": "no glitch left on either clip (spike 0%), then the smallest change of the original motion",
           "ranking": [{"filter": f, "size": n, "mean_shift_mm": round(float(m), 2)} for m, f, n in cands[:4]]}
    return res, sel


# ============================================================ MLP (numpy: forward, backprop by the chain rule, Adam)
class MLP:
    def __init__(self, n_in, n_hidden, n_out, seed):
        r = np.random.default_rng(seed)
        self.p = {"W1": r.normal(0, np.sqrt(2 / n_in), (n_in, n_hidden)), "b1": np.zeros(n_hidden),
                  "W2": r.normal(0, np.sqrt(1 / n_hidden), (n_hidden, n_out)), "b2": np.zeros(n_out)}
        self.m = {k: np.zeros_like(v) for k, v in self.p.items()}
        self.v = {k: np.zeros_like(v) for k, v in self.p.items()}
        self.t = 0

    def forward(self, X):                      # y = W2 ReLU(W1 x + b1) + b2
        self.X = X; self.hp = X @ self.p["W1"] + self.p["b1"]; self.h = np.maximum(self.hp, 0)
        return self.h @ self.p["W2"] + self.p["b2"]

    def backward(self, d):                     # d = dL/dy  (week 5 chain rule)
        g = {"W2": self.h.T @ d, "b2": d.sum(0)}
        dh = d @ self.p["W2"].T * (self.hp > 0)
        g["W1"], g["b1"] = self.X.T @ dh, dh.sum(0)
        return g

    def step(self, g, lr=1e-3, b1=0.9, b2=0.999, eps=1e-8):     # Adam (week 5)
        self.t += 1
        for k in self.p:
            self.m[k] = b1 * self.m[k] + (1 - b1) * g[k]; self.v[k] = b2 * self.v[k] + (1 - b2) * g[k] ** 2
            self.p[k] -= lr * (self.m[k] / (1 - b1 ** self.t)) / (np.sqrt(self.v[k] / (1 - b2 ** self.t)) + eps)


def fit(Xtr, Ytr, Xva, Yva, hidden, seed, epochs, batch):
    """MSE loss, mini-batches, keep the epoch with the lowest validation loss (early stopping, week 6)"""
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


# ============================================================ D: predict a hidden frame from its 6 neighbours
K = 3                                           # 3 frames on each side -> 7-frame window, same as the final Gaussian
OFFS = np.array([o for o in range(-K, K + 1) if o != 0])


def neigh(y, ts):
    return np.stack([y[ts + o] for o in OFFS], axis=1)          # (n, 6, 33, 3): frame t itself is NOT given


def exp_d(Y):
    split = {n: int(len(y) * 0.7) for n, y in Y.items()}
    tr = {n: np.arange(K, split[n] - K) for n in Y}              # first 70% = training
    te = {n: np.arange(split[n] + K, len(Y[n]) - K) for n in Y}  # last 30% = test

    def score(pred):
        return {n: {"err": float(np.median(np.linalg.norm(pred(y, te[n]) - y[te[n]], axis=2)) * 1000),
                    "jitter": jitter(pred(y, te[n]))} for n, y in Y.items()}

    lin = lambda w: (lambda y, ts: np.tensordot(neigh(y, ts), w, axes=([1], [0])))
    gk = gaussian_kernel(2 * K + 1); wg = np.delete(gk, K); wg = wg / wg.sum()     # Gaussian weights without the centre
    res = {"Gaussian kernel (hand-designed)": {n: {k: ms([v]) for k, v in d.items()} for n, d in score(lin(wg)).items()}}
    X = np.concatenate([neigh(y, tr[n]).transpose(0, 2, 3, 1).reshape(-1, 2 * K) for n, y in Y.items()])
    t = np.concatenate([y[tr[n]].reshape(-1) for n, y in Y.items()])
    wl = np.linalg.lstsq(X, t, rcond=None)[0]                     # linear regression (least squares, week 2)
    res["Linear regression (learned kernel)"] = {n: {k: ms([v]) for k, v in d.items()} for n, d in score(lin(wl)).items()}
    weights = {"offsets": OFFS.tolist(), "gaussian": wg.round(3).tolist(), "learned": wl.round(3).tolist()}

    def shared(y, ts):          # one small MLP used for every joint (weight sharing)
        nb = neigh(y, ts).transpose(0, 2, 1, 3); m = nb.mean(axis=2)
        return (nb - m[:, :, None]).reshape(-1, 2 * K * 3), (y[ts] - m).reshape(-1, 3), m

    def whole(y, ts):           # one MLP for the whole body (all 33 joints at once)
        nb = neigh(y, ts); m = nb.mean(axis=1)
        return (nb - m[:, None]).reshape(len(ts), -1), (y[ts] - m).reshape(len(ts), -1), m

    curves = {}
    for name, mk, hidden, epochs, batch in (("MLP, shared weights per joint", shared, 64, 40, 256), ("MLP, whole body", whole, 256, 150, 64)):
        runs = {n: {"err": [], "jitter": []} for n in Y}
        parts = [mk(y, tr[n]) for n, y in Y.items()]
        Xa = np.concatenate([p[0] for p in parts]); Ya = np.concatenate([p[1] for p in parts])
        for s in SEEDS:
            idx = np.random.default_rng(100 + s).permutation(len(Xa)); cut = int(len(Xa) * 0.85)   # 15% validation
            f, hist = fit(Xa[idx[:cut]], Ya[idx[:cut]], Xa[idx[cut:]], Ya[idx[cut:]], hidden, s, epochs, batch)
            if s == 0:
                curves[name] = hist
            for n, y in Y.items():
                Xt, _, m = mk(y, te[n]); p = m + f(Xt).reshape(len(te[n]), 33, 3)
                runs[n]["err"].append(float(np.median(np.linalg.norm(p - y[te[n]], axis=2)) * 1000)); runs[n]["jitter"].append(jitter(p))
        res[name] = {n: {k: ms(v) for k, v in d.items()} for n, d in runs.items()}
        res[name]["n_parameters"] = int(Xa.shape[1] * hidden + hidden + hidden * Ya.shape[1] + Ya.shape[1])
        res[name]["n_train_samples"] = int(len(Xa) * 0.85)
    return res, weights, curves


# ============================================================ E: raw -> MLP -> target, unseen clip
def exp_e(Y, T, correction_only):
    """E1: output = the whole target pose.  E2: output = only the correction (target - provided method)."""
    res = {}
    for tr_n, te_n in (("Addicted", "404"), ("404", "Addicted")):
        def mk(raw, ts):
            c = raw[ts]; nb = np.stack([raw[ts + o] - c for o in range(-K, K + 1) if o != 0], axis=1)
            X = np.concatenate([nb.reshape(len(ts), -1), c.reshape(len(ts), -1)], axis=1)    # 7 raw frames
            base = create_height_corrected_target(raw)[ts] if correction_only else np.zeros((len(ts), 33, 3))
            return X, base
        ts_tr = np.arange(K, len(Y[tr_n]) - K); ts_te = np.arange(K, len(Y[te_n]) - K)
        X, b_tr = mk(Y[tr_n], ts_tr); Xte, b_te = mk(Y[te_n], ts_te)
        Yt = (T[tr_n][ts_tr] - b_tr).reshape(len(ts_tr), -1); Yte = T[te_n][ts_te]
        cut = int(len(X) * 0.85)                                   # last 15% of the training clip = validation
        runs = {"err_mm": [], "val_err_mm": [], "jitter": []}; preds = []
        for s in SEEDS:
            f, _ = fit(X[:cut], Yt[:cut], X[cut:], Yt[cut:], 256, s, 120, 64)
            p = b_te + f(Xte).reshape(-1, 33, 3); preds.append(p)
            runs["err_mm"].append(float(np.linalg.norm(p - Yte, axis=2).mean() * 1000)); runs["jitter"].append(jitter(p))
            pv = b_tr[cut:] + f(X[cut:]).reshape(-1, 33, 3)
            runs["val_err_mm"].append(float(np.linalg.norm(pv - T[tr_n][ts_tr[cut:]], axis=2).mean() * 1000))
        key = f"train {tr_n} -> test {te_n}"
        base = create_height_corrected_target(Y[te_n])[ts_te]
        e = np.linalg.norm(preds[0] - Yte, axis=2).mean(axis=1) * 1000
        speed = np.linalg.norm(T[te_n][ts_te] - T[te_n][ts_te - 1], axis=2).mean(axis=1)
        q = np.quantile(speed, [.5, .9])
        res[key] = {**{k: ms(v) for k, v in runs.items()}, "provided_only_err_mm": float(np.linalg.norm(base - Yte, axis=2).mean() * 1000),
                    "target_jitter": jitter(Yte), "train_frames": int(cut), "test_frames": int(len(ts_te)),
                    "err_by_speed_mm": {"slowest 50%": float(e[speed <= q[0]].mean()), "fastest 10%": float(e[speed > q[1]].mean())}}
    return res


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
        T[n] = full_pipeline(pts, ids)["corrected"]

    A, spread = exp_a(Y); print("A done", flush=True)
    B = exp_b(Y["Addicted"]); Breal = exp_b_real(Y); print("B done", flush=True)
    C, Csel = exp_c(Y); print("C done", Csel["ranking"][:3], flush=True)
    D, wts, dcurves = exp_d(Y); print("D done", flush=True)
    E1 = exp_e(Y, T, False); E2 = exp_e(Y, T, True); print("E done", flush=True)
    json.dump({"A_filter_type": A, "A_glitch_spreading": spread, "B_detectors": B, "B_real_clips": Breal, "C_size": C,
               "C_selection": Csel, "D_learned_filters": D, "D_weights": wts, "E1_whole_pose": E1, "E2_correction_only": E2,
               "notes": {"seeds": list(SEEDS), "D_split": "first 70% of each clip = train (15% of it = validation), last 30% = test",
                         "E_split": "train on one clip (its last 15% = validation), test on the other clip"}},
              open(os.path.join(a.out, "experiments.json"), "w"), indent=2)

    # ---------------- figure A + C
    fig, ax = plt.subplots(1, 3, figsize=(15, 3.9))
    names = list(FILTERS); x = np.arange(len(names) + 1)
    for i, (n, col) in enumerate((("404", BLUE), ("Addicted", GREY))):
        ax[0].bar(x + (i - .5) * .38, [A[n]["Provided only (baseline)"]["jitter"]] + [A[n][k]["jitter"] for k in names], .38, label=n, color=col)
    ax[0].set_xticks(x); ax[0].set_xticklabels(["Provided\nonly", "Moving\naverage", "Gaussian", "Median"], fontsize=9)
    ax[0].set_ylabel("jitter (mm/frame²)"); ax[0].set_title("A. Filter type (size 9)"); ax[0].legend(fontsize=8)
    ax[1].bar([0], [50], color="#e3e3e3", width=.7, label="fake glitch (50 cm, 1 frame)", zorder=0)
    for k, mk in zip(names, ("s", "^", "D")):
        ax[1].plot(range(-8, 9), spread[k]["profile_cm"], marker=mk, ms=3, label=k)
    ax[1].set_xlabel("frame (glitch at 0)"); ax[1].set_ylabel("displacement (cm)"); ax[1].set_ylim(-3, 52)
    ax[1].set_title("A → B. A glitch after smoothing"); ax[1].legend(fontsize=7)
    for (f, rows), mk in zip(C.items(), ("s", "^", "D")):
        ax[2].plot([r["404"]["shift_median_mm"] for r in rows], [r["404"]["jitter"] for r in rows], marker=mk, ms=4, label=f)
        if f == "Gaussian":
            for r in rows:
                ax[2].annotate(str(r["size"]), (r["404"]["shift_median_mm"], r["404"]["jitter"]), fontsize=7, xytext=(3, 3), textcoords="offset points")
    s0 = Csel["ranking"][0]; r0 = [r for r in C[s0["filter"]] if r["size"] == s0["size"]][0]["404"]
    ax[2].scatter([r0["shift_median_mm"]], [r0["jitter"]], s=160, facecolors="none", edgecolors="red", linewidths=1.5, zorder=5,
                  label=f"selected: {s0['filter']} {s0['size']}")
    ax[2].set_xlabel("change from raw, median (mm)  → less faithful"); ax[2].set_ylabel("jitter (mm/frame²)  → noisier")
    ax[2].set_title("C. Kernel size 3–21 (404, labels = Gaussian size)"); ax[2].legend(fontsize=7)
    for a_ in ax: a_.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(os.path.join(a.out, "exp_ABC.png"), dpi=150); plt.close()

    # ---------------- figure B
    keys = [k for k in B if k != "no removal"]; xx = np.arange(len(keys))
    fig, ax = plt.subplots(1, 2, figsize=(12, 3.4))
    for i, (m, col, lab) in enumerate((("found_single", GREY, "found: 1-frame glitch"), ("found_burst3", BLUE, "found: 3-frame glitch"))):
        ax[0].bar(xx + (i - .5) * .38, [B[k][m]["mean"] * 100 for k in keys], .38, yerr=[B[k][m]["std"] * 100 for k in keys], color=col, label=lab, capsize=2)
    ax[0].set_ylabel("% of fake glitches found"); ax[0].set_ylim(0, 115)
    ax[1].bar(xx, [B[k]["repair_error_mm"]["mean"] for k in keys], .5, yerr=[B[k]["repair_error_mm"]["std"] for k in keys], color=DARK, capsize=2)
    ax[1].axhline(B["no removal"]["repair_error_mm"]["mean"], color="red", ls="--", lw=1, label="no removal")
    ax[1].set_ylabel("error after repair (mm)")
    for a_, t_ in zip(ax, ("B. Detection (3 seeds)", "B. Remaining error at the fake glitches (3 seeds)")):
        a_.set_xticks(xx); a_.set_xticklabels([k.replace(", ", "\n") for k in keys], fontsize=8); a_.set_title(t_); a_.legend(fontsize=7); a_.grid(alpha=.3, axis="y")
    plt.tight_layout(); plt.savefig(os.path.join(a.out, "exp_B.png"), dpi=150); plt.close()

    # ---------------- figure D + E
    fig, ax = plt.subplots(1, 3, figsize=(15, 3.9))
    dk = [k for k in D if isinstance(D[k], dict) and "404" in D[k]]; xx = np.arange(len(dk))
    for i, (n, col) in enumerate((("404", BLUE), ("Addicted", GREY))):
        ax[0].bar(xx + (i - .5) * .38, [D[k][n]["err"]["mean"] for k in dk], .38, yerr=[D[k][n]["err"]["std"] for k in dk], color=col, label=n, capsize=3)
    short = {"Gaussian kernel (hand-designed)": "Gaussian\n(hand-designed)", "Linear regression (learned kernel)": "Linear\nregression",
             "MLP, shared weights per joint": "MLP\nshared weights", "MLP, whole body": "MLP\nwhole body"}
    ax[0].set_xticks(xx); ax[0].set_xticklabels([short[k] for k in dk], fontsize=8)
    ax[0].set_ylabel("error of the hidden frame, median (mm)"); ax[0].set_title("D. Hand-designed vs learned (test 30%, 3 seeds)", fontsize=10); ax[0].legend(fontsize=8)
    for (name, h), col in zip(dcurves.items(), (GREY, BLUE)):
        tl, vl = zip(*h); e_ = np.linspace(0, 1, len(tl))
        ax[1].plot(e_, tl, color=col, label=f"{name}: train"); ax[1].plot(e_, vl, "--", color=col, label=f"{name}: validation")
    ax[1].set_yscale("log"); ax[1].set_xlabel("training progress (fraction of epochs)"); ax[1].set_ylabel("MSE loss (scaled)")
    ax[1].set_title("D. Learning curves (seed 0)"); ax[1].legend(fontsize=7)
    ek = list(E1); xx = np.arange(len(ek))
    ax[2].bar(xx - .27, [E1[k]["provided_only_err_mm"] for k in ek], .27, color=GREY, label="provided method only")
    ax[2].bar(xx, [E1[k]["err_mm"]["mean"] for k in ek], .27, yerr=[E1[k]["err_mm"]["std"] for k in ek], color=BLUE, label="E1 MLP: whole pose", capsize=3)
    ax[2].bar(xx + .27, [E2[k]["err_mm"]["mean"] for k in ek], .27, yerr=[E2[k]["err_mm"]["std"] for k in ek], color=DARK, label="E2 MLP: correction only", capsize=3)
    ax[2].set_xticks(xx); ax[2].set_xticklabels([k.replace(" -> ", "\n→ ") for k in ek], fontsize=8); ax[2].set_ylabel("mean error to target (mm)")
    ax[2].set_title("E. Raw → MLP → target, unseen clip (3 seeds)", fontsize=10); ax[2].legend(fontsize=8)
    for a_ in ax: a_.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(os.path.join(a.out, "exp_DE.png"), dpi=150); plt.close()
    print("saved", a.out)


if __name__ == "__main__":
    main()
