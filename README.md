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
| `data/raw_keypoints/k404.npz`, `addicted.npz` | 추출된 raw keypoints (p1_1 결과 파일 이름만 짧게 바꿈) |
| `report/results2/` | 지표(`summary.json`), 그림, 최종 CSV |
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

# 4) Unity CSV (Bonus)
python scripts/p1_5_export_unity_csv.py --out unity_csv

# 5) 슬라이드 다시 만들기 (report 폴더에서)
cd report && python build_pptx.py ko full out_ko_full.pptx
```

## 후처리 파이프라인

1. **누락 프레임 보간** (Bonus) — 선형 보간으로 시간축 복원
2. **이상치 제거** (Bonus) — 5프레임 중앙값과 10 cm 이상 차이 나면 제거 후 보간
3. **평활화** (Bonus) — Savitzky–Golay, 9프레임(0.3초), 3차
4. **높이 보정** (제공 방법) — 프레임마다 가장 낮은 발을 y = 0으로

## 주요 결과 (`report/results2/summary.json`)

| 지표 | 404 raw | 404 최종 | Addicted raw | Addicted 최종 |
|---|---|---|---|---|
| 떨림 (mm/frame²) | 136.4 | 23.3 | 28.4 | 7.4 |
| 튀는 값 (>30 cm/frame, %) | 6.93 | 0.01 | 0.47 | 0.00 |
| 가장 낮은 발 y (m) | −0.749 | 0.000 | −0.798 | 0.000 |
| 뼈 길이 CV (%) | 17.1 | 18.5 | 13.4 | 13.6 |
| 원본과의 차이 (mm, 평균/중앙) | – | 58.4 / 25.2 | – | 12.7 / 5.4 |

- 복잡한 404가 raw 떨림·튀는 값이 훨씬 크고, 같은 후처리에서도 원본과의 차이(피크 손실)가 더 큽니다.
- 한계: 뼈 길이 변동과 좌우 뒤바뀜은 해결되지 않음, 정답 데이터 없이 지표로만 평가, 30 fps 가정.

## Unity (Bonus)

`p1_5_export_unity_csv.py`로 만든 CSV를 Unity 프로젝트의 `Assets/Data/A3_csv`에 넣고, BlazePose 장면의
BlazeDataExtraction Inspector에서 *Load CSV File Directory → index 0..3 → Import CSV → reset & play animation* 순서로 재생합니다.
제공된 Unity 로더가 불러올 때 ±2프레임 이동평균을 한 번 더 적용하므로, Unity에서 보이는 raw도 약간 평활화되어 있습니다.
Unity 캡처(`report/unity/unity_404.png`, `unity_addicted.png`)를 넣고 `build_pptx.py`를 다시 실행하면 슬라이드 5에 자동으로 들어갑니다.
