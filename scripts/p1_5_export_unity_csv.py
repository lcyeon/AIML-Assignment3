"""
Assignment 3 - Bonus: Unity CSVs (raw vs final) for the provided BlazePose scene

Writes 4 files in the format the Unity loader reads (frame, landmark, x, y, z, visibility; 33 rows per frame):
  1_404_raw.csv  2_404_final.csv  3_addicted_raw.csv  4_addicted_final.csv
  raw   = detected BlazePose world landmarks as extracted (no post-processing)
  final = interpolation -> outlier removal -> Gaussian smoothing -> provided height correction (p1_3 full_pipeline)

usage:  python scripts/p1_5_export_unity_csv.py [--out unity_csv]
Copy the folder into the Unity project (e.g. Assets/Data/A3_csv), then in the BlazeDataExtraction Inspector:
"CSV Loader: Load CSV File Directory" -> pick the folder -> index 0..3 -> "Import CSV" -> "reset & play animation".
Note: the provided Unity loader applies its own +-2 frame moving average on import.
"""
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
