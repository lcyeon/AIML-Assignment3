import json, sys
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION

LANG = sys.argv[1]            # ko | en
CONTENT_ONLY = sys.argv[2] == "content"     # True -> drop cover and thank-you (exactly 4 slides)
OUT = sys.argv[3]
import os
R = "results2/"
S = json.load(open(R + "summary.json"))
S0 = json.load(open("results/summary.json"))
K, D = S["k404"], S["addicted"]          # K = 404 (complex), D = Addicted (simple)
I, A = S0["illit"], S0["afp"]            # earlier candidate videos
MC = json.load(open(R + "method_comparison.json"))         # p1_6_method_comparison.py
MA = {r["method"]: r for r in MC["part_a_smoothing"]}
MB = {r["method"]: r for r in MC["part_b_outliers"]}
REP = MC["part_b_repair"]
ob, nw = MB["Median distance > 10 cm (5 frames)"], MB["Median distance > 15 cm (9 frames)"]
pct = lambda a, b: (1 - b / a) * 100
BL, TX, GR = RGBColor(0, 0x6C, 0xB8), RGBColor(0x26, 0x2B, 0x33), RGBColor(0x66, 0x6B, 0x73)
LIGHT, PALE = RGBColor(0xE3, 0xF0, 0xFA), RGBColor(0xEE, 0xF1, 0xF4)
WHITE = RGBColor(255, 255, 255)


