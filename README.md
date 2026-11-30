# AI & Machine Learning — Assignment 3: 3D Motion Data Post-Processing

MediaPipe BlazePose로 춤 영상 2개(복잡한 안무 **404**, 단순한 안무 **Addicted**)에서 3D world landmark를 추출하고,
raw 데이터의 문제를 지표로 확인한 뒤 **제공된 높이 보정 + 추가(Bonus) 후처리**로 개선한 과정입니다.
두 영상 모두 0.7배속 거울모드 튜토리얼이라 촬영 조건은 같고 안무 복잡도만 다릅니다.

> 과제 요구("Modify p1_2_post_processing.py")대로 **`scripts/p1_2_post_processing.py`를 수정**했습니다. 바뀐 곳마다 `[수정]` 주석을 달았고,
> 원본은 `scripts/p1_2_post_processing_original.py`로 보존했습니다. `p1_create_raw_keypoints.py`와 `utils/viser_test.py`는 수정하지 않았습니다.

## 폴더 구성

| 경로 | 내용 |
|---|---|
| `scripts/p1_create_raw_keypoints.py` | (제공) YouTube 다운로드 + BlazePose 추출 |
| `scripts/p1_2_post_processing.py` | **(제공 → 수정)** 보간 → 튐 제거 → Gaussian 평활화 → 높이 보정. `[수정]` 주석 참고 |
| `scripts/p1_2_post_processing_original.py` | (제공) 수정 전 원본, 비교용 |
| `utils/viser_test.py` | (제공) Viser 시각화 |
| `scripts/p1_1_extract_two_videos.py` | 두 영상 추출 (제공 함수 재사용) |
| `scripts/p1_3_post_processing_bonus.py` | 수정한 p1_2의 함수를 불러와 raw / 제공 방법 / 수정본의 지표와 그림을 만듦 (`summary.json`) |
| `scripts/p1_4_viser_compare.py` | Viser에서 raw(왼쪽) vs 후처리(오른쪽) 비교, `--frame`/`--save`로 캡처 |
| `scripts/p1_5_export_unity_csv.py` | Unity용 CSV 4개 (404·Addicted × raw·final) |
| `scripts/p1_6_experiments.py` | 실험 A–E: 필터 종류, 튐 제거, 커널 크기, 필터 학습(선형 회귀·MLP), Raw → MLP → 정답 |
| `data/raw_keypoints/k404.npz`, `addicted.npz` | 추출된 raw keypoints (p1_1 결과 파일 이름만 짧게 바꿈) |
| `report/results2/` | 지표(`summary.json`), 실험 A–E(`experiments.json`, `exp_ABC.png`, `exp_B.png`, `exp_DE.png`), 그림, 최종 CSV |
| `report/viser/` | Viser 캡처 4장 |
| `scripts/p1_7_skeleton_video.py`, `report/skeleton_*.mp4` | 노래 하이라이트 구간 스켈레톤 비교 영상(원본 / 교수님 방법 / 내 방법, 추가 평활화 없음) |
| `report/unity/`, `unity/A3UnityCapture.cs` | Unity 캡처(raw vs final)와 캡처용 에디터 스크립트 |
| `report/build_pptx.py`, `report/out_ko_full.pptx`, `out_ko_4.pptx` | 발표 슬라이드 생성 코드와 결과 (표지 포함 6장 / 내용 4장). 슬라이드의 모든 숫자는 JSON에서 읽음 |

## 실행

```bash
conda env create -f environment.yml   # 또는: pip install -r requirements.txt
```

