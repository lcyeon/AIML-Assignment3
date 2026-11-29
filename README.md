# AI & Machine Learning — Assignment 3: 3D Motion Data Post-Processing

MediaPipe BlazePose로 춤 영상 2개(복잡한 안무 **404**, 단순한 안무 **Addicted**)에서 3D world landmark를 추출하고,
raw 데이터의 문제를 지표로 확인한 뒤 **제공된 높이 보정 + 추가(Bonus) 후처리**로 개선한 과정입니다.
두 영상 모두 0.7배속 거울모드 튜토리얼이라 촬영 조건은 같고 안무 복잡도만 다릅니다.

> 교수님이 제공한 코드 `scripts/p1_create_raw_keypoints.py`, `scripts/p1_2_post_processing.py`, `utils/viser_test.py`는 **수정하지 않았습니다** (import만 해서 사용).

## 폴더 구성

| 경로 | 내용 |
|---|---|
| `scripts/p1_create_raw_keypoints.py` | (제공) YouTube 다운로드 + BlazePose 추출 |
| `scripts/p1_2_post_processing.py` | (제공) 프레임별 높이 보정 |
| `utils/viser_test.py` | (제공) Viser 시각화 |
| `scripts/p1_1_extract_two_videos.py` | 두 영상 추출 (제공 함수 재사용) |
| `scripts/p1_3_post_processing_bonus.py` | 문제 지표 → 제공 방법 → Bonus(보간 → 이상치 제거 → Savitzky–Golay) → 높이 보정, 지표/그림 저장 |
| `scripts/p1_4_viser_compare.py` | Viser에서 raw(왼쪽) vs 후처리(오른쪽) 비교, `--frame`/`--save`로 캡처 |
| `scripts/p1_5_export_unity_csv.py` | Unity용 CSV 4개 (404·Addicted × raw·final) |
| `scripts/p1_6_experiments.py` | 실험 A–E: 필터 종류, 이상치 제거, 창 크기, 학습한 필터(회귀·MLP), Raw → MLP → 정답 |
| `data/raw_keypoints/k404.npz`, `addicted.npz` | 추출된 raw keypoints (p1_1 결과 파일 이름만 짧게 바꿈) |
| `report/results2/` | 지표(`summary.json`), 실험 A–E(`experiments.json`, `exp_ABC.png`, `exp_B.png`, `exp_DE.png`), 그림, 최종 CSV |
| `report/results/summary.json` | 영상 선정 단계에서 본 후보 영상(AFP, ILLIT) 지표 |
| `report/viser/` | Viser 캡처 4장 |
| `report/build_pptx.py`, `report/out_ko_full.pptx`, `out_ko_4.pptx` | 발표 슬라이드 생성 코드와 결과 (표지 포함 6장 / 내용 4장). 슬라이드의 모든 숫자는 JSON에서 읽음 |

## 실행

```bash
conda env create -f environment.yml   # 또는: pip install -r requirements.txt
```