KR = LANG == "ko"
kj, dj = K["raw"]["jitter_mm_per_frame2"], D["raw"]["jitter_mm_per_frame2"]
kf, df = K["provided+bonus"]["jitter_mm_per_frame2"], D["provided+bonus"]["jitter_mm_per_frame2"]
T = {
 "s2h1": {"ko": "01  데이터 획득 · 영상 선정 과정", "en": "01  Data Acquisition · How we chose the videos"},
 "sel_h": {"ko": ("시도한 영상", "관찰된 문제", "결정"), "en": ("Video tried", "Problem observed", "Decision")},
 "sel": {"ko": [
   ("① AFP 뉴스 영상", f"발·발목 visibility {A['foot_visibility_mean']:.2f}, 프레임 {A['missing_frames']/2443*100:.0f}% 누락", "제외"),
   ("② ILLIT 튜토리얼", f"수업 실습에서 쓴 영상 → 과제는 다른 영상으로 하라는 안내에 따라 제외 (참고: 떨림 {I['raw']['jitter_mm_per_frame2']:.0f}, 튀는 값 {I['raw']['spike_percent']:.1f}%)", "제외 (수업 영상)"),
   ("③ 404 (KiiiKiii)", f"복잡한 안무 · 발 visibility {K['foot_visibility_mean']:.2f} · {K['detected_frames']}프레임", "최종 (복잡)"),
   ("④ Addicted (JISOO)", f"단순한 안무 · 발 visibility {D['foot_visibility_mean']:.2f} · {D['detected_frames']:,}프레임", "최종 (단순)")],
  "en": [
   ("① AFP news clip", f"foot/ankle visibility {A['foot_visibility_mean']:.2f}, {A['missing_frames']/2443*100:.0f}% frames missing", "Dropped"),
   ("② ILLIT tutorial", f"class-exercise video → told to use other videos (ref.: jitter {I['raw']['jitter_mm_per_frame2']:.0f}, spikes {I['raw']['spike_percent']:.1f}%)", "Dropped (class video)"),
   ("③ 404 (KiiiKiii)", f"complex choreography · foot visibility {K['foot_visibility_mean']:.2f} · {K['detected_frames']} frames", "Final (complex)"),
   ("④ Addicted (JISOO)", f"simple choreography · foot visibility {D['foot_visibility_mean']:.2f} · {D['detected_frames']:,} frames", "Final (simple)")]},
 "common": {"ko": "③④는 둘 다 0.7배속 거울모드 튜토리얼 → 촬영 조건을 맞추고 안무 복잡도만 다르게 비교. 추출: MediaPipe BlazePose world landmark (T,33,3), 30 fps 가정",
            "en": "③ and ④ are both 0.7x mirrored tutorials → same capture conditions, only choreography complexity differs. Extraction: MediaPipe BlazePose world landmarks (T,33,3), 30 fps assumed"},
 "p2": {"ko": "02  문제 식별: raw 데이터 비교", "en": "02  Problem Identification: raw data"},
 "tbl1h": {"ko": ("문제 (raw)", "404 복잡", "Addicted 단순"), "en": ("Problem (raw)", "404 complex", "Addicted simple")},
 "tbl1": {"ko": [
   ("① 바닥 기준 없음 (발 y, m)", f"{K['raw']['lowest_foot_mean_m']:.2f}", f"{D['raw']['lowest_foot_mean_m']:.2f}"),
   ("② 떨림 (mm/frame²)", f"{kj:.0f}", f"{dj:.0f}"),
   ("③ 튀는 값 (30 cm/프레임, %)", f"{K['raw']['spike_percent']:.2f}", f"{D['raw']['spike_percent']:.2f}"),
   ("④ 누락 프레임", f"{K['missing_frames']}", f"{D['missing_frames']}"),
   ("⑤ 뼈 길이 변동 CV (%)", f"{K['raw']['bone_length_cv_percent']:.1f}", f"{D['raw']['bone_length_cv_percent']:.1f}")],
  "en": [
   ("① No ground (foot y, m)", f"{K['raw']['lowest_foot_mean_m']:.2f}", f"{D['raw']['lowest_foot_mean_m']:.2f}"),
   ("② Jitter (mm/frame²)", f"{kj:.0f}", f"{dj:.0f}"),
   ("③ Spikes (>30 cm/frame, %)", f"{K['raw']['spike_percent']:.2f}", f"{D['raw']['spike_percent']:.2f}"),
   ("④ Missing frames", f"{K['missing_frames']}", f"{D['missing_frames']}"),
   ("⑤ Bone-length CV (%)", f"{K['raw']['bone_length_cv_percent']:.1f}", f"{D['raw']['bone_length_cv_percent']:.1f}")]},
 "cap_a": {"ko": "404 (복잡): 가장 낮은 발 높이(왼쪽)와 손목 y의 튐(오른쪽)", "en": "404 (complex): lowest foot height (left) and wrist-y glitches (right)"},
 "cap_b": {"ko": "Addicted (단순): 같은 그래프", "en": "Addicted (simple): same plots"},
 "code1": {"ko": "코드: p1_1_extract_two_videos.py (제공된 p1_create_raw_keypoints.py 재사용)", "en": "Code: p1_1_extract_two_videos.py (reuses the provided p1_create_raw_keypoints.py)"},
 # slide 3
 "pipe": {"ko": [("① 누락 프레임 보간", "선형 보간으로 시간축 복원", "Bonus"),
                 ("② 이상치 제거", "9프레임 중앙값과 15 cm 이상 차이 → 보간", "Bonus"),
                 ("③ 평활화", "Savitzky–Golay, 9프레임(0.3초), 3차", "Bonus"),
                 ("④ 높이 보정", "프레임별 가장 낮은 발을 y=0으로", "제공 방법")],
          "en": [("① Fill missing frames", "linear interpolation restores the time axis", "Bonus"),
                 ("② Outlier removal", ">15 cm from 9-frame median → interpolate", "Bonus"),
                 ("③ Smoothing", "Savitzky–Golay, 9 frames (0.3 s), order 3", "Bonus"),
                 ("④ Height correction", "lowest foot of every frame → y = 0", "Provided")]},
 "prov_h": {"ko": "제공 방법을 적용하며 확인한 점", "en": "What we observed with the provided method"},
 "prov": {"ko": [
   [("방식: ", True), ("y' = max( y − min(y_왼발끝, y_오른발끝), 0 ) 를 프레임마다 적용", False)],
   [("효과: ", True), (f"발이 정확히 y=0 (404 {K['raw']['lowest_foot_mean_m']:.2f} m, Addicted {D['raw']['lowest_foot_mean_m']:.2f} m → 0)", False)],
   [("부작용: ", True), (f"프레임별 보정이 잡음을 더해 떨림 소폭 증가 (404 {kj:.0f}→{K['provided']['jitter_mm_per_frame2']:.0f}, Addicted {dj:.0f}→{D['provided']['jitter_mm_per_frame2']:.0f}). 404는 관절-프레임 {K['clamped_joint_ratio_provided']*100:.1f}%가 0으로 잘림", False)],
   [("한계: ", True), ("튀는 값·떨림은 해결하지 못하고, 항상 발이 땅에 닿는다고 가정(점프 불가)", False)]],
  "en": [
   [("Method: ", True), ("y' = max( y − min(y_left_toe, y_right_toe), 0 ) per frame", False)],
   [("Effect: ", True), (f"feet exactly at y = 0 (404 {K['raw']['lowest_foot_mean_m']:.2f} m, Addicted {D['raw']['lowest_foot_mean_m']:.2f} m → 0)", False)],
   [("Side effect: ", True), (f"per-frame shift adds noise, jitter slightly up (404 {kj:.0f}→{K['provided']['jitter_mm_per_frame2']:.0f}, Addicted {dj:.0f}→{D['provided']['jitter_mm_per_frame2']:.0f}); 404 clamps {K['clamped_joint_ratio_provided']*100:.1f}% of joint-frames to 0", False)],
   [("Limit: ", True), ("does not fix spikes or jitter; assumes feet always touch the ground (no jumps)", False)]]},
 "eval_h": {"ko": "정답 없이 어떻게 비교했나", "en": "How we compared methods without ground truth"},
 "eval": {"ko": [[("가린 프레임 예측 (Noise2Self 방식): ", True), ("프레임 t를 가리고 주변 프레임만으로 예측 → 가린 raw와의 오차. 잡음이 프레임끼리 독립이면 이 오차가 작을수록 실제 동작에 가까움", False)],
                 [("학습/테스트 분리: ", True), ("각 영상 앞 70%로 창 크기·가중치 선택(MLP는 그 안에서 검증 15%로 early stopping), 뒤 30%로 평가", False)],
                 [("이상치: ", True), ("Addicted에 가짜 튐(15–60 cm, 단발·3프레임 연속)을 넣고 검출률(F1) 측정", False)]],
          "en": [[("Hold-out frame prediction (Noise2Self): ", True), ("hide frame t, predict it from its neighbours only, compare with the hidden raw frame. With frame-independent noise, lower error = closer to the true motion", False)],
                 [("Train / test split: ", True), ("first 70% of each clip to choose windows / weights (MLP: 15% of it for early stopping), last 30% to test", False)],
                 [("Outliers: ", True), ("synthetic glitches (15–60 cm, single or 3-frame) injected into Addicted, detection F1 measured", False)]]},
 "cmp_h": {"ko": "후보 기법 비교 (테스트 구간, 가린 프레임 오차 중앙값 mm)", "en": "Candidates (test part, hold-out error, median mm)"},
 "cmp_hdr": {"ko": ("기법", "404", "Addicted", "비고"), "en": ("Method", "404", "Addicted", "Note")},
 "cmp": {"ko": [("Linear interpolation (t-1, t+1)", "선형 보간 (t±1)", "가장 정확하지만 떨림 그대로"),
                ("Moving average", "이동 평균 (5)", "창 커질수록 피크가 뭉개짐"),
                ("Median", "중앙값 필터 (5)", "튐에 강하지만 동작이 계단처럼"),
                ("Learned linear filter (ridge regression)", "학습한 선형 필터 (회귀)", "2주차 회귀 = 1층 1D conv"),
                ("MLP (whole-body window, numpy backprop)", "전신 MLP (4–5주차)", "과적합: 검증 손실 그대로"),
                ("Per-joint MLP (shared weights = small nonlinear 1D CNN)", "관절별 공유 MLP", "SG와 비슷, 학습 이득 없음"),
                ("Savitzky-Golay, used setting (window 9, order 3)", "Savitzky–Golay (9, 3차) ✔", "떨림 감소 + 동작 윤곽 유지")],
         "en": [("Linear interpolation (t-1, t+1)", "Linear interp. (t±1)", "most faithful, jitter stays"),
                ("Moving average", "Moving average (5)", "blurs peaks as window grows"),
                ("Median", "Median filter (5)", "robust but step-like motion"),
                ("Learned linear filter (ridge regression)", "Learned linear filter", "week-2 regression = 1-layer 1D conv"),
                ("MLP (whole-body window, numpy backprop)", "Whole-body MLP", "overfits: val. loss flat"),
                ("Per-joint MLP (shared weights = small nonlinear 1D CNN)", "Per-joint shared MLP", "≈ SG, no gain from learning"),
                ("Savitzky-Golay, used setting (window 9, order 3)", "Savitzky–Golay (9, ord. 3) ✔", "less jitter, keeps motion shape")]},
 "trial": {"ko": [
   [("시행착오 1 (이상치): ", True), (f"처음 5프레임 중앙값·10 cm는 단발 튐은 {ob['recall_single']*100:.0f}% 잡았지만 3프레임 연속 오류는 {ob['recall_burst3']*100:.0f}%만 검출(5개 중 3개가 틀리면 중앙값도 틀림) → 9프레임·15 cm로 변경: F1 {ob['f1']:.2f}→{nw['f1']:.2f}, 복원 오차 {REP['after_removal_error_mm_5frames']:.0f}→{REP['after_removal_error_mm_9frames']:.0f} mm (20 cm는 F1 비슷하나 놓치는 튐이 많음)", False)],
   [("시행착오 2 (딥러닝): ", True), ("전신 MLP는 입력 1,188차원에 비해 데이터가 적어 과적합 → 관절별로 가중치를 공유해 줄였지만 SG 수준. 정답이 없어 raw를 맞히도록만 학습되므로 학습이 필요 없는 SG 선택", False)],
   [("시행착오 3 (창 크기): ", True), ("가린 프레임 오차는 작은 창을 선호하지만, MediaPipe smooth_landmarks 때문에 잡음이 프레임끼리 상관돼 있어 이 지표만 믿을 수 없음 → 튀는 값이 0%가 되는 가장 작은 창 = 9프레임", False)]],
  "en": [
   [("Trial 1 (outliers): ", True), (f"first version (5-frame median, 10 cm) caught {ob['recall_single']*100:.0f}% of single spikes but only {ob['recall_burst3']*100:.0f}% of 3-frame bursts (3 of 5 frames wrong → median wrong) → 9 frames, 15 cm: F1 {ob['f1']:.2f}→{nw['f1']:.2f}, repair error {REP['after_removal_error_mm_5frames']:.0f}→{REP['after_removal_error_mm_9frames']:.0f} mm (20 cm: similar F1, misses more)", False)],
   [("Trial 2 (deep learning): ", True), ("whole-body MLP overfits (1,188 inputs, little data) → per-joint shared weights helped but only reached SG level. Without labels it can only learn to predict raw, so we kept SG (no training)", False)],
   [("Trial 3 (window): ", True), ("hold-out error prefers small windows, but MediaPipe smooth_landmarks makes the noise correlated between frames, so it is not enough alone → smallest window with 0% spikes = 9 frames", False)]]},
 "bonus_h": {"ko": "추가 방법(Bonus)을 이렇게 설계한 이유", "en": "Why we designed the bonus methods this way"},
 "bonus": {"ko": [
   [("보간: ", True), ("누락 프레임이 있으면 시간축이 줄어 재생이 빨라지므로 먼저 복원", False)],
   [("이상치 제거: ", True), (f"튀는 값은 평활화만으로는 주변을 끌고 가므로 먼저 제거 (404 관절-프레임 {K['outlier_joint_frames_percent']:.1f}%, Addicted {D['outlier_joint_frames_percent']:.1f}% 교정)", False)],
   [("Savitzky–Golay: ", True), ("떨림은 줄이고 동작 윤곽은 유지 (0.3초 창)", False)],
   [("순서: ", True), ("평활화 후 높이 보정 → 지면 추정 잡음 감소", False)]],
  "en": [
   [("Interpolation: ", True), ("missing frames shorten the time axis (playback speeds up), so restore it first", False)],
   [("Outlier removal: ", True), (f"smoothing alone drags neighbours toward a spike, so remove spikes first ({K['outlier_joint_frames_percent']:.1f}% of 404, {D['outlier_joint_frames_percent']:.1f}% of Addicted joint-frames corrected)", False)],
   [("Savitzky–Golay: ", True), ("reduces jitter while keeping the motion shape (0.3 s window)", False)],
   [("Order: ", True), ("smooth, then height-correct → less noise in the ground estimate", False)]]},
 "code2": {"ko": "코드: p1_2_post_processing.py (제공) · p1_3_post_processing_bonus.py · p1_6_method_comparison.py (비교 실험)", "en": "Code: p1_2_post_processing.py (provided) · p1_3_post_processing_bonus.py · p1_6_method_comparison.py (comparison)"},
 # slide 4
 "tbl2h": {"ko": ("지표", "404 raw", "404 최종", "Addicted raw", "Addicted 최종"), "en": ("Metric", "404 raw", "404 final", "Addicted raw", "Addicted final")},
 "chart_t": {"ko": "떨림 (mm/frame², 낮을수록 좋음)", "en": "Jitter (mm/frame², lower is better)"},
 "cats": {"ko": ["원본", "제공 방법만", "최종 (Bonus 포함)"], "en": ["Raw", "Provided only", "Final (with bonus)"]},
 "cap_c": {"ko": "비교 실험: 창 크기별 가린 프레임 오차(왼쪽), MLP 학습 곡선 — 전신 MLP는 검증 손실이 줄지 않음(오른쪽)", "en": "Experiment: hold-out error vs window (left), MLP learning curves — whole-body MLP validation loss does not drop (right)"},
 "take": {"ko": [
   [(f"복잡한 404는 raw 떨림이 {kj/dj:.1f}배, 튀는 값이 {K['raw']['spike_percent']/D['raw']['spike_percent']:.0f}배", True), (" → 같은 후처리로도 교정량이 훨씬 큼", False)],
   [(f"최종 떨림 404 {kj:.0f}→{kf:.0f} (−{pct(kj,kf):.0f}%), Addicted {dj:.0f}→{df:.1f} (−{pct(dj,df):.0f}%)", True), (", 튀는 값은 둘 다 ~0%, 발은 y=0", False)]],
  "en": [
   [(f"Complex 404 has {kj/dj:.1f}x the raw jitter and {K['raw']['spike_percent']/D['raw']['spike_percent']:.0f}x the spikes", True), (" → the same pipeline has to correct far more", False)],
   [(f"Final jitter 404 {kj:.0f}→{kf:.0f} (−{pct(kj,kf):.0f}%), Addicted {dj:.0f}→{df:.1f} (−{pct(dj,df):.0f}%)", True), (", spikes ~0% in both, feet at y = 0", False)]]},
 # slide 5
 "viser_h": {"ko": "Viser 시각화 (왼쪽 raw / 오른쪽 후처리)", "en": "Viser visualization (left raw / right refined)"},
 "vleg": {"ko": "raw: 파란 점·주황 선 (골반 원점 → 발이 바닥 아래) / 후처리: 보라 점·초록 선 (발이 y=0). 같은 정면 카메라",
          "en": "raw: blue dots, orange lines (pelvis at origin → feet below the grid) / refined: purple dots, green lines (feet at y = 0). Same front camera"},
 "vcap": {"ko": ["404 글리치 프레임 (#93)", "404 보통 프레임 (#365)", "Addicted 글리치 프레임 (#1493)", "Addicted 보통 프레임 (#1625)"],
          "en": ["404 glitch frame (#93)", "404 typical frame (#365)", "Addicted glitch frame (#1493)", "Addicted typical frame (#1625)"]},
 "an_h": {"ko": "결과 분석과 한계", "en": "Analysis and limitations"},
 "an": {"ko": [
   [("복잡도의 영향: ", True), (f"404는 교정량이 큰 만큼 평활화로 관절이 원본에서 평균 {K['fidelity_mean_joint_shift_mm']:.0f} mm (중앙값 {K['fidelity_median_joint_shift_mm']:.0f} mm) 이동, Addicted는 {D['fidelity_mean_joint_shift_mm']:.0f} mm ({D['fidelity_median_joint_shift_mm']:.0f} mm). 빠른 동작일수록 원본과의 차이(피크 손실)가 큼", False)],
   [("한계 1: ", True), (f"뼈 길이 변동은 해결되지 않음 (404 {K['raw']['bone_length_cv_percent']:.1f}→{K['provided+bonus']['bone_length_cv_percent']:.1f}%, Addicted {D['raw']['bone_length_cv_percent']:.1f}→{D['provided+bonus']['bone_length_cv_percent']:.1f}%). 좌우 뒤바뀜은 부드럽게 만들 뿐 바로잡지 못함", False)],
   [("한계 2: ", True), (f"404는 관절-프레임 {K['outlier_joint_frames_percent']:.0f}%를 보간으로 대체 → 일부는 측정값이 아닌 추정값", False)],
   [("한계 3: ", True), ("정답(ground truth) 없이 지표로만 평가, fps 30 가정, 영상 2개, 골반 고정(이동 없음), 발이 보이지 않는 영상(AFP)은 처리 불가", False)]],
  "en": [
   [("Effect of complexity: ", True), (f"404 needs larger corrections, so smoothing moves joints {K['fidelity_mean_joint_shift_mm']:.0f} mm on average (median {K['fidelity_median_joint_shift_mm']:.0f} mm) vs {D['fidelity_mean_joint_shift_mm']:.0f} mm ({D['fidelity_median_joint_shift_mm']:.0f} mm) for Addicted. Faster motion loses more peaks", False)],
   [("Limit 1: ", True), (f"bone-length variation is not fixed (404 {K['raw']['bone_length_cv_percent']:.1f}→{K['provided+bonus']['bone_length_cv_percent']:.1f}%, Addicted {D['raw']['bone_length_cv_percent']:.1f}→{D['provided+bonus']['bone_length_cv_percent']:.1f}%); L/R swaps are smoothed, not corrected", False)],
   [("Limit 2: ", True), (f"{K['outlier_joint_frames_percent']:.0f}% of 404 joint-frames were replaced by interpolation → partly estimated, not measured", False)],
   [("Limit 3: ", True), ("no ground truth (metrics only), 30 fps assumed, 2 videos, pelvis fixed (no root motion), videos with invisible feet (AFP) not handled", False)]]},
 "uni_h": {"ko": "Bonus: Unity 시각화", "en": "Bonus: Unity visualization"},
 "uni": {"ko": "raw·최종 결과를 Unity용 CSV(frame, landmark, x, y, z, visibility)로 저장 → 제공된 BlazePose 장면에서 재생 가능 (404, Addicted 각 raw/최종 4개). 주의: 제공된 Unity 로더가 불러올 때 ±2프레임 이동평균을 한 번 더 적용하므로 Unity의 raw도 약간 평활화되어 보임",
         "en": "Raw and final results exported as Unity CSV (frame, landmark, x, y, z, visibility) for playback in the provided BlazePose scene (404 and Addicted, raw/final: 4 files). Note: the provided Unity loader applies its own ±2-frame moving average on import, so 'raw' in Unity is already slightly smoothed"},
 "concl": {"ko": "결론: 높이 보정만으로는 부족하고, 이상치 제거와 평활화가 필요하다. 안무가 복잡할수록 raw 오류가 크고 후처리의 대가(원본과의 차이)도 커진다.",
           "en": "Conclusion: height correction alone is not enough; outlier removal and smoothing are needed. The more complex the dance, the larger the raw errors and the higher the cost of post-processing."},
}
g = lambda k: T[k][LANG]

