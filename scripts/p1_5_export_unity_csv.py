import os
import sys
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from p1_3_post_processing_bonus import load_raw_keypoints, full_pipeline, export_unity_csv

CLIPS = [("404", "k404.npz"), ("addicted", "addicted.npz")]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "unity_csv"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    k = 1
    for tag, fn in CLIPS:
        raw, vis, ids = load_raw_keypoints(os.path.join(ROOT, "data", "raw_keypoints", fn))
        final = full_pipeline(raw, ids)["corrected"]
        for kind, motion in (("raw", raw), ("final", final)):
            path = os.path.join(args.out, f"{k}_{tag}_{kind}.csv")
            export_unity_csv(motion, path)
            print(f"saved {path}  ({motion.shape[0]} frames)")
            k += 1
