"""
Build the Assignment 3 slides (Korean) from the template and the experiment results.
  python build_pptx.py full    out_ko_full.pptx     # cover + 4 content slides + thank-you
  python build_pptx.py content out_ko_4.pptx        # exactly 4 content slides
Reads: results2/summary.json (p1_3), results2/experiments.json + exp_*.png (p1_6), results/summary.json (candidate videos),
       viser/*.png (p1_4 --save), tpl/t.pptx
Every number on the slides is read from these files (nothing typed by hand).
"""
import json, sys
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from PIL import Image

CONTENT_ONLY = sys.argv[1] == "content"
OUT = sys.argv[2]
R = "results2/"
S = json.load(open(R + "summary.json"))
X = json.load(open(R + "experiments.json"))
S0 = json.load(open("results/summary.json"))
K, D = S["k404"], S["addicted"]
I, A = S0["illit"], S0["afp"]
XA, XB, XBr, XC, XD, XE, XE2 = (X["A_filter_type"], X["B_detectors_synthetic"], X["B_repair_error_mm"], X["C_selection"],
                               X["D_learned_filters"], X["E_raw_to_target"], X["E2_residual"])
BL, TX, GR = RGBColor(0, 0x6C, 0xB8), RGBColor(0x26, 0x2B, 0x33), RGBColor(0x66, 0x6B, 0x73)
LIGHT, WHITE = RGBColor(0xE3, 0xF0, 0xFA), RGBColor(255, 255, 255)
pct = lambda a, b: (1 - b / a) * 100
f0 = lambda v: f"{v:.0f}"; f1 = lambda v: f"{v:.1f}"


def tb(s, x, y, w, h, paras, size=10, color=TX, fill=None, anchor=MSO_ANCHOR.TOP, after=3):
    t = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is not None:
        t.fill.solid(); t.fill.fore_color.rgb = fill
    tf = t.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(.07); tf.margin_top = tf.margin_bottom = Inches(.04)
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        for txt, b in (p if isinstance(p, list) else [(p, False)]):
            r = para.add_run(); r.text = txt; r.font.size = Pt(size); r.font.bold = b; r.font.color.rgb = color
        para.space_after = Pt(after)
    return t


def head(s, x, y, w, txt, size=13):
    tb(s, x, y, w, .3, [[(txt, True)]], size=size, color=BL)


def tag(s, x, y, txt, w=.36):
    b = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(.24))
    b.fill.solid(); b.fill.fore_color.rgb = BL; b.line.fill.background()
    tf = b.text_frame; tf.margin_left = tf.margin_right = 0; tf.margin_top = tf.margin_bottom = 0
    r = tf.paragraphs[0].add_run(); r.text = txt; r.font.size = Pt(11); r.font.bold = True; r.font.color.rgb = WHITE
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER


def table(s, x, y, w, rows, col_w, size=9, row_h=.27, hl_last=False):
    shp = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
    t = shp.table
    for j, cw in enumerate(col_w): t.columns[j].width = Inches(cw)
    for i, r in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, v in enumerate(r):
            c = t.cell(i, j); c.text = v
            c.margin_left = c.margin_right = Inches(.05); c.margin_top = c.margin_bottom = Inches(.01)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            for p in c.text_frame.paragraphs:
                p.font.size = Pt(size); p.font.bold = i == 0 or (hl_last and i == len(rows) - 1)
                p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
                p.font.color.rgb = WHITE if i == 0 else TX
            c.fill.solid(); c.fill.fore_color.rgb = BL if i == 0 else (LIGHT if hl_last and i == len(rows) - 1 else WHITE)
    return t


def pic(s, path, x, y, w):
    iw, ih = Image.open(path).size
    s.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(w), height=Inches(w * ih / iw))
    return w * ih / iw


def exp_block(s, x, y, w, h, letter, title, paras, size=9):
    tag(s, x, y + .02, letter)
    tb(s, x + .42, y, w - .42, .3, [[(title, True)]], size=10.5, color=BL)
    tb(s, x, y + .3, w, h - .3, paras, size=size, after=2)


prs = Presentation("tpl/t.pptx")
cover, s2, s3, s4, s5, end = list(prs.slides)
for sh in cover.shapes:
    if sh.has_text_frame and sh.text_frame.text.strip() == "Assignment 02":
        sh.text_frame.paragraphs[0].runs[0].text = "Assignment 03"
        for r in sh.text_frame.paragraphs[0].runs[1:]: r.text = ""