prs = Presentation("tpl/t.pptx")
slides = list(prs.slides)
cover, s2, s3, s4, s5, end = slides
for sh in cover.shapes:
    if sh.has_text_frame and sh.text_frame.text.strip() == "Assignment 02":
        sh.text_frame.paragraphs[0].runs[0].text = "Assignment 03"
        for r in sh.text_frame.paragraphs[0].runs[1:]:
            r.text = ""


def clear_instructions(s):
    for sh in list(s.shapes):
        if sh.name in ("TextBox 33", "TextBox 2", "TextBox 3"):
            sh._element.getparent().remove(sh._element)


def tb(s, x, y, w, h, paras, size=11, color=TX, fill=None, anchor=MSO_ANCHOR.TOP, bullet=False, after=4):
    t = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is not None:
        t.fill.solid(); t.fill.fore_color.rgb = fill
    tf = t.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(.08); tf.margin_top = tf.margin_bottom = Inches(.04)
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        runs = p if isinstance(p, list) else [(p, False)]
        for txt, b in runs:
            r = para.add_run(); r.text = txt; r.font.size = Pt(size); r.font.bold = b; r.font.color.rgb = color
        para.space_after = Pt(after)
    return t


def head(s, x, y, w, txt):
    tb(s, x, y, w, .34, [[(txt, True)]], size=15, color=BL)


