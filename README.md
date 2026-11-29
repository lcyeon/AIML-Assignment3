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
| `scripts/p1_6_method_comparison.py` | 기법 선택 근거 실험: 평활화 후보(필터·회귀·MLP) 비교, 이상치 검출 비교 |
| `data/raw_keypoints/k404.npz`, `addicted.npz` | 추출된 raw keypoints (p1_1 결과 파일 이름만 짧게 바꿈) |
| `report/results2/` | 지표(`summary.json`), 비교 실험(`method_comparison.json/png`), 그림, 최종 CSV |
| `report/results/summary.json` | 영상 선정 단계에서 본 후보 영상(AFP, ILLIT) 지표 |
| `report/viser/` | Viser 캡처 4장 |
| `report/build_pptx.py`, `report/out_*.pptx` | 발표 슬라이드 생성 코드와 결과 (ko/en, 표지 포함 6장 / 내용 4장) |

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

# 4) 기법 비교 실험 (약 1분)
python scripts/p1_6_method_comparison.py --out results

# 5) Unity CSV (Bonus)
python scripts/p1_5_export_unity_csv.py --out unity_csv

# 6) 슬라이드 다시 만들기 (report 폴더에서)
cd report && python build_pptx.py ko full out_ko_full.pptx
```

## 후처리 파이프라인

1. **누락 프레임 보간** (Bonus) — 선형 보간으로 시간축 복원
2. **이상치 제거** (Bonus) — 9프레임 중앙값과 15 cm 이상 차이 나면 제거 후 보간
3. **평활화** (Bonus) — Savitzky–Golay, 9프레임(0.3초), 3차
4. **높이 보정** (제공 방법) — 프레임마다 가장 낮은 발을 y = 0으로

## 기법을 어떻게 골랐나 (`p1_6_method_comparison.py`, `report/results2/method_comparison.json`)

BlazePose에는 정답(ground truth)이 없어서, 다음 두 가지 방법으로 비교했습니다.

- **가린 프레임 예측 (Noise2Self 방식):** 프레임 t를 가리고 주변 프레임만으로 예측한 뒤, 가린 raw와의 오차를 잽니다.
  잡음이 프레임끼리 독립이면 이 오차가 작을수록 실제 동작에 가깝습니다.
  각 영상의 앞 70%로 창 크기와 가중치를 고르고(MLP는 그중 15%를 검증으로 써서 early stopping), 뒤 30%로 평가했습니다.
- **이상치 검출:** Addicted에 가짜 튐(15–60 cm, 단발 + 3프레임 연속)을 넣고 precision / recall / F1을 쟀습니다.

| 후보 (테스트 구간, 가린 프레임 오차 중앙값 mm) | 404 | Addicted | 결과 |
|---|---|---|---|
| 선형 보간 (t±1) | 21.7 | 5.9 | 가장 정확하지만 떨림이 그대로 |
| 이동 평균 (5) | 31.4 | 8.2 | 창이 커질수록 피크가 뭉개짐 |
| 중앙값 필터 (5) | 25.5 | 6.7 | 튐에 강하지만 동작이 계단처럼 됨 |
| 학습한 선형 필터 (ridge 회귀 = 1층 1D conv) | 23.3 | 6.3 | 가까운 두 프레임에 대부분의 가중치 |
| 전신 MLP (numpy 역전파, Adam) | 56.4 | 19.7 | 과적합: 학습 손실만 줄고 검증 손실은 그대로 |
| 관절별 공유 MLP (작은 비선형 1D CNN) | 28.0 | 7.3 | SG 수준, 학습 이득 없음 |
| **Savitzky–Golay (창 9, 3차) — 사용** | 29.2 | 7.7 | 떨림을 줄이면서 동작 윤곽 유지 |

**시행착오**

1. **이상치:** 처음에는 5프레임 중앙값과 10 cm 기준을 썼습니다. 단발 튐은 100% 잡았지만, 3프레임 연속 오류는 4%만 잡았습니다(5개 중 3개가 틀리면 중앙값도 틀림).
   9프레임과 15 cm로 바꾸자 F1이 0.41에서 0.73으로, 복원 오차가 227 mm에서 27 mm로 좋아졌습니다.
   20 cm는 F1이 0.75로 비슷하지만 recall이 0.85로 낮아서(15 cm는 0.96) 15 cm를 골랐습니다.
2. **딥러닝:** 전신 MLP는 입력이 1,188차원인 데 비해 학습 샘플이 약 2,300개뿐이라 과적합됐습니다.
   관절마다 같은 가중치를 쓰도록 바꿔서 줄였지만 SG 수준에 그쳤습니다. 정답 없이 학습하면 raw를 맞히도록만 배우기 때문에, 학습이 필요 없고 해석이 쉬운 SG를 골랐습니다.
3. **창 크기:** 가린 프레임 오차는 작은 창을 선호합니다. 그런데 추출 설정 `smooth_landmarks=True` 때문에 잡음이 프레임끼리 상관돼 있습니다(2차 차분 자기상관 −0.50/−0.40, 백색 잡음이면 −0.67).
   그래서 이 지표만으로는 정할 수 없어, "튀는 값이 두 영상 모두 0%가 되는 가장 작은 창"으로 정했고 그 값이 9프레임입니다(7프레임은 404에 0.01%가 남음).

## 주요 결과 (`report/results2/summary.json`)

| 지표 | 404 raw | 404 최종 | Addicted raw | Addicted 최종 |
|---|---|---|---|---|
| 떨림 (mm/frame²) | 136.4 | 19.8 | 28.4 | 7.2 |
| 튀는 값 (>30 cm/frame, %) | 6.93 | 0.00 | 0.47 | 0.00 |
| 가장 낮은 발 y (m) | −0.749 | 0.000 | −0.798 | 0.000 |
| 뼈 길이 CV (%) | 17.1 | 19.1 | 13.4 | 13.5 |
| 원본과의 차이 (mm, 평균/중앙) | – | 64.8 / 25.9 | – | 13.2 / 5.4 |

- 복잡한 404가 raw 떨림·튀는 값이 훨씬 크고, 같은 후처리에서도 원본과의 차이(피크 손실)가 더 큽니다.
- 한계: 뼈 길이 변동과 좌우 뒤바뀜은 해결되지 않음, 정답 데이터 없이 지표로만 평가, 30 fps 가정.

## Unity (Bonus)

`p1_5_export_unity_csv.py`로 만든 CSV를 Unity 프로젝트의 `Assets/Data/A3_csv`에 넣고, BlazePose 장면의
BlazeDataExtraction Inspector에서 *Load CSV File Directory → index 0..3 → Import CSV → reset & play animation* 순서로 재생합니다.
제공된 Unity 로더가 불러올 때 ±2프레임 이동평균을 한 번 더 적용하므로, Unity에서 보이는 raw도 약간 평활화되어 있습니다.
Unity 캡처(`report/unity/unity_404.png`, `unity_addicted.png`)를 넣고 `build_pptx.py`를 다시 실행하면 슬라이드 5에 자동으로 들어갑니다.