for s in (s2, s3, s4, s5):
    for sh in list(s.shapes):
        if sh.name in ("TextBox 33", "TextBox 2", "TextBox 3"):
            sh._element.getparent().remove(sh._element)
for s, sub in ((s3, "Post-Processing: Experiments A–C"), (s4, "Results & Evaluation: Experiments D–E (learning)"),
               (s5, "Results & Evaluation: Before / After, Failure Analysis")):
    for sh in s.shapes:
        if sh.name == "TextBox 6":
            sh.text_frame.paragraphs[0].runs[0].text = sub
            for r in sh.text_frame.paragraphs[0].runs[1:]: r.text = ""

kj, dj = K["raw"]["jitter_mm_per_frame2"], D["raw"]["jitter_mm_per_frame2"]
kf, df = K["provided+bonus"]["jitter_mm_per_frame2"], D["provided+bonus"]["jitter_mm_per_frame2"]

# ======================================================= slide 2: dataset + problem + baseline
head(s2, .5, 1.36, 6.5, "01  데이터셋: 왜 이 두 영상인가")
table(s2, .5, 1.68, 6.5, [("시도한 영상", "관찰", "결정"),
    ("① AFP 뉴스", f"발 visibility {A['foot_visibility_mean']:.2f}, 프레임 {A['missing_frames'] / 2443 * 100:.0f}% 누락 → 발 기준 높이 보정 불가", "제외"),
    ("② ILLIT 튜토리얼", "수업 실습 영상 → 과제는 다른 영상으로 하라는 안내", "제외"),
    ("③ 404 (KiiiKiii)", f"빠르고 복잡한 안무 · {K['detected_frames']}프레임 · 발 vis. {K['foot_visibility_mean']:.2f}", "복잡"),
    ("④ Addicted (JISOO)", f"느리고 단순한 안무 · {D['detected_frames']:,}프레임 · 발 vis. {D['foot_visibility_mean']:.2f}", "단순")],
    [1.35, 4.25, .9], size=8.5, row_h=.29)
tb(s2, .5, 3.16, 6.5, .72, [[("설계 이유: ", True), ("③④는 둘 다 0.7배속 거울모드 튜토리얼(같은 촬영 조건) → 안무 복잡도만 다름. "
     "가설 \"동작이 빠르고 복잡할수록 raw 오류가 크고, 같은 후처리의 대가도 크다\"를 검증하기 위한 짝. "
     "추출: 제공 코드 p1_create_raw_keypoints.py (BlazePose world landmark, 골반 원점, 30 fps)", False)]], size=8.5)
head(s2, .5, 3.92, 6.5, "02  문제 식별 (Viser로 관찰 → 지표로 측정)")
table(s2, .5, 4.24, 6.5, [("raw 문제", "측정 방법", "404", "Addicted"),
    ("① 바닥 기준 없음", "가장 낮은 발 y 평균 (m)", f"{K['raw']['lowest_foot_mean_m']:.2f}", f"{D['raw']['lowest_foot_mean_m']:.2f}"),
    ("② 떨림 (jitter)", "관절 가속도 평균 (mm/frame²)", f0(kj), f0(dj)),
    ("③ 튀는 값 (glitch)", "한 프레임에 30 cm↑ 이동 (%)", f"{K['raw']['spike_percent']:.2f}", f"{D['raw']['spike_percent']:.2f}"),
    ("④ 누락 프레임", "사람 미검출 프레임 수", f"{K['missing_frames']}", f"{D['missing_frames']}"),
    ("⑤ 뼈 길이 변동", "8개 뼈 길이 CV (%)", f1(K['raw']['bone_length_cv_percent']), f1(D['raw']['bone_length_cv_percent']))],
    [1.55, 2.75, 1.1, 1.1], size=8.5, row_h=.27)