def table(s, x, y, w, rows, col_w, size=11, row_h=.34, hl_last=False, align_first_left=True):
    n, m = len(rows), len(rows[0])
    shp = s.shapes.add_table(n, m, Inches(x), Inches(y), Inches(w), Inches(row_h * n))
    tbl = shp.table
    for j, cw in enumerate(col_w): tbl.columns[j].width = Inches(cw)
    for i, r in enumerate(rows):
        tbl.rows[i].height = Inches(row_h)
        for j, v in enumerate(r):
            c = tbl.cell(i, j); c.text = v
            c.margin_left = c.margin_right = Inches(.06); c.margin_top = c.margin_bottom = Inches(.02)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            for p in c.text_frame.paragraphs:
                p.font.size = Pt(size); p.font.bold = (i == 0) or (hl_last and i == n - 1)
                p.alignment = PP_ALIGN.LEFT if (j == 0 and align_first_left) else PP_ALIGN.CENTER
                p.font.color.rgb = WHITE if i == 0 else TX
            c.fill.solid()
            c.fill.fore_color.rgb = BL if i == 0 else (LIGHT if (hl_last and i == n - 1) else WHITE)
    return tbl



# ================= slide 2 =================
clear_instructions(s2)
head(s2, .5, 1.25, 6.4, g("s2h1"))
table(s2, .5, 1.62, 6.4, [g("sel_h")] + [list(r) for r in g("sel")], [1.45, 3.65, 1.3], size=9.5, row_h=.46)
tb(s2, .5, 3.98, 6.4, .62, [g("common")], size=9, color=GR)
head(s2, .5, 4.62, 6.4, g("p2"))
table(s2, .5, 4.98, 6.4, [g("tbl1h")] + [list(r) for r in g("tbl1")], [3.0, 1.7, 1.7], size=10, row_h=.32)
s2.shapes.add_picture(R + "k404_foot_wrist.png", Inches(7.1), Inches(1.35), width=Inches(5.75))
tb(s2, 7.1, 3.4, 5.75, .3, [g("cap_a")], size=10, color=GR)
s2.shapes.add_picture(R + "addicted_foot_wrist.png", Inches(7.1), Inches(3.9), width=Inches(5.75))
tb(s2, 7.1, 5.95, 5.75, .3, [g("cap_b")], size=10, color=GR)
tb(s2, 7.1, 6.5, 5.75, .5, [g("code1")], size=10, color=GR)

