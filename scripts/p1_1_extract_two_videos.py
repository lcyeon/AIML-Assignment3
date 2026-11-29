"""
Assignment 3 - Data Acquisition (two videos: one complex dance, one simple dance)

This file does NOT change the provided p1_create_raw_keypoints.py; it only imports its two functions
(download_youtube, extract_3d_keypoints) and runs them for our two videos.

run:  python scripts/p1_1_extract_two_videos.py
out :  data/raw_videos/*.mp4  and  data/raw_keypoints/<tag>_<title>.npz   (one npz per video)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from p1_create_raw_keypoints import download_youtube, extract_3d_keypoints, RAW_KEYPOINT_DIR

VIDEOS = {
    "videoA": "https://www.youtube.com/shorts/DV_8poz7Zk8",
    "videoB": "https://www.youtube.com/shorts/ccSWxLdfhBw",
}

if __name__ == "__main__":
    for tag, url in VIDEOS.items():
        video_path, name = download_youtube(url)
        extract_3d_keypoints(video_path, RAW_KEYPOINT_DIR, f"{tag}_{name}")
    print("Done. Check data/raw_keypoints/ (2 new .npz files).")