```bash
# 1) (선택) 영상 다운로드 + keypoint 추출 → data/raw_keypoints/videoA_*.npz, videoB_*.npz
python scripts/p1_1_extract_two_videos.py

# 2) 수정한 후처리 실행 → data/processed/ (raw, 제공 방법, 수정본 npy + Unity CSV). --viser를 붙이면 raw vs 수정본 재생
python scripts/p1_2_post_processing.py

# 2-1) 지표 + 그림 (report/results2/summary.json 과 동일하게 재현됨)
python scripts/p1_3_post_processing_bonus.py data/raw_keypoints/k404.npz data/raw_keypoints/addicted.npz --out results

# 3) Viser 비교 (브라우저로 viser가 출력한 주소, 기본 http://localhost:8080 접속)
python scripts/p1_4_viser_compare.py data/raw_keypoints/addicted.npz                       # 전체 재생
python scripts/p1_4_viser_compare.py data/raw_keypoints/addicted.npz --frame 1493 --save addicted_glitch.png

# 4) 실험 A–E (시드 0·1·2 고정, 약 2분) → results/experiments.json, exp_*.png
python scripts/p1_6_experiments.py --out results

# 5) Unity CSV (Bonus)
python scripts/p1_5_export_unity_csv.py --out unity_csv

# 6) 슬라이드 다시 만들기 (report 폴더에서)
cd report && python build_pptx.py full out_ko_full.pptx
```

## p1_2_post_processing.py에서 수정한 부분

| 위치 | 원본 | 수정 | 이유 |
|---|---|---|---|
| `load_frame_ids` (추가) | 없음 | 검출된 프레임 번호를 읽음 | 사람을 못 찾은 프레임은 npz에 없어서, 번호를 알아야 빈 곳을 찾을 수 있음 |
| `fill_missing_frames` (추가) | 없음 | 빈 프레임을 앞뒤 값 사이 직선으로 채움 | 빠진 프레임만큼 시간축이 줄어 재생이 빨라짐 |
| `remove_outliers` (추가) | 없음 | 9프레임 중앙값과 15 cm 넘게 다르면 튐으로 보고 보간 | 평활화만 하면 튐이 주변 프레임으로 퍼짐 (실험 A, B) |
| `gaussian_kernel`, `smooth_kernel`, `smooth_gaussian` (추가) | 없음 | Gaussian 커널 7프레임으로 평활화 | 원본은 떨림을 줄이지 못함 (실험 A, C) |
| `create_refined_target` (추가) | 없음 | ① → ② → ③ → ④ 원본 높이 보정 순서로 실행 | 발 높이도 떨리므로 먼저 정리한 뒤 바닥을 정해야 안정적 |
| `main` 2단계 | `create_height_corrected_target(raw_seq)` | `create_refined_target(...)`, 원본 결과는 `_target_provided.npy`로 따로 저장 | 수정본을 정답(target)으로 쓰고 원본과 비교 |
| `main` 시각화 | 특정 파일 경로를 직접 적어 raw만 재생 | `--viser` 옵션으로 raw vs 수정본 나란히 재생 | 레포에 없는 파일 경로라 실행 오류 |

`load_raw_keypoints`, `create_height_corrected_target`, `export_unity_csv`는 원본 그대로입니다.

## 후처리 파이프라인

1. **누락 프레임 보간** (Bonus) — 선형 보간으로 시간축 복원
2. **튐 제거** (Bonus) — 9프레임 중앙값과 15 cm 이상 차이 나면 튐으로 보고 앞뒤 값으로 보간
3. **평활화** (Bonus) — Gaussian 커널 7프레임(σ = 1.5프레임)
4. **높이 보정** (제공 방법) — 프레임마다 가장 낮은 발을 y = 0으로

## 기법을 어떻게 골랐나: 실험 A–E (`scripts/p1_6_experiments.py` → `report/results2/experiments.json`, `exp_*.png`)

모든 선택은 실험 결과로 정했습니다. 비교 기준(베이스라인)은 제공 방법(프레임별 높이 보정)입니다.
학습이 들어가거나 무작위가 있는 실험은 시드 0·1·2의 평균 ± 표준편차입니다.

**사용한 용어**
- **필터(커널):** 주변 프레임 값에 가중치를 곱해 더하는 1D 필터입니다(6주차 필터를 시간 축에 적용).
  - 이동평균: 모든 가중치가 같습니다.
  - Gaussian: 가까운 프레임일수록 큰 가중치를 줍니다(종 모양, 크기 7이면 σ = 1.5프레임).
  - 중앙값: 주변 값을 정렬해 가운데 값을 씁니다.