# ================= slide 3 =================
clear_instructions(s3)
x0, bw, gap = .5, 2.9, .25
for k, (title, desc, tag) in enumerate(g("pipe")):
    x = x0 + k * (bw + gap)
    provided = k == 3
    tb(s3, x, 1.35, bw, 1.15, [[(title, True)], desc, [(tag, True)]], size=11,
       color=WHITE if provided else TX, fill=BL if provided else LIGHT, anchor=MSO_ANCHOR.MIDDLE, after=2)
    if k < 3:
        a = s3.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + bw + .02), Inches(1.78), Inches(.21), Inches(.28))
        a.fill.solid(); a.fill.fore_color.rgb = BL; a.line.fill.background()
head(s3, .5, 2.65, 5.9, g("prov_h"))
tb(s3, .5, 3.0, 5.9, 1.95, g("prov"), size=10.5, after=4)
head(s3, .5, 4.95, 5.9, g("eval_h"))
tb(s3, .5, 5.3, 5.9, 1.5, g("eval"), size=9.5, after=3)
head(s3, 6.6, 2.65, 6.3, g("cmp_h"))
crow = [g("cmp_hdr")] + [(lab, f"{MA[key]['test']['404']['median']:.1f}", f"{MA[key]['test']['Addicted']['median']:.1f}", note)
                         for key, lab, note in g("cmp")]
