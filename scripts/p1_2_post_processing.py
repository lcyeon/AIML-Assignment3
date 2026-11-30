import os
import numpy as np
import pandas as pd
from glob import glob
import os, sys
from scipy.signal import medfilt     # [수정] 튐 제거에 쓰는 중앙값 계산
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from utils.viser_test import PoseViser

RAW_KEYPOINTS_DIR = os.path.join(ROOT, "data", "raw_keypoints")
OUT_DIR = os.path.join(ROOT, "data", "processed")

os.makedirs(OUT_DIR, exist_ok=True)

# =====================================================================================
# [수정 요약]  원본: raw -> 높이 보정(create_height_corrected_target)
#              수정: raw -> ① 빠진 프레임 보간 -> ② 튐 제거 -> ③ Gaussian 평활화 -> ④ 높이 보정(원본 함수 그대로)
#   왜: 원본 높이 보정은 발을 y=0으로 맞추지만 떨림(404: 136 mm/frame²)과 튀는 값(6.9%)은 그대로 남는다.
#   각 단계의 설정값(9프레임, 15 cm, 커널 7)은 scripts/p1_6_experiments.py의 실험 B, C 결과로 정했다.
#   원본 함수(load_raw_keypoints, create_height_corrected_target, export_unity_csv)는 바꾸지 않았다.
#   원본 파일: scripts/p1_2_post_processing_original.py
# =====================================================================================


def load_raw_keypoints(npz_path):
    """Load BlazePose raw data (T,33,3)."""
    data = np.load(npz_path, allow_pickle=True)["data"]
    df = pd.DataFrame(data, columns=["frame","landmark","x","y","z","visibility"])

    pts_seq = []

    for f, group in df.groupby("frame"):
        group = group.sort_values("landmark")
        pts = group[["x","y","z"]].values  # (33,3)
        pts_seq.append(pts)

    return np.array(pts_seq)   # (T,33,3)


# [수정] 추가: 프레임 번호도 함께 읽기 (사람을 못 찾은 프레임은 npz에 아예 없어서, 번호를 알아야 빈 곳을 찾을 수 있음)
def load_frame_ids(npz_path):
    data = np.load(npz_path, allow_pickle=True)["data"]
    return np.unique(data[:, 0].astype(int))     # (T,) 실제로 검출된 프레임 번호


def create_height_corrected_target(raw_seq):
    """
    raw_seq: (T,33,3)
    Return target height corrected (T,33,3)
    """

    seq = raw_seq.copy()

    # BlazePose foot joints
    LEFT_FOOT = 31
    RIGHT_FOOT = 32

    # 모든 프레임에서 발의 y값 중 최소값 → ground level
    foot_y = np.minimum(seq[:, LEFT_FOOT, 1], seq[:, RIGHT_FOOT, 1])

    # reshape to (T,1) → broadcast to (T,33)
    frame_ground = foot_y[:, None]

    # 전체 시퀀스를 ground=0으로 맞춤
    seq[:, :, 1] -= frame_ground

    # 땅 아래(-)로 떨어지지 않게 clamp
    seq[:, :, 1] = np.maximum(seq[:, :, 1], 0)

    return seq


# -------------------------------------------------------------------------------------
# [수정] 추가 ①: 빠진 프레임 보간
#   사람을 못 찾은 프레임이 빠지면 시간축이 줄어 재생이 빨라진다(404: 3프레임).
#   0..N-1 프레임을 다시 만들고, 빈 프레임은 앞뒤 값 사이를 직선으로 채운다(선형 보간).
# -------------------------------------------------------------------------------------
def fill_missing_frames(pts, frame_ids):
    full = np.arange(frame_ids.min(), frame_ids.max() + 1)
    out = np.empty((len(full), 33, 3))
    for j in range(33):
        for c in range(3):
            out[:, j, c] = np.interp(full, frame_ids, pts[:, j, c])
    return out, full


# -------------------------------------------------------------------------------------
# [수정] 추가 ②: 튀는 값(glitch) 제거
#   관절마다 주변 9프레임 값을 정렬한 가운데 값(중앙값)을 구하고, 실제 값이 그보다 15 cm 넘게 멀면 튐으로 본다.
#   튐으로 본 프레임은 앞뒤 정상 프레임 사이를 직선으로 채운다.
#   중앙값은 주변 몇 프레임이 틀려도 잘 안 변해서 튐을 찾는 기준으로 쓴다.
#   9프레임 / 15 cm: 실험 B (5프레임은 3프레임 연속 튐을 4%만 찾음, 9프레임은 95%)
# -------------------------------------------------------------------------------------
def remove_outliers(seq, kernel=9, thresh=0.15):
    out = seq.copy()
    med = np.stack([[medfilt(seq[:, j, c], kernel) for c in range(3)] for j in range(33)], axis=0)   # (33,3,T)
    med = np.transpose(med, (2, 0, 1))                                                               # (T,33,3)
    bad = np.linalg.norm(seq - med, axis=2) > thresh                                                 # (T,33) 튐 표시
    t = np.arange(len(seq))
    for j in range(33):
        if bad[:, j].any() and (~bad[:, j]).sum() > 2:
            for c in range(3):
                out[bad[:, j], j, c] = np.interp(t[bad[:, j]], t[~bad[:, j]], seq[~bad[:, j], j, c])
    return out, float(bad.mean())        # 고친 결과, 튐으로 본 관절-프레임 비율


