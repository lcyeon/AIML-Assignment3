import os
import sys
import time
import argparse
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

from utils.viser_test import PoseViser
from p1_3_post_processing_bonus import load_raw_keypoints, full_pipeline


def suggest_frames(raw_full):
    """frame with the biggest tracking glitch + a typical frame."""
    jump = np.linalg.norm(np.diff(raw_full, axis=0), axis=2).max(axis=1)
    return int(np.argmax(jump)) + 1, len(raw_full) // 2


# camera used for the report figures: front view, slightly above the ground plane,
# so RAW feet (below y=0) and REFINED feet (on y=0) are both visible.
CAMERA = dict(position=(1.0, 0.3, 3.6), look_at=(0.75, 0.25, 0.0), up_direction=(0.0, 1.0, 0.0))


def save_render(server, path, height=600, width=800):
    """wait for a browser client, set the fixed camera and save the rendered frame."""
    print("waiting for a browser client ...")
    while not server.get_clients():
        time.sleep(0.5)
    time.sleep(3.0)                                   # let the client receive the scene
    cam = list(server.get_clients().values())[0].camera
    cam.position = CAMERA["position"]
    cam.look_at = CAMERA["look_at"]
    cam.up_direction = CAMERA["up_direction"]         # set last (setting it first can break the view)
    time.sleep(1.0)
    from PIL import Image
    Image.fromarray(cam.get_render(height=height, width=width)).save(path)
    print(f"saved {path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("npz")
    ap.add_argument("--frame", type=int, default=None)
    ap.add_argument("--offset", type=float, default=1.5)
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--save", default=None, help="with --frame: set the fixed camera and save the render to this path")
    args = ap.parse_args()

    raw, vis, ids = load_raw_keypoints(args.npz)
    st = full_pipeline(raw, ids)
    raw_full, refined = st["filled"], st["corrected"]
    glitch, typical = suggest_frames(raw_full)
    print(f"frames: {len(raw_full)} | suggested screenshot frames: glitch={glitch}, typical={typical}")

    viewer = PoseViser(fps=args.fps)
    if args.frame is None:
        viewer.play_two_sequences(raw_full, refined, offset=args.offset)
    else:
        viewer._init_dual_handles(offset=args.offset)
        viewer._update_dual_frame(raw_full[args.frame], refined[args.frame])
        print(f"Frame {args.frame} frozen. Open the viser URL above (Ctrl+C to quit)")
        if args.save:
            save_render(viewer.server, args.save)
        else:
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                pass