ctab = table(s3, 6.6, 3.0, 6.3, crow, [2.3, .65, .85, 2.5], size=8.5, row_h=.245, hl_last=True)
tb(s3, 6.6, 5.0, 6.3, 1.85, g("trial"), size=8.5, after=3)
tb(s3, .5, 6.85, 12.3, .3, [g("code2")], size=10, color=GR)

# ================= slide 4 =================
clear_instructions(s4)
def row(label, fn, fmt):
    return (label, fmt(fn(K["raw"], K)), fmt(fn(K["provided+bonus"], K)), fmt(fn(D["raw"], D)), fmt(fn(D["provided+bonus"], D)))
f1 = lambda v: f"{v:.1f}"; f2 = lambda v: f"{v:.2f}"; f3 = lambda v: f"{v:+.3f}"
L = (lambda a, b: a if KR else b)
rows = [g("tbl2h"),
  row(L("떨림 (mm/frame²)", "Jitter (mm/frame²)"), lambda m, s: m["jitter_mm_per_frame2"], f1),
  row(L("튀는 값 (%)", "Spikes (%)"), lambda m, s: m["spike_percent"], f2),
  row(L("가장 낮은 발 y (m)", "Lowest foot y (m)"), lambda m, s: m["lowest_foot_mean_m"], f3),
  row(L("뼈 길이 CV (%)", "Bone-length CV (%)"), lambda m, s: m["bone_length_cv_percent"], f1),
  (L("프레임 수", "Frames"), f"{K['raw']['frames']}", f"{K['provided+bonus']['frames']}", f"{D['raw']['frames']:,}", f"{D['provided+bonus']['frames']:,}"),
  (L("원본과의 차이 (mm, 평균/중앙)", "Shift from raw (mm, mean/median)"), "-", f"{K['fidelity_mean_joint_shift_mm']:.0f} / {K['fidelity_median_joint_shift_mm']:.0f}", "-", f"{D['fidelity_mean_joint_shift_mm']:.1f} / {D['fidelity_median_joint_shift_mm']:.1f}")]