```bash
# 1) (선택) 영상 다운로드 + keypoint 추출 → data/raw_keypoints/videoA_*.npz, videoB_*.npz
python scripts/p1_1_extract_two_videos.py

# 2) 후처리 + 지표 + 그림 (report/results2/summary.json 과 동일하게 재현됨)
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

## 후처리 파이프라인

1. **누락 프레임 보간** (Bonus) — 선형 보간으로 시간축 복원
2. **이상치 제거** (Bonus) — 9프레임 중앙값과 15 cm 이상 차이 나면 제거 후 보간
3. **평활화** (Bonus) — Savitzky–Golay, 9프레임(0.3초), 3차
4. **높이 보정** (제공 방법) — 프레임마다 가장 낮은 발을 y = 0으로

## 기법을 어떻게 골랐나: 실험 A–E (`scripts/p1_6_experiments.py` → `report/results2/experiments.json`, `exp_*.png`)

모든 선택은 실험 결과로 정했습니다. 베이스라인은 제공 방법(프레임별 높이 보정)입니다.
정답(ground truth)이 없기 때문에 **떨림·튀는 값·원본과의 차이** 지표와 **가짜 튐을 넣은 시험**, **가린 프레임 예측(Noise2Self)**으로 비교했습니다.
학습이 들어가는 실험은 시드 0·1·2의 평균 ± 표준편차입니다.

| 실험 | 가설 | 결과 | 결정 |
|---|---|---|---|
| **A** 필터 종류 (창 9, 6주차 1D 필터) | 떨림은 고주파 잡음 → 시간축 필터로 줄어든다 | 404 떨림/원본 변화(mm): 베이스라인 138/0, 이동평균 15 / 56, Gaussian 13 / 39, 중앙값 42 / 28 (튐 0.87% 남음), SG 32 / 30. 50 cm 단발 튐에 SG를 쓰면 9프레임에 퍼지고 13 cm 남음 | 평활화 전에 튐부터 지워야 함 → B |
| **B** 이상치 제거 (가짜 튐, 3 seeds) | 튐을 먼저 지우면 퍼지지 않는다 | 처음 설정(5프레임 중앙값, 10 cm)은 3프레임 연속 튐을 4%만 검출. 9프레임·15 cm: 연속 95%, F1 0.41→0.73, 복원 오차 229→27 mm. 20 cm는 F1 0.76로 비슷하나 연속 튐 16% 놓침 | 9프레임 중앙값, 15 cm |
| **C** 필터·창 크기 (4필터 × 창 5–21) | 창 9는 임의값 → 순위가 바뀔 수 있다 | 규칙 "두 영상 모두 튐 0% 중 원본 변화 최소": Savitzky-Golay 9 (15.7 mm), Gaussian 7 (16.3), Moving average 5 (18.1) | Savitzky–Golay 9프레임 (Gaussian과 차이 4%로 근소) |
| **D** 필터를 학습하면? (6주차) | 필터 값을 데이터로 학습하면 더 낫다 | 가린 프레임 오차 mm (404 / Addicted, 테스트 30%): SG 29.1 / 7.7, 학습 선형 필터(2주차 회귀 = 1층 1D conv) 23.2 / 6.3, 관절별 공유 MLP 27.6 ± 0.4 / 8.1 ± 0.1, 전신 MLP 48.3 ± 0.7 / 16.3 ± 0.1. 학습 선형 필터는 이웃 프레임 복사(가중치 0.447, 0.445)라 출력 떨림이 SG보다 큼, 전신 MLP는 파라미터 228,451개 vs 샘플 2,354개로 과적합 | 학습 없이 해석 가능한 SG 유지 |
| **E** Raw → MLP → 정답 (9주차 53쪽) | 후처리 결과를 정답으로 MLP를 학습하면 새 영상에도 쓸 수 있다 | 다른 영상으로 테스트한 오차 mm (Addicted→404 / 404→Addicted): 제공 방법 67 / 13, E1 포즈 전체 출력 112 ± 1.7 / 94 ± 2.3, E2 보정량만 출력 64 ± 4.3 / 22 ± 0.7. 같은 영상 검증은 7.8 mm → 일반화 실패. 빠른 10% 프레임 오차 109 mm vs 느린 50% 45 mm | 영상 2개로는 학습 모델이 규칙 기반을 대체하지 못함 |

참고: 추출 설정 `smooth_landmarks=True` 때문에 잡음이 프레임끼리 이어져 있습니다(2차 차분 자기상관 −0.50 / −0.40, 백색 잡음이면 −0.67).
그래서 가린 프레임 예측 지표는 작은 창과 '이웃 복사'를 선호하고(D), 창 크기는 이 지표가 아니라 C의 규칙으로 정했습니다.

## 주요 결과 (`report/results2/summary.json`)

| 지표 | 404 raw | 404 최종 | Addicted raw | Addicted 최종 |
|---|---|---|---|---|
| 떨림 (mm/frame²) | 136.4 | 19.8 | 28.4 | 7.2 |
| 튀는 값 (>30 cm/frame, %) | 6.93 | 0.00 | 0.47 | 0.00 |
| 가장 낮은 발 y (m) | −0.749 | 0.000 | −0.798 | 0.000 |
| 뼈 길이 CV (%) | 17.1 | 19.1 | 13.4 | 13.5 |
| 원본과의 차이 (mm, 평균/중앙) | – | 64.8 / 25.9 | – | 13.2 / 5.4 |

- 복잡한 404가 raw 떨림·튀는 값이 훨씬 크고, 같은 후처리에서도 원본과의 차이(피크 손실)가 더 큽니다.
- **언제 실패하나:** ① 좌우 뒤바뀜 — 뼈 길이 CV가 줄지 않음(필터는 시간 축만 봄) ② 5프레임 이상 이어진 오류는 9프레임 중앙값이 정상으로 봄
  ③ 404는 관절-프레임 13%가 측정이 아닌 보간값 ④ 정답 데이터 없이 지표로만 평가, 30 fps 가정, 영상 2개, 골반 고정 ⑤ 학습 기반(E)은 새 영상·빠른 동작에서 실패

## Unity (Bonus)

`p1_5_export_unity_csv.py`로 만든 CSV를 Unity 프로젝트의 `Assets/Data/A3_csv`에 넣고, BlazePose 장면의
BlazeDataExtraction Inspector에서 *Load CSV File Directory → index 0..3 → Import CSV → reset & play animation* 순서로 재생합니다.
제공된 Unity 로더가 불러올 때 ±2프레임 이동평균을 한 번 더 적용하므로, Unity에서 보이는 raw도 약간 평활화되어 있습니다.