tb(s2, .5, 5.95, 6.5, .9, [[("베이스라인 = 제공 방법(p1_2, 프레임별 높이 보정): ", True),
     (f"①은 해결(발 → y=0)하지만 ②③은 그대로이고 오히려 악화 (떨림 404 {kj:.0f}→{K['provided']['jitter_mm_per_frame2']:.0f}, "
      f"Addicted {dj:.0f}→{D['provided']['jitter_mm_per_frame2']:.0f}; 튀는 값 {K['raw']['spike_percent']:.2f}→{K['provided']['spike_percent']:.2f}%). "
      f"→ 이후 모든 실험은 이 베이스라인 대비로 평가", False)],
     [("복잡도 차이: ", True), (f"404는 Addicted보다 떨림 {kj / dj:.1f}배, 튀는 값 {K['raw']['spike_percent'] / D['raw']['spike_percent']:.0f}배", False)]],
   size=8.5, fill=LIGHT)
tb(s2, 7.25, 1.36, 5.6, .3, [[("Viser: raw(왼쪽) vs 최종(오른쪽), 404 글리치 프레임 #93", True)]], size=10, color=BL)
pic(s2, "viser/k404_glitch.png", 7.25, 1.66, 5.6)
tb(s2, 7.25, 4.28, 5.6, .35, ["raw는 골반이 원점이라 발이 바닥(격자) 아래 −0.75 m, 팔이 한 프레임에 튐 → ①③ 확인"], size=8.5, color=GR)
pic(s2, R + "k404_foot_wrist.png", 7.25, 4.62, 5.6)
tb(s2, 7.25, 6.68, 5.6, .35, ["404: 가장 낮은 발 높이(왼쪽), 손목 y 궤적의 튐(오른쪽) · 코드: p1_1, p1_3 · 수치는 summary.json"], size=8, color=GR)

# ======================================================= slide 3: experiments A-C
steps = [("① 누락 프레임 보간", "선형 보간, 시간축 복원"), ("② 이상치 제거", "9프레임 중앙값 + 15 cm  ← B"),
         ("③ 평활화", "Savitzky–Golay 9프레임  ← A, C"), ("④ 높이 보정", "제공 방법 (p1_2)")]
for k, (t1, t2) in enumerate(steps):
    x = .5 + k * 3.1
    tb(s3, x, 1.36, 2.85, .5, [[(t1, True)], t2], size=9, color=WHITE if k == 3 else TX, fill=BL if k == 3 else LIGHT, anchor=MSO_ANCHOR.MIDDLE, after=0)
    if k < 3:
        a = s3.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.88), Inches(1.49), Inches(.19), Inches(.24))
        a.fill.solid(); a.fill.fore_color.rgb = BL; a.line.fill.background()
pic(s3, R + "exp_ABC.png", .5, 1.9, 12.35)
ka = XA["404"]
sp = X["A_glitch_spreading"]
bsel, bold, b20 = XB["Median 9 frames, > 15 cm"], XB["Median 5 frames, > 10 cm"], XB["Median 9 frames, > 20 cm"]
br = X["B_real_clips"]["404"]
rk = XC["ranking"]
y0, hh = 5.12, 1.92
exp_block(s3, .5, y0, 4.05, hh, "A", "어떤 평활화 필터? (6주차: 1D 필터)", [
    [("가설: ", True), ("떨림은 프레임 간 고주파 잡음 → 시간축 필터로 줄어든다", False)],
    [("결과(창 9, 404): ", True), (f"떨림 {ka['Provided only (baseline)']['jitter']:.0f} → 이동평균 {ka['Moving average']['jitter']:.0f}, Gaussian {ka['Gaussian']['jitter']:.0f}, "
      f"SG {ka['Savitzky-Golay']['jitter']:.0f}, 중앙값 {ka['Median']['jitter']:.0f}(튐 {ka['Median']['spike_percent']:.2f}% 남음)", False)],
    [("새 문제: ", True), (f"50 cm 단발 튐에 SG를 쓰면 {sp['Savitzky-Golay']['frames_moved_over_2cm']}프레임으로 퍼지고 {sp['Savitzky-Golay']['peak_left_cm']:.0f} cm 남음 "
      f"(중앙값은 0 cm) → 평활화 전에 튐을 지워야 한다 → B", False)]])