- **떨림(jitter):** 관절 가속도의 평균(mm/frame²)입니다. 프레임 간 위치 변화의 변화량이라 클수록 떨립니다.
- **튀는 값:** 한 프레임에 30 cm 넘게 움직인 관절-프레임의 비율입니다.
- **원본과의 차이:** 후처리 전후 관절 위치 차이의 중앙값(mm)입니다. 너무 크면 실제 동작까지 바꾼 것입니다.

| 실험 | 가설 | 결과 | 결정 |
|---|---|---|---|
| **A** 어떤 필터? (크기 9) | 시간 축 필터로 떨림이 줄어든다 | 404 떨림 138 → 이동평균 15, Gaussian 13, 중앙값 42(튐 0.87% 남음). 50 cm 튐 하나에 Gaussian을 쓰면 7프레임에 퍼지고 10 cm 남음(중앙값은 0) | 평활화 전에 튐부터 지워야 함 → B |
| **B** 튐을 먼저 지우면? | 튐을 찾아 보간으로 고친 뒤 평활화하면 퍼지지 않는다 | 정답을 아는 상황을 만들려고 Addicted에 15–60 cm 가짜 튐(1프레임 / 3프레임 연속)을 넣고 비교. 3프레임 연속 튐 검출 / 남은 오차: 속도 30 cm 규칙 24% / 231 mm, 5프레임 중앙값 4% / 229 mm(5개 중 3개가 틀리면 가운데 값도 틀림), **9프레임 중앙값·15 cm 95% / 27 mm**. 10 cm는 오차 21 mm지만 정상 값을 잘못 고친 비율이 2.2%(15 cm는 1.1%) | 9프레임 중앙값, 15 cm. 실제 404 떨림: Gaussian만 21 → 튐 제거 후 14 |
| **C** 커널 크기는? (3–21) | 크기 9는 임의 값이다 | 크기를 키우면 떨림은 줄지만 실제 동작도 뭉개짐. 규칙 "두 영상 모두 튐 0% 중 원본 변화가 가장 작은 것": Gaussian 7 (15.9 mm), Moving average 5 (18.1), Gaussian 9 (20.6) | **Gaussian 7프레임** |
| **D** 필터 값을 학습하면? (6주차: CNN은 필터를 학습) | 학습한 필터가 사람이 정한 Gaussian보다 낫다 | 정답이 없어서 데이터로 회귀 문제를 만듦: 입력 = 주변 6프레임, 정답 = 가운데 가린 프레임(앞 70% 학습, 뒤 30% 테스트). 오차 mm(404 / Addicted): Gaussian 29.7 / 8.0, 선형 회귀(2주차) 22.8 / 6.2, MLP 가중치 공유(6주차 weight sharing) 25.6 ± 0.7 / 7.4 ± 0.1, MLP 전신 43.4 ± 0.2 / 14.3 ± 0.2. 선형 회귀는 바로 옆 프레임 가중치 0.448, 0.447 = 옆 프레임 복사라 결과 떨림 53(Gaussian 33). 정답이 raw라서 잡음까지 배움. 전신 MLP는 파라미터 177,763개 vs 학습 샘플 2,357개로 과적합 | 학습 없이 설명 가능한 Gaussian 유지 |
| **E** Raw → MLP → 정답 (9주차 53쪽) | 후처리 결과를 정답으로 학습한 MLP가 처음 보는 영상도 정제한다 | 한 영상으로 학습, 다른 영상으로 테스트. 오차 mm(Addicted→404 / 404→Addicted): 제공 방법 67 / 14, E1 포즈 전체 출력 236 ± 18 / 85 ± 1, E2 '고칠 양'만 출력 57 ± 1 / 22 ± 0. 같은 영상 검증은 7.2 mm → 새 영상에 일반화 실패. 404의 가장 빠른 10% 프레임 96 mm vs 느린 50% 41 mm | 영상 2개로는 학습 모델이 규칙 기반을 대체하지 못함 |

