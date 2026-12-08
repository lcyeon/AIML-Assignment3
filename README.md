# Assignment 3 - 3D Motion Data Post-Processing

춤 영상 2개에서 MediaPipe로 3D 관절 좌표를 뽑고, 데이터에 있는 문제를 찾아서 후처리로 고쳐 봤습니다.

- **404 (KiiiKiii)**: 빠르고 복잡한 안무
- **Addicted (JISOO)**: 느리고 단순한 안무

둘 다 0.7배속 거울모드 튜토리얼 영상이라 촬영 조건은 비슷하고 안무 난이도만 달라서, 복잡한 동작일수록 데이터 오류가 더 많은지도 같이 비교했습니다.

과제 안내대로 `scripts/p1_2_post_processing.py`를 직접 수정했고, 원본은 `p1_2_post_processing_original.py`로 남겨 두었습니다.

## 1. 설치

Python 3.11에서 실행했습니다.

```bash
pip install -r requirements.txt
```

## 2. 실행 방법

원본 영상은 올리지 않았고 추출한 keypoint 파일(`data/raw_keypoints/`)만 올렸습니다. 그래서 2단계부터 실행하면 됩니다.

```bash
# 1단계 (영상이 있을 때만) 영상 다운로드 + keypoint 추출
python scripts/p1_1_extract_two_videos.py

# 2단계: 수정한 후처리 실행 → data/processed/
python scripts/p1_2_post_processing.py

# 3단계: 전후 비교 지표와 그래프 → results/summary.json
python scripts/p1_3_post_processing_bonus.py data/raw_keypoints/k404.npz data/raw_keypoints/addicted.npz --out results

# 4단계: 방법을 고르기 위한 실험 A~E (회귀, MLP 학습 포함, 약 2분) → results/experiments.json
python scripts/p1_6_experiments.py --out results
```

## 3. 결과 확인 (시각화)

```bash
# Viser로 raw(왼쪽)와 후처리 결과(오른쪽)를 같이 재생
python scripts/p1_2_post_processing.py --viser

# 원본 / 교수님 방법 / 내 방법 스켈레톤 비교 영상 (노래 하이라이트 10초)
python scripts/p1_7_skeleton_video.py --clip k404 --start 0 --frames 300 --out results/skeleton_404.mp4
python scripts/p1_7_skeleton_video.py --clip addicted --start 660 --frames 300 --step 2 --src_fps 60 --out results/skeleton_addicted.mp4

# Unity에서 재생할 CSV 만들기
python scripts/p1_5_export_unity_csv.py --out unity_csv
```

만들어 둔 결과는 `results/` 폴더에 있습니다. (`viser/` 캡처, `skeleton_*.mp4`, `unity/` 영상과 사진, 그래프)

## 4. 결과 요약

| | 404 raw | 404 후처리 | Addicted raw | Addicted 후처리 |
|---|---|---|---|---|
| 떨림 (mm/frame²) | 136.4 | 14.6 | 28.4 | 5.3 |
| 튀는 값 (%) | 6.93 | 0.00 | 0.47 | 0.00 |
| 발 높이 (m) | -0.75 | 0.00 | -0.80 | 0.00 |

- 교수님이 주신 높이 보정만 하면 발은 바닥에 붙지만 떨림이랑 튀는 값은 그대로였습니다.
- 후처리를 추가해서 떨림은 404에서 89%, Addicted에서 81% 줄었고 튀는 값은 둘 다 없어졌습니다.
- 404가 처음부터 오류가 훨씬 많았고, 고치면서 원래 동작에서 바뀐 정도도 더 컸습니다. (평균 65 mm vs 13 mm)

## 무엇을 바꿨나 (p1_2_post_processing.py)

원래 코드는 프레임마다 가장 낮은 발을 바닥(y=0)에 맞추는 높이 보정만 했습니다. 여기에 아래 단계를 앞에 추가했습니다.

1. **빠진 프레임 채우기** (`fill_missing_frames`): 사람을 못 찾은 프레임은 앞뒤 값 사이를 직선으로 채웠습니다.
2. **튀는 값 지우기** (`remove_outliers`): 앞뒤 9프레임의 중앙값과 15 cm 넘게 차이 나면 튄 값으로 보고 다시 채웠습니다.
3. **떨림 줄이기** (`smooth_gaussian`): 주변 7프레임에 가우시안 가중치를 곱해서 평균 냈습니다.
4. **높이 보정** (원래 함수 그대로): 위에서 정리한 다음에 바닥을 맞췄습니다.

원래 함수(`load_raw_keypoints`, `create_height_corrected_target`, `export_unity_csv`)는 바꾸지 않았습니다.

## 왜 이렇게 했나 (실험 A~E)

- **A. 어떤 필터를 쓸까?** 이동평균, 가우시안, 중앙값을 비교했더니 가우시안이 떨림을 잘 줄였습니다. 그런데 튄 값이 있으면 그게 주변 프레임으로 번졌습니다.
- **B. 튄 값을 먼저 지우면?** 일부러 가짜 튐을 넣고 찾아봤습니다. 처음에 쓴 5프레임 중앙값은 3프레임 연속으로 튄 경우를 거의 못 찾았고(4%), 9프레임으로 늘리니 95%를 찾았습니다.
- **C. 몇 프레임으로 평균 낼까?** 3~21프레임을 비교해서, 튀는 값이 다 없어지면서 원래 동작을 가장 덜 바꾸는 7프레임을 골랐습니다.
- **D. 필터를 학습시키면 더 나을까?** 선형 회귀와 MLP로 필터를 학습시켜 봤는데, 옆 프레임을 그대로 따라 하거나 과적합돼서 가우시안보다 낫지 않았습니다.
- **E. 후처리 결과로 MLP를 학습시키면?** 같은 영상에서는 잘 맞췄지만 다른 영상에서는 크게 틀렸습니다. 영상 2개로는 데이터가 부족했습니다.

자세한 숫자는 `results/experiments.json`과 `results/exp_*.png`에 있습니다.

## 한계

- 왼팔과 오른팔이 바뀌어 잡히는 오류는 못 고쳤습니다. 바꿔 보는 방법도 시도했는데 오히려 더 나빠져서 쓰지 않았습니다.
- Unity에서 보면 팔이 좀 어색한데, Unity 코드가 팔 방향만 맞추고 비틀림은 반영하지 않아서 그렇습니다.
- Unity 로더가 데이터를 불러올 때 자체적으로 평균을 한 번 더 내서, Unity에서는 raw도 꽤 부드럽게 보입니다. 떨림 차이는 스켈레톤 비교 영상에서 더 잘 보입니다.
- 정답 데이터가 없어서 지표로만 평가했고, 404는 30 fps, Addicted는 60 fps라 프레임 단위 수치를 그대로 비교하기는 어렵습니다.

## Unity

`p1_5_export_unity_csv.py`로 만든 CSV를 Unity 프로젝트 `Assets/Data/A3_csv`에 넣고, BlazePose 장면에서 Inspector의 *Load CSV File Directory → Import CSV → reset & play animation*으로 재생했습니다.
캡처는 `unity/A3UnityCapture.cs`를 `Assets/Editor/`에 넣고 메뉴의 A3에서 했습니다.