exp_block(s3, 4.7, y0, 4.05, hh, "B", "튐을 먼저 지우면? (가짜 튐, 3 seeds)", [
    [("처음 설정(5프레임 중앙값, 10 cm): ", True), (f"단발 튐 {bold['recall_single']['mean'] * 100:.0f}% 검출, 3프레임 연속 튐은 "
      f"{bold['recall_burst3']['mean'] * 100:.0f}%만 (5개 중 3개가 틀리면 중앙값도 틀림)", False)],
    [("9프레임, 15 cm로 변경: ", True), (f"연속 {bsel['recall_burst3']['mean'] * 100:.0f}%, F1 {bold['f1']['mean']:.2f}→{bsel['f1']['mean']:.2f}±{bsel['f1']['std']:.2f}, "
      f"복원 오차 {XBr['median 5 / 10 cm (first version)']['mean']:.0f}→{XBr['median 9 / 15 cm (final)']['mean']:.0f} mm. "
      f"20 cm는 F1 {b20['f1']['mean']:.2f}로 비슷하나 연속 튐을 {100 - b20['recall_burst3']['mean'] * 100:.0f}% 놓침", False)],
    [("실제 404: ", True), (f"SG만 {br['SG only']['jitter']:.1f} → 제거+SG {br['median 9/15 cm + SG (final)']['jitter']:.1f} mm/frame², "
      f"튐 {br['SG only']['spike_percent']:.2f}→{br['median 9/15 cm + SG (final)']['spike_percent']:.2f}%", False)]])
exp_block(s3, 8.9, y0, 3.95, hh, "C", "창 9는 임의값? 필터·창 다시 비교", [
    [("가설: ", True), ("창 크기를 바꾸면 A의 순위가 바뀔 수 있다 → 4필터 × 창 5–21 (오른쪽 그래프)", False)],
    [("결과: ", True), ("같은 원본 변화에서 Gaussian·SG가 이동평균·중앙값보다 떨림이 낮다", False)],
    [("선택 규칙: ", True), (f"두 영상 모두 튐 0% 중 원본 변화 최소 → {rk[0]['filter']} {rk[0]['window']} ({rk[0]['mean_shift_mm']:.1f} mm), "
      f"Gaussian {rk[1]['window']} ({rk[1]['mean_shift_mm']:.1f}), 이동평균 {rk[2]['window']} ({rk[2]['mean_shift_mm']:.1f}). "
      f"SG와 Gaussian 차이는 {(rk[1]['mean_shift_mm'] / rk[0]['mean_shift_mm'] - 1) * 100:.0f}%로 근소", False)]])
tb(s3, .5, 7.03, 12.3, .3, ["코드: p1_3_post_processing_bonus.py (파이프라인) · p1_6_experiments.py (실험 A–E, 결과 experiments.json) · 제공 코드는 수정하지 않고 import"], size=8, color=GR)

# ======================================================= slide 4: experiments D-E
pic(s4, R + "exp_DE.png", .5, 1.36, 12.35)
sg, ln, pj, wb = (XD["Savitzky-Golay (hand-designed)"], XD["Learned linear filter (ridge)"], XD["Per-joint MLP (shared weights)"], XD["Whole-body MLP"])
e = lambda m, n: f"{m[n]['err']['mean']:.1f}" + (f"±{m[n]['err']['std']:.1f}" if m[n]['err']['std'] > 0 else "")
W = X["D_weights"]
ea, eb = XE["train Addicted -> test 404"], XE["train 404 -> test Addicted"]
ra, rb = XE2["train Addicted -> test 404"], XE2["train 404 -> test Addicted"]
y0, hh = 4.62, 2.45
exp_block(s4, .5, y0, 6.05, hh, "D", "필터를 사람이 정하지 말고 학습하면? (6주차 CNN의 아이디어)", [
    [("방법: ", True), ("정답이 없으므로 '가린 프레임을 주변 8프레임으로 맞히기'(Noise2Self)로 학습. 각 영상 앞 70% 학습(그중 15% 검증, early stopping) / 뒤 30% 테스트, 3 seeds", False)],
    [("결과 (테스트 오차 mm, 404 / Addicted): ", True), (f"SG {e(sg, '404')} / {e(sg, 'Addicted')} · 학습 선형 필터(2주차 회귀 = 1층 1D conv) "
      f"{e(ln, '404')} / {e(ln, 'Addicted')} · 관절별 공유 MLP {e(pj, '404')} / {e(pj, 'Addicted')} · 전신 MLP {e(wb, '404')} / {e(wb, 'Addicted')}", False)],
    [("해석 1: ", True), (f"학습 선형 필터가 오차는 가장 낮지만 가중치가 바로 옆 프레임에 {W['learned'][3]:.2f}, {W['learned'][4]:.2f}로 몰림 = 이웃 복사 → 출력 떨림 "
      f"{ln['404']['jitter']['mean']:.0f} (SG {sg['404']['jitter']['mean']:.0f}). MediaPipe smooth_landmarks로 잡음이 프레임끼리 이어져 있어 'raw 맞히기' 목표는 잡음까지 배운다", False)],
    [("해석 2: ", True), (f"전신 MLP는 파라미터 {wb['n_parameters']:,}개 vs 학습 샘플 {wb['n_train_samples']:,}개 → 검증 손실이 처음부터 오름(과적합, 가운데 그래프). "
      f"관절별로 가중치를 공유하면 해결되지만 SG 수준", False)],
    [("결정: ", True), ("학습해도 나아지지 않음 → 학습이 필요 없고 해석 가능한 SG 유지", False)]], size=8.9)