head(s4, .5, 1.3, 6.6, L("후처리 전후 비교 (복잡 vs 단순)", "Before / After (complex vs simple)"))
table(s4, .5, 1.65, 6.6, rows, [2.1, 1.05, 1.1, 1.1, 1.25], size=9.5, row_h=.42)
cd = CategoryChartData()
cd.categories = g("cats")
cd.add_series("404", [kj, K["provided"]["jitter_mm_per_frame2"], kf])
cd.add_series("Addicted", [dj, D["provided"]["jitter_mm_per_frame2"], df])
gf = s4.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(7.3), Inches(1.3), Inches(5.55), Inches(3.2), cd)
ch = gf.chart
ch.has_legend = True; ch.legend.include_in_layout = False; ch.legend.font.size = Pt(10)
ch.has_title = True
ch.chart_title.text_frame.text = g("chart_t")
ch.chart_title.text_frame.paragraphs[0].font.size = Pt(11); ch.chart_title.text_frame.paragraphs[0].font.bold = True
pl = ch.plots[0]; pl.gap_width = 70; pl.has_data_labels = True
pl.data_labels.font.size = Pt(9); pl.data_labels.number_format = "0"; pl.data_labels.number_format_is_linked = False
pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
pl.series[0].format.fill.solid(); pl.series[0].format.fill.fore_color.rgb = BL
pl.series[1].format.fill.solid(); pl.series[1].format.fill.fore_color.rgb = RGBColor(0x9A, 0xA5, 0xB1)
ch.category_axis.tick_labels.font.size = Pt(9); ch.value_axis.tick_labels.font.size = Pt(9)
ch.value_axis.has_major_gridlines = False; ch.value_axis.maximum_scale = 170; ch.value_axis.minimum_scale = 0
tb(s4, .5, 4.75, 6.6, 1.9, g("take"), size=12, after=8)
s4.shapes.add_picture(R + "method_comparison.png", Inches(7.3), Inches(4.65), width=Inches(5.55))
tb(s4, 7.3, 6.5, 5.55, .45, [g("cap_c")], size=8.5, color=GR)
tb(s4, .5, 6.8, 6.6, .45, [g("code2")], size=8.5, color=GR)