# -------------------------------------------------------------------------------------
# [수정] 추가 ③: Gaussian 평활화 (떨림 제거)
#   6주차 필터처럼 커널을 시간 축으로 밀면서 주변 프레임에 가중치를 곱해 더한다.
#   가중치 = exp(-k² / 2σ²) (가까운 프레임일수록 큼, 합 = 1). 크기 7 → σ = 1.5프레임.
#   크기 7: 실험 C (두 영상 모두 튀는 값 0%인 설정 중 원본을 가장 덜 바꿈)
# -------------------------------------------------------------------------------------
def gaussian_kernel(size):
    k = np.arange(size) - size // 2
    sigma = (size - 1) / 4
    w = np.exp(-k ** 2 / (2 * sigma ** 2))
    return w / w.sum()


def smooth_kernel(seq, kernel):
    """out[t] = sum_k w[k] * seq[t + k]  (처음/끝은 첫/마지막 프레임을 반복해서 채움)"""
    r = len(kernel) // 2
    pad = np.concatenate([np.repeat(seq[:1], r, axis=0), seq, np.repeat(seq[-1:], r, axis=0)], axis=0)
    return sum(w * pad[i:i + len(seq)] for i, w in enumerate(kernel))


def smooth_gaussian(seq, size=7):
    return smooth_kernel(seq, gaussian_kernel(size))


# -------------------------------------------------------------------------------------
# [수정] 추가: 전체 파이프라인  ① 보간 -> ② 튐 제거 -> ③ 평활화 -> ④ 높이 보정(원본 함수)
#   높이 보정을 맨 마지막에 하는 이유: 발 높이도 떨리고 튀므로, 먼저 정리한 뒤 바닥을 정해야 바닥이 안정적이다.
# -------------------------------------------------------------------------------------
def create_refined_target(raw_seq, frame_ids, size=7):
    filled, _ = fill_missing_frames(raw_seq, frame_ids)
    cleaned, outlier_ratio = remove_outliers(filled)
    smooth = smooth_gaussian(cleaned, size)
    corrected = create_height_corrected_target(smooth)
    return {"filled": filled, "cleaned": cleaned, "smooth": smooth, "corrected": corrected,
            "outlier_ratio": outlier_ratio}


def export_unity_csv(motion, output_path):
    """
    motion: (T, 33, 3)
    Export Unity-compatible CSV.
    """

    T, n_landmarks, _ = motion.shape

    rows = []

    for t in range(T):
        for landmark in range(n_landmarks):

            x, y, z = motion[t, landmark]

            rows.append([
                t,
                landmark,
                float(x),
                float(y),
                float(z),
                1.0
            ])

    df = pd.DataFrame(
        rows,
        columns=[
            "frame",
            "landmark",
            "x",
            "y",
            "z",
            "visibility"
        ]
    )

    # 문자열 경로 처리
    output_path = os.path.abspath(output_path)

    os.makedirs(
        os.path.dirname(output_path),
        exist_ok=True
    )

    df.to_csv(
        output_path,
        index=False,
        encoding="utf-8"
    )

    print(f"Unity CSV saved: {output_path}")
    print(f"Frames: {T}")
    print(f"Landmarks: {n_landmarks}")
    print(f"Total rows: {len(df)}")

def main():
    paths = glob(f"{RAW_KEYPOINTS_DIR}/*.npz")
    print(f"Found {len(paths)} raw keypoint files")

    for path in paths:
        base = os.path.basename(path).replace(".npz", "")

        # -------------------------------
        # 1) Load raw BlazePose sequence
        # -------------------------------
        raw_seq = load_raw_keypoints(path)      # (T,33,3)
        raw_out_path = os.path.join(OUT_DIR, f"{base}_raw.npy")
        np.save(raw_out_path, raw_seq)
        print(f"Saved raw → {raw_out_path}")

        # ---------------------------------------
        # 2) Create height-corrected target (GT)
        # ---------------------------------------
        # [수정] 원본: target_seq = create_height_corrected_target(raw_seq)
        #        수정: 보간 -> 튐 제거 -> Gaussian 평활화 -> 높이 보정 (create_refined_target)
        #        원본 방법의 결과도 비교용으로 _target_provided.npy에 저장
        np.save(os.path.join(OUT_DIR, f"{base}_target_provided.npy"), create_height_corrected_target(raw_seq))
        refined = create_refined_target(raw_seq, load_frame_ids(path))
        target_seq = refined["corrected"]
        print(f"[{base}] glitches fixed: {refined['outlier_ratio'] * 100:.2f}% of joint-frames")
        target_out_path = os.path.join(OUT_DIR, f"{base}_target.npy")
        np.save(target_out_path, target_seq)
        print(f"Saved target → {target_out_path}")

        OUTPUT_PATH = (
                os.path.join(OUT_DIR,
                f"{base}_target.csv")
            )
        export_unity_csv(target_seq,OUTPUT_PATH)

    print("\nDone processing all keypoint files.")

    # IF you want to visualize the output
    # [수정] 원본은 특정 파일(ILLIT) 경로를 직접 적어 raw만 재생했다.
    #        수정: --viser 옵션을 주면 마지막으로 처리한 영상의 raw(왼쪽)와 수정 결과(오른쪽)를 나란히 재생
    if "--viser" in sys.argv:
        vis = PoseViser(fps=30)
        vis.play_two_sequences(refined["filled"], target_seq, offset=1.5)


if __name__ == "__main__":
    main()