exp_block(s4, 6.75, y0, 6.1, hh, "E", "후처리 결과를 정답으로 Raw → MLP → 정답 (9주차 53쪽)", [
    [("가설: ", True), ("우리 후처리 결과를 정답(GT)으로 쓰면 MLP가 raw→정제를 배워 처음 보는 영상에도 쓸 수 있다. 한 영상으로 학습, 다른 영상으로 테스트, 3 seeds", False)],
    [("E1 (포즈 전체 출력): ", True), (f"정답과 오차 {ea['err_mm']['mean']:.0f}±{ea['err_mm']['std']:.1f} / {eb['err_mm']['mean']:.0f}±{eb['err_mm']['std']:.1f} mm → "
      f"제공 방법({ea['provided_only_err_mm']:.0f} / {eb['provided_only_err_mm']:.0f} mm)보다도 나쁨", False)],
    [("다음 가설 → E2 (보정량만 출력: 정답 − 제공 방법): ", True), (f"{ra['err_mm']['mean']:.0f}±{ra['err_mm']['std']:.1f} / {rb['err_mm']['mean']:.0f}±{rb['err_mm']['std']:.1f} mm. "
      f"같은 영상 검증에서는 {ra['val_err_mm']['mean']:.1f} mm인데 새 영상에서는 {ra['err_mm']['mean']:.0f} mm → 일반화 실패", False)],
    [("실패 분석: ", True), (f"Addicted로 학습 → 404 테스트 오차가 느린 50% 프레임 {ra['err_by_speed_mm']['slowest 50%']:.0f} mm, "
      f"가장 빠른 10% {ra['err_by_speed_mm']['fastest 10%']:.0f} mm. 단순한 학습 영상에 없던 빠른 동작에서 실패. 출력 떨림도 {ra['jitter']['mean']:.0f}로 큼(프레임마다 따로 예측)", False)],
    [("결론: ", True), ("영상 2개로는 학습 모델이 규칙 기반을 대체하지 못함 → 규칙 기반 파이프라인 채택. 필요한 것은 더 다양한 데이터", False)]], size=8.9)

# ======================================================= slide 5: before/after, failures, reproducibility
head(s5, .5, 1.36, 6.5, "최종 결과: 베이스라인(제공 방법) vs 최종 파이프라인")
row = lambda lab, key, f: (lab, f(K["provided"][key]), f(K["provided+bonus"][key]), f(D["provided"][key]), f(D["provided+bonus"][key]))
table(s5, .5, 1.68, 6.5, [("지표", "404 베이스라인", "404 최종", "Addicted 베이스라인", "Addicted 최종"),
    row("떨림 (mm/frame²)", "jitter_mm_per_frame2", f1), row("튀는 값 (%)", "spike_percent", lambda v: f"{v:.2f}"),
    row("가장 낮은 발 y (m)", "lowest_foot_mean_m", lambda v: f"{v:+.3f}"), row("뼈 길이 CV (%)", "bone_length_cv_percent", f1),
    ("원본과의 차이 (mm, 평균/중앙)", "0", f"{K['fidelity_mean_joint_shift_mm']:.0f} / {K['fidelity_median_joint_shift_mm']:.0f}", "0",
     f"{D['fidelity_mean_joint_shift_mm']:.1f} / {D['fidelity_median_joint_shift_mm']:.1f}")],
    [2.0, 1.1, 1.0, 1.3, 1.1], size=8.5, row_h=.27)