## 주요 결과 (`report/results2/summary.json`)

| 지표 | 404 raw | 404 최종 | Addicted raw | Addicted 최종 |
|---|---|---|---|---|
| 떨림 (mm/frame²) | 136.4 | 14.6 | 28.4 | 5.3 |
| 튀는 값 (>30 cm/frame, %) | 6.93 | 0.00 | 0.47 | 0.00 |
| 가장 낮은 발 y (m) | -0.749 | 0.000 | -0.798 | 0.000 |
| 뼈 길이 CV (%) | 17.1 | 19.1 | 13.4 | 13.5 |
| 원본과의 차이 (mm, 평균/중앙) | – | 65.4 / 26.2 | – | 13.4 / 5.5 |

- 복잡한 404가 raw 떨림·튀는 값이 훨씬 크고, 같은 후처리에서도 원본과의 차이(피크 손실)가 더 큽니다.
- **같은 프레임 비교 (`report/results2/failure_cases.png`, 원본 영상 → 추출 → 후처리 → Unity):**
  404 #93은 BlazePose가 팔을 좌우 바꿔 잡은 추출 오류라 후처리로 못 고침. 404 #200은 스켈레톤은 맞지만
  제공 Unity 코드가 팔 뼈의 방향만 맞추고 비틀림·손목은 반영하지 않아 팔이 꺾여 보임. Addicted #1493은 raw 오류를 후처리가 고침.
  좌우 교체 교정(직전 프레임과 더 가까우면 왼팔·오른팔을 바꿈)도 시도했지만, #93은 고쳐진 반면 404에서 147프레임을 연쇄로 잘못 바꿔
  뼈 길이 CV가 17.1%에서 22.0%로 나빠져 채택하지 않았습니다. 제대로 고치려면 뼈 길이와 영상 속 2D 위치를 함께 보는 방법이 필요합니다.
- **언제 실패하나:** ① 좌우 뒤바뀜 — 뼈 길이 CV가 줄지 않음(필터는 시간 축만 봄) ② 5프레임 이상 이어진 오류는 9프레임 중앙값이 정상으로 봄
  ③ 404는 관절-프레임 13%가 측정이 아닌 보간값 ④ 정답 데이터 없이 지표로만 평가, 30 fps 가정, 영상 2개, 골반 고정 ⑤ 학습 기반(E)은 새 영상·빠른 동작에서 실패

## Unity (Bonus)

1. `python scripts/p1_5_export_unity_csv.py --out <UnityProject>/Assets/Data/A3_csv` → CSV 4개 (404·Addicted × raw·final)
2. 수동 재생: BlazePose 장면의 BlazeDataExtraction Inspector에서 *Load CSV File Directory → index 0..3 → Import CSV → reset & play animation*
3. 자동 캡처: `unity/A3UnityCapture.cs`를 Unity 프로젝트의 `Assets/Editor/`에 넣고 메뉴 **A3 → Capture in Play Mode**.
   제공된 재생 코드(BlazeDataExtraction의 FixedUpdate → Feed)를 그대로 쓰고, Viser와 같은 프레임(404 #93·#365, Addicted #1493·#1625)을 Main Camera로 저장합니다.
   제공된 Unity 스크립트는 수정하지 않았습니다.
   메뉴 **A3 → Capture 10 s video frames**는 404 프레임 2–301, Addicted 1400–1699(각 10초, 300프레임)를 한 장씩 저장합니다.
4. 결과: `report/unity/unity_404.mp4`, `unity_addicted.mp4` (10초 영상, 왼쪽 raw / 오른쪽 final, 슬라이드 5에 삽입)와 사진 `unity_404.png`, `unity_addicted.png`.
   raw는 골반이 원점이라 캐릭터가 바닥 아래로 꺼지고, final은 바닥 위에서 동작합니다.

제공된 Unity 로더는 CSV를 불러올 때 ±2프레임 이동평균을 한 번 더 적용하므로, Unity에서 보이는 raw도 약간 평활화되어 있습니다.
