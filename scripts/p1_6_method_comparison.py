"""
Assignment 3 - Why these post-processing methods? (method comparison experiment)

There is no ground truth for BlazePose, so we compare methods with a self-supervised hold-out test
(Noise2Self / "leave-one-frame-out"):
    hide frame t, predict it ONLY from its neighbours t-k..t-1, t+1..t+k, and measure the error to the hidden raw frame.
If the tracking noise is independent between frames,  E|pred - raw_t|^2 = E|pred - true_t|^2 + noise^2,
so the method with the lowest hold-out error is also closest to the (unknown) true motion.

Split: first 70% of every clip = train (hyper-parameters / learned weights), last 30% = test.
Methods (A = smoothing / denoising):
  hand-designed filters (= fixed 1D convolution kernels, week 6):  linear interpolation, moving average, Gaussian,
                                                                    Savitzky-Golay (polynomial fit), median
  learned (week 2 regression, week 4-5 MLP + backprop):           learned linear filter (ridge regression = 1-layer 1D conv),
                                                                    MLP on the whole-body window (numpy, Adam)
Part B = outlier detection on synthetic spikes injected into the clean-ish Addicted clip
         (velocity threshold, velocity z-score, Hampel/MAD, median distance with several thresholds).

usage:  python scripts/p1_6_method_comparison.py [--out results]
out:    method_comparison.json, method_comparison.png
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from p1_3_post_processing_bonus import load_raw_keypoints, fill_missing_frames, remove_outliers

CLIPS = {"404": "k404.npz", "Addicted": "addicted.npz"}
KS = [1, 2, 3, 4, 6, 8]          # half-window sizes (neighbours on each side)
KMAX = max(KS)
TRAIN_RATIO = 0.7
rng = np.random.default_rng(0)


# ------------------------------------------------------------------ hold-out predictions
def offsets(k):
    return np.array([o for o in range(-k, k + 1) if o != 0])


def neighbours(y, k, ts):
    """y (T,33,3), ts target frames -> (len(ts), 2k, 33, 3)"""
    return np.stack([y[ts + o] for o in offsets(k)], axis=1)


def w_moving_average(k):
    return np.ones(2 * k) / (2 * k)


def w_gaussian(k, sigma):
    o = offsets(k)
    w = np.exp(-o ** 2 / (2 * sigma ** 2))
    return w / w.sum()


def w_savgol(k, deg):
    """least-squares polynomial of degree `deg` through the 2k neighbours, evaluated at the hidden frame (t=0)"""
    o = offsets(k).astype(float)
    V = np.vander(o, deg + 1, increasing=True)          # (2k, deg+1)
    return np.linalg.pinv(V)[0]                         # value of the fitted polynomial at 0


def predict_linear(y, k, w, ts):
    return np.tensordot(neighbours(y, k, ts), w, axes=([1], [0]))


def predict_median(y, k, ts):
    return np.median(neighbours(y, k, ts), axis=1)


def err_mm(pred, y, ts):
    return np.linalg.norm(pred - y[ts], axis=2) * 1000      # (n,33)


def jitter_mm(seq):
    return float(np.linalg.norm(seq[2:] - 2 * seq[1:-1] + seq[:-2], axis=2).mean() * 1000)


# ------------------------------------------------------------------ learned linear filter (ridge regression)
def fit_linear(ys, k, tss, lam=1e-3):
    X = np.concatenate([neighbours(y, k, ts).transpose(0, 2, 3, 1).reshape(-1, 2 * k) for y, ts in zip(ys, tss)])
    t = np.concatenate([y[ts].reshape(-1) for y, ts in zip(ys, tss)])
    return np.linalg.solve(X.T @ X + lam * np.eye(2 * k), X.T @ t)


# ------------------------------------------------------------------ MLP (numpy, manual backprop + Adam)
class MLP:
    """input: neighbour poses minus their mean (2k*99) -> hidden ReLU -> residual of the hidden pose (99)"""

    def __init__(self, n_in, n_hidden=256, n_out=99, seed=0):
        r = np.random.default_rng(seed)
        self.p = {"W1": r.normal(0, np.sqrt(2 / n_in), (n_in, n_hidden)), "b1": np.zeros(n_hidden),
                  "W2": r.normal(0, np.sqrt(1 / n_hidden), (n_hidden, n_out)), "b2": np.zeros(n_out)}
        self.m = {k: np.zeros_like(v) for k, v in self.p.items()}
        self.v = {k: np.zeros_like(v) for k, v in self.p.items()}
        self.step = 0

    def forward(self, X):
        self.X = X
        self.h_pre = X @ self.p["W1"] + self.p["b1"]
        self.h = np.maximum(self.h_pre, 0)
        return self.h @ self.p["W2"] + self.p["b2"]

    def backward(self, dout):                    # dout = dL/d(output)
        g = {"W2": self.h.T @ dout, "b2": dout.sum(0)}
        dh = dout @ self.p["W2"].T * (self.h_pre > 0)
        g["W1"], g["b1"] = self.X.T @ dh, dh.sum(0)
        return g

    def adam(self, g, lr=1e-3, b1=0.9, b2=0.999, eps=1e-8, wd=1e-5):
        self.step += 1
        for k in self.p:
            gk = g[k] + wd * self.p[k]
            self.m[k] = b1 * self.m[k] + (1 - b1) * gk
            self.v[k] = b2 * self.v[k] + (1 - b2) * gk ** 2
            mh, vh = self.m[k] / (1 - b1 ** self.step), self.v[k] / (1 - b2 ** self.step)
            self.p[k] -= lr * mh / (np.sqrt(vh) + eps)


def mlp_xy(y, k, ts):
    nb = neighbours(y, k, ts)                                   # (n,2k,33,3)
    mean = nb.mean(axis=1)                                      # (n,33,3)
    X = (nb - mean[:, None]).reshape(len(ts), -1)
    return X, (y[ts] - mean).reshape(len(ts), -1), mean


def train_mlp(ys, k, tss, epochs=150, batch=64, seed=0):
    """train on the first 85% of the train frames, keep the epoch with the best loss on the last 15% (early stopping)"""
    tr, va = [], []
    for y, ts in zip(ys, tss):
        cut = int(len(ts) * 0.85)
        tr.append(mlp_xy(y, k, ts[:cut])[:2]); va.append(mlp_xy(y, k, ts[cut:])[:2])
    Xtr, Ytr = np.concatenate([a for a, _ in tr]), np.concatenate([b for _, b in tr])
    Xva, Yva = np.concatenate([a for a, _ in va]), np.concatenate([b for _, b in va])
    sc = Xtr.std() + 1e-8                                       # one global scale (metres -> ~unit)
    net = MLP(Xtr.shape[1], seed=seed)
    best, best_p, hist = np.inf, None, []
    r = np.random.default_rng(seed)
    for ep in range(epochs):
        idx = r.permutation(len(Xtr))
        for i in range(0, len(idx), batch):
            b = idx[i:i + batch]
            out = net.forward(Xtr[b] / sc)
            net.adam(net.backward(2 * (out - Ytr[b] / sc) / len(b)))
        tl = float(((net.forward(Xtr / sc) - Ytr / sc) ** 2).mean())
        vl = float(((net.forward(Xva / sc) - Yva / sc) ** 2).mean())
        hist.append((tl, vl))
        if vl < best:
            best, best_p = vl, {kk: vv.copy() for kk, vv in net.p.items()}
    net.p = best_p
    return net, sc, hist


def joint_xy(y, k, ts):
    """per-joint samples: the 2k neighbours of ONE joint (x,y,z) -> that joint at t. Same weights for all 33 joints."""
    nb = neighbours(y, k, ts).transpose(0, 2, 1, 3)            # (n,33,2k,3)
    mean = nb.mean(axis=2)                                      # (n,33,3)
    X = (nb - mean[:, :, None]).reshape(-1, 2 * k * 3)
    return X, (y[ts] - mean).reshape(-1, 3), mean


def train_joint_mlp(ys, k, tss, epochs=40, batch=256, seed=0):
    tr, va = [], []
    for y, ts in zip(ys, tss):
        cut = int(len(ts) * 0.85)
        tr.append(joint_xy(y, k, ts[:cut])[:2]); va.append(joint_xy(y, k, ts[cut:])[:2])
    Xtr, Ytr = np.concatenate([a for a, _ in tr]), np.concatenate([b for _, b in tr])
    Xva, Yva = np.concatenate([a for a, _ in va]), np.concatenate([b for _, b in va])
    sc = Xtr.std() + 1e-8
    net = MLP(Xtr.shape[1], n_hidden=64, n_out=3, seed=seed)
    best, best_p, hist = np.inf, None, []
    r = np.random.default_rng(seed)
    for ep in range(epochs):
        idx = r.permutation(len(Xtr))
        for i in range(0, len(idx), batch):
            b = idx[i:i + batch]
            out = net.forward(Xtr[b] / sc)
            net.adam(net.backward(2 * (out - Ytr[b] / sc) / len(b)))
        tl = float(((net.forward(Xtr / sc) - Ytr / sc) ** 2).mean())
        vl = float(((net.forward(Xva / sc) - Yva / sc) ** 2).mean())
        hist.append((tl, vl))
        if vl < best:
            best, best_p = vl, {kk: vv.copy() for kk, vv in net.p.items()}
    net.p = best_p
    return net, sc, hist


def predict_joint_mlp(net, sc, y, k, ts):
    X, _, mean = joint_xy(y, k, ts)
    return mean + (net.forward(X / sc) * sc).reshape(len(ts), 33, 3)


def predict_mlp(net, sc, y, k, ts):
    X, _, mean = mlp_xy(y, k, ts)
    return mean + (net.forward(X / sc) * sc).reshape(len(ts), 33, 3)


# ------------------------------------------------------------------ part A
def part_a(Y):
    split = {n: int(len(y) * TRAIN_RATIO) for n, y in Y.items()}
    tr_ts = {n: np.arange(KMAX, split[n] - KMAX) for n in Y}
    te_ts = {n: np.arange(split[n] + KMAX, len(Y[n]) - KMAX) for n in Y}

    def score(pred_fn, which):
        """median / mean hold-out error (mm) per clip"""
        res = {}
        for n, y in Y.items():
            ts = tr_ts[n] if which == "train" else te_ts[n]
            e = err_mm(pred_fn(y, ts), y, ts)
            res[n] = {"median": float(np.median(e)), "mean": float(e.mean())}
        return res

    def pooled(r):        # model selection on the train part: average of the two clips' median errors
        return np.mean([v["median"] for v in r.values()])

    candidates = {}
    candidates["Linear interpolation (t-1, t+1)"] = [dict(k=1, fn=lambda y, ts: predict_linear(y, 1, w_moving_average(1), ts))]
    candidates["Moving average"] = [dict(k=k, fn=(lambda k: lambda y, ts: predict_linear(y, k, w_moving_average(k), ts))(k)) for k in KS[1:]]
    candidates["Gaussian"] = [dict(k=k, sigma=s, fn=(lambda k, s: lambda y, ts: predict_linear(y, k, w_gaussian(k, s), ts))(k, s))
                              for k in KS[1:] for s in (1.0, 2.0, 3.0) if s <= k]
    candidates["Savitzky-Golay"] = [dict(k=k, deg=d, fn=(lambda k, d: lambda y, ts: predict_linear(y, k, w_savgol(k, d), ts))(k, d))
                                    for k in KS[1:] for d in (2, 3, 4) if d < 2 * k - 1]
    candidates["Median"] = [dict(k=k, fn=(lambda k: lambda y, ts: predict_median(y, k, ts))(k)) for k in KS[1:]]

    # learned linear filter: weights from the train part of both clips
    lin = []
    for k in KS[1:]:
        w = fit_linear(list(Y.values()), k, [tr_ts[n] for n in Y])
        lin.append(dict(k=k, weights=w.round(4).tolist(), fn=(lambda k, w: lambda y, ts: predict_linear(y, k, w, ts))(k, w)))
    candidates["Learned linear filter (ridge regression)"] = lin

    rows, curves = [], {}
    for name, cfgs in candidates.items():
        for c in cfgs:
            c["train"] = score(c["fn"], "train")
        best = min(cfgs, key=lambda c: pooled(c["train"]))
        best["test"] = score(best["fn"], "test")
        curves[name] = [(c["k"], pooled(c["train"])) for c in cfgs if "sigma" not in c and "deg" not in c] or \
                       sorted({c["k"]: min(pooled(d["train"]) for d in cfgs if d["k"] == c["k"]) for c in cfgs}.items())
        rows.append((name, best))

    # MLP: choose k on the validation part of train (inside train_mlp), report test
    mlp_res = {}
    for k in (2, 4, 6):
        net, sc, hist = train_mlp(list(Y.values()), k, [tr_ts[n] for n in Y])
        mlp_res[k] = (min(v for _, v in hist), net, sc, hist)
    kb = min(mlp_res, key=lambda k: mlp_res[k][0])
    _, net, sc, hist = mlp_res[kb]
    mfn = lambda y, ts: predict_mlp(net, sc, y, kb, ts)
    rows.append(("MLP (whole-body window, numpy backprop)", dict(k=kb, fn=mfn, train=score(mfn, "train"), test=score(mfn, "test"),
                                                                 val_loss={k: v[0] for k, v in mlp_res.items()})))

    jres = {}
    for k in (1, 2, 3, 4):
        net2, sc2, hist2 = train_joint_mlp(list(Y.values()), k, [tr_ts[n] for n in Y])
        jres[k] = (min(v for _, v in hist2), net2, sc2, hist2)
    kj = min(jres, key=lambda k: jres[k][0])
    _, net2, sc2, hist2 = jres[kj]
    jfn = lambda y, ts: predict_joint_mlp(net2, sc2, y, kj, ts)
    rows.append(("Per-joint MLP (shared weights = small nonlinear 1D CNN)", dict(k=kj, fn=jfn, train=score(jfn, "train"),
                 test=score(jfn, "test"), val_loss={k: v[0] for k, v in jres.items()})))

    # also the setting actually used in the pipeline: SG window 9 (k=4), order 3
    used = dict(k=4, deg=3, fn=lambda y, ts: predict_linear(y, 4, w_savgol(4, 3), ts))
    used["train"], used["test"] = score(used["fn"], "train"), score(used["fn"], "test")
    rows.append(("Savitzky-Golay, used setting (window 9, order 3)", used))

    # jitter of the hold-out predictions on the test part (how smooth each method's output is)
    out = []
    for name, c in rows:
        jit = {n: jitter_mm(c["fn"](Y[n], te_ts[n])) for n in Y}
        raw_jit = {n: jitter_mm(Y[n][te_ts[n]]) for n in Y}
        out.append({"method": name, **{kk: vv for kk, vv in c.items() if kk not in ("fn",)}, "test_jitter": jit, "raw_test_jitter": raw_jit})
    # reference weights: learned linear filter vs Savitzky-Golay hold-out weights for the same k
    ref = {"savgol_k2_deg2_weights": w_savgol(2, 2).round(4).tolist(), "savgol_k2_deg3_weights": w_savgol(2, 3).round(4).tolist()}
    return out, curves, (hist, hist2), ref


# ------------------------------------------------------------------ part A2: window trade-off of the real filter
def part_a2(Y):
    from scipy.signal import savgol_filter
    res = []
    for win in (5, 7, 9, 11, 15, 21):
        row = {"window": win}
        for n, y in Y.items():
            c, _ = remove_outliers(y)
            sm = savgol_filter(c, win, 3 if win > 5 else 2, axis=0, mode="interp")
            sh = np.linalg.norm(sm - y, axis=2) * 1000
            row[n] = {"jitter": jitter_mm(sm), "shift_median_mm": float(np.median(sh)), "shift_p95_mm": float(np.percentile(sh, 95)),
                      "spike_percent": float((np.linalg.norm(np.diff(sm, axis=0), axis=2) > 0.3).mean() * 100)}
        res.append(row)
    return res


# ------------------------------------------------------------------ part B: outlier detection on synthetic spikes
def part_b(y, rate=0.01):
    """inject spikes (single-frame jumps of 15-60 cm, and 3-frame 'limb swap' bursts) into the Addicted clip"""
    T = len(y)
    z = y.copy()
    truth = np.zeros((T, 33), bool)
    burst = np.zeros((T, 33), bool)
    n = int(rate * T * 33)
    for i in range(n):
        t, j = rng.integers(3, T - 3), rng.integers(0, 33)
        d = rng.normal(size=3); d *= rng.uniform(0.15, 0.6) / np.linalg.norm(d)
        L = 1 if i % 3 else 3
        z[t:t + L, j] += d
        truth[t:t + L, j] = True
        if L == 3:
            burst[t:t + L, j] = True

    def med(seq, ker):
        m = np.stack([[medfilt(seq[:, j, c], ker) for c in range(3)] for j in range(33)])
        return np.transpose(m, (2, 0, 1))

    dets = {}
    v = np.linalg.norm(np.diff(z, axis=0), axis=2)
    vel = np.zeros((T, 33), bool); vel[1:] = v > 0.3
    dets["Velocity > 30 cm/frame"] = vel
    zs = (v - v.mean(0)) / (v.std(0) + 1e-9)
    zz = np.zeros((T, 33), bool); zz[1:] = zs > 3
    dets["Velocity z-score > 3"] = zz
    m7 = med(z, 7)
    mad = med(np.abs(z - m7), 7) * 1.4826
    dets["Hampel (3 x MAD, 7 frames)"] = (np.abs(z - m7) > 3 * mad + 1e-3).any(axis=2)
    for ker in (5, 9):
        dist = np.linalg.norm(z - med(z, ker), axis=2)
        for th in (0.05, 0.10, 0.15, 0.20):
            dets[f"Median distance > {int(th * 100)} cm ({ker} frames)"] = dist > th

    res = []
    for name, d in dets.items():
        tp = (d & truth).sum(); fp = (d & ~truth).sum(); fn = (~d & truth).sum()
        p, r = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
        single, multi = truth & ~burst, burst
        res.append({"method": name, "precision": float(p), "recall": float(r), "f1": float(2 * p * r / max(p + r, 1e-9)),
                    "recall_single": float((d & single).sum() / single.sum()), "recall_burst3": float((d & multi).sum() / multi.sum()),
                    "flagged_percent": float(d.mean() * 100)})
    # error after repair: our remove_outliers (10 cm) vs no removal, measured against the un-spiked clip
    repair = {"spiked_error_mm": float(np.linalg.norm(z - y, axis=2)[truth].mean() * 1000)}
    for ker, th in ((5, 0.10), (9, 0.15)):        # first version vs final setting
        rep, _ = remove_outliers(z, kernel=ker, thresh=th)
        repair[f"after_removal_error_mm_{ker}frames"] = float(np.linalg.norm(rep - y, axis=2)[truth].mean() * 1000)
        repair[f"after_removal_error_mm_{ker}frames_single"] = float(np.linalg.norm(rep - y, axis=2)[truth & ~burst].mean() * 1000)
    return res, repair, int(truth.sum())


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "results"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    Y = {}
    for n, fn in CLIPS.items():
        pts, vis, ids = load_raw_keypoints(os.path.join(ROOT, "data", "raw_keypoints", fn))
        Y[n], _ = fill_missing_frames(pts, ids)

    A, curves, (hist, hist2), ref = part_a(Y)
    A2 = part_a2(Y)
    B, repair, n_inj = part_b(Y["Addicted"])
    json.dump({"part_a_smoothing": A, "part_a_reference_weights": ref, "part_a2_window_tradeoff": A2, "part_b_outliers": B, "part_b_repair": repair, "part_b_injected_joint_frames": n_inj,
               "split": f"train = first {int(TRAIN_RATIO * 100)}% of each clip, test = last {100 - int(TRAIN_RATIO * 100)}%"},
              open(os.path.join(a.out, "method_comparison.json"), "w"), indent=2)

    print(f"{'method':52s} {'k':>3s} | test median err mm (404 / Add) | test jitter (404 / Add)")
    for r in A:
        print(f"{r['method']:52s} {r['k']:3d} | {r['test']['404']['median']:7.2f} / {r['test']['Addicted']['median']:6.2f}"
              f"            | {r['test_jitter']['404']:6.1f} / {r['test_jitter']['Addicted']:5.1f}")
    print("raw test jitter", A[0]["raw_test_jitter"])
    for r in B:
        print(f"{r['method']:40s} P={r['precision']:.2f} R={r['recall']:.2f} F1={r['f1']:.2f} single={r['recall_single']:.2f} burst={r['recall_burst3']:.2f}")
    for r in A2:
        print("SG window", r["window"], {n: {k: round(v, 1) for k, v in r[n].items()} for n in Y})
    print("learned linear weights", [r.get("weights") for r in A if r["method"].startswith("Learned")], ref)
    print("repair", repair, "injected", n_inj)

    # figure: hold-out error vs half-window, and MLP learning curve
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
    for name, cv in curves.items():
        if len(cv) > 1:
            k, e = zip(*cv); ax[0].plot(np.array(k) * 2 + 1, e, "o-", label=name.replace(" (ridge regression)", ""))
    ax[0].set_xlabel("window (frames)"); ax[0].set_ylabel("hold-out error, train part (mm)")
    ax[0].set_title("Smoothing methods: error vs window"); ax[0].legend(fontsize=7); ax[0].grid(alpha=.3)
    tl, vl = zip(*hist)
    ax[1].plot(tl, label="whole-body MLP: train"); ax[1].plot(vl, label="whole-body MLP: validation")
    tl2, vl2 = zip(*hist2)
    ax[1].plot(np.linspace(0, len(tl) - 1, len(tl2)), tl2, "--", label="per-joint MLP: train")
    ax[1].plot(np.linspace(0, len(tl) - 1, len(vl2)), vl2, "--", label="per-joint MLP: validation")
    ax[1].set_yscale("log"); ax[1].set_xlabel("training progress (epochs, rescaled)"); ax[1].set_ylabel("MSE (scaled)")
    ax[1].set_title("MLP learning curves"); ax[1].legend(fontsize=7); ax[1].grid(alpha=.3)
    plt.tight_layout(); plt.savefig(os.path.join(a.out, "method_comparison.png"), dpi=150)


if __name__ == "__main__":
    main()