# ================= slide 5 =================
clear_instructions(s5)
from PIL import Image
head(s5, .5, 1.25, 6.6, g("viser_h"))
files = ["k404_glitch", "k404_typical", "addicted_glitch", "addicted_typical"]
cw, chh = 3.1, 2.3
for i, fn in enumerate(files):
    cx = .5 + (i % 2) * 3.3
    cy = 1.62 + (i // 2) * 2.7
    p = f"viser/{fn}.png"
    if os.path.exists(p):
        w, h = Image.open(p).size
        sc = min(cw / w, chh / h)
        s5.shapes.add_picture(p, Inches(cx), Inches(cy), width=Inches(w * sc), height=Inches(h * sc))
    else:
        tb(s5, cx, cy, cw, chh, [[("(Viser capture pending)", False)]], size=10, color=GR, fill=PALE, anchor=MSO_ANCHOR.MIDDLE)
    tb(s5, cx, cy + chh + .02, cw, .3, [g("vcap")[i]], size=9, color=GR)
tb(s5, .5, 6.92, 6.6, .45, [g("vleg")], size=8.5, color=GR)
head(s5, 7.3, 1.25, 5.55, g("an_h"))
tb(s5, 7.3, 1.6, 5.55, 3.4, g("an"), size=10.5, after=6)
tb(s5, 7.3, 4.95, 5.55, .3, [[(g("uni_h"), True)]], size=12, color=BL)
UNI = [f"unity/{n}.png" for n in ("unity_404", "unity_addicted") if os.path.exists(f"unity/{n}.png")]
if UNI:   # screenshots taken in Unity (raw vs final) -> small strip next to the note
    tb(s5, 7.3, 5.25, 3.0, .75, [g("uni")], size=7.5)
    for j, p in enumerate(UNI[:2]):
        w, h = Image.open(p).size
        sc = min(1.2 / w, .72 / h)
        s5.shapes.add_picture(p, Inches(10.4 + j * 1.25), Inches(5.25), width=Inches(w * sc), height=Inches(h * sc))
else:
    tb(s5, 7.3, 5.25, 5.55, .7, [g("uni")], size=8.5)
tb(s5, 7.3, 6.0, 5.55, .95, [[(g("concl"), True)]], size=10.5, color=BL, fill=LIGHT, anchor=MSO_ANCHOR.MIDDLE)

if CONTENT_ONLY:
    lst = prs.slides._sldIdLst
    ids = list(lst)
    for i in (5, 0):
        prs.part.drop_rel(ids[i].rId); lst.remove(ids[i])
prs.save(OUT)
print("saved", OUT, len(prs.slides), "slides")