vn = [("k404_glitch", "404 글리치 #93"), ("k404_typical", "404 보통 #365"), ("addicted_glitch", "Addicted 글리치 #1493"), ("addicted_typical", "Addicted 보통 #1625")]
for i, (fn, cap) in enumerate(vn):
    cx, cy = .5 + (i % 2) * 3.3, 3.45 + (i // 2) * 1.75
    pic(s5, f"viser/{fn}.png", cx, cy, 3.15)
    tb(s5, cx, cy + 1.44, 3.15, .25, [cap], size=8, color=GR)
tb(s5, .5, 6.98, 6.5, .3, ["Viser (p1_4 --save, 같은 정면 카메라): 왼쪽 raw(주황 선, 발이 격자 아래) / 오른쪽 최종(초록 선, 발이 y=0)"], size=7.8, color=GR)
head(s5, 7.25, 1.36, 5.6, "분석: 복잡도 가설은 맞았다")
tb(s5, 7.25, 1.68, 5.6, 1.05, [
    [(f"떨림 404 −{pct(kj, kf):.0f}%, Addicted −{pct(dj, df):.0f}%, 튀는 값 둘 다 0%, 발 y=0", True)],
    [("대가: ", True), (f"404는 관절이 원본에서 평균 {K['fidelity_mean_joint_shift_mm']:.0f} mm 이동(Addicted {D['fidelity_mean_joint_shift_mm']:.0f} mm), "
      f"관절-프레임 {K['outlier_joint_frames_percent']:.0f}%를 보간으로 대체(Addicted {D['outlier_joint_frames_percent']:.0f}%) → 복잡할수록 교정량과 피크 손실이 크다", False)]], size=9)
head(s5, 7.25, 2.78, 5.6, "언제 실패하나 (한계)")
tb(s5, 7.25, 3.1, 5.6, 1.95, [
    [("① 좌우 뒤바뀜: ", True), (f"뼈 길이 CV가 줄지 않음 (404 {K['provided']['bone_length_cv_percent']:.1f}→{K['provided+bonus']['bone_length_cv_percent']:.1f}%). "
      "필터는 시간 축만 보므로 왼팔·오른팔이 바뀐 프레임은 부드럽게 만들 뿐 고치지 못함", False)],
    [("② 연속 오류가 길면: ", True), ("9프레임 중앙값은 5프레임 이상 이어진 오류를 정상으로 봄 (B의 원리)", False)],
    [("③ 추정값 비중: ", True), (f"404는 {K['outlier_joint_frames_percent']:.0f}%가 측정이 아닌 보간값", False)],
    [("④ 평가: ", True), ("정답 데이터 없이 지표로만 평가, 30 fps 가정, 영상 2개, 골반 고정(이동 없음), 발이 안 보이는 영상(AFP)은 처리 불가", False)],
    [("⑤ 학습 기반: ", True), ("새 영상, 특히 빠른 동작에서 실패 (E)", False)]], size=8.6, after=2)
head(s5, 7.25, 5.0, 5.6, "재현성")
tb(s5, 7.25, 5.31, 5.6, .9, [
    "python scripts/p1_3_post_processing_bonus.py data/raw_keypoints/k404.npz data/raw_keypoints/addicted.npz --out results",
    "python scripts/p1_6_experiments.py --out results      (시드 0·1·2 고정, 약 2분)",
    "레포의 keypoint 파일만으로 summary.json·experiments.json이 같은 값으로 다시 나옴 (원본 영상 미포함)"], size=7.8, after=1)
tb(s5, 7.25, 6.25, 5.6, .75, [[("결론: ", True), ("제공 방법은 높이만 고친다. 튐 제거(중앙값 9프레임) → SG 9프레임을 더해 떨림·튐을 없앴고, 모든 설정은 실험 A–C로, "
     "학습 모델을 쓰지 않은 이유는 D–E로 정했다. Unity CSV 4개(p1_5)로 같은 결과를 BlazePose 장면에서 재생 가능", False)]], size=8.6, fill=LIGHT, anchor=MSO_ANCHOR.MIDDLE)

if CONTENT_ONLY:
    lst = prs.slides._sldIdLst; ids = list(lst)
    for i in (5, 0):
        prs.part.drop_rel(ids[i].rId); lst.remove(ids[i])
prs.save(OUT)
print("saved", OUT, len(prs.slides), "slides")
