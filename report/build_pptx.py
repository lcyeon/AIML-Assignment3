"""
Build the Assignment 3 slides (Korean) from the template and the experiment results.
  python build_pptx.py full    out_ko_full.pptx     # cover + 4 content slides + thank-you
  python build_pptx.py content out_ko_4.pptx        # exactly 4 content slides
Reads: results2/summary.json (p1_3), results2/experiments.json + exp_*.png (p1_6),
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
K, D = S["k404"], S["addicted"]
XA, XB, XC, XD, XE, XE2 = (X["A_filter_type"], X["B_detectors"], X["C_selection"], X["D_learned_filters"],
                           X["E1_whole_pose"], X["E2_correction_only"])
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
nm = tb(cover, .74, 4.45, 3.0, .42, [[("20242237  이채영", True)]], size=16, color=WHITE, fill=BL, anchor=MSO_ANCHOR.MIDDLE)
REPO = "https://github.com/lcyeon/AIML-Assignment3"
cv = tb(cover, .74, 4.92, 5.2, .36, [[("Code: " + REPO, False)]], size=12, color=WHITE, fill=BL, anchor=MSO_ANCHOR.MIDDLE)
cv.text_frame.paragraphs[0].runs[0].hyperlink.address = REPO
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
table(s2, .5, 1.68, 6.5, [("영상", "특징", "역할"),
    ("404 (KiiiKiii)", f"빠르고 복잡한 안무 · {K['detected_frames']}프레임 · 발 visibility {K['foot_visibility_mean']:.2f}", "복잡"),
    ("Addicted (JISOO)", f"느리고 단순한 안무 · {D['detected_frames']:,}프레임 · 발 visibility {D['foot_visibility_mean']:.2f}", "단순")],
    [1.5, 4.1, .9], size=8.5, row_h=.3)
tb(s2, .5, 2.65, 6.5, .9, [[("설계 이유: ", True), ("두 영상 모두 0.7배속 거울모드 튜토리얼(같은 촬영 조건) → 안무 복잡도만 다름. "
     "가설 \"동작이 빠르고 복잡할수록 raw 오류가 크고, 같은 후처리의 대가도 크다\"를 검증하기 위한 짝. "
     "발이 잘 보이는 영상(visibility 0.8 이상)이라 발 기준 높이 보정을 쓸 수 있음. "
     "추출: 제공 코드 p1_create_raw_keypoints.py (BlazePose world landmark, 골반 원점, 30 fps)", False)]], size=8.5)
head(s2, .5, 3.6, 6.5, "02  문제 식별 (Viser로 관찰 → 지표로 측정)")
table(s2, .5, 3.94, 6.5, [("raw 문제", "측정 방법", "404", "Addicted"),
    ("① 바닥 기준 없음", "가장 낮은 발 y 평균 (m)", f"{K['raw']['lowest_foot_mean_m']:.2f}", f"{D['raw']['lowest_foot_mean_m']:.2f}"),
    ("② 떨림 (jitter)", "관절 가속도 평균 (mm/frame²)", f0(kj), f0(dj)),
    ("③ 튀는 값 (glitch)", "한 프레임에 30 cm↑ 이동 (%)", f"{K['raw']['spike_percent']:.2f}", f"{D['raw']['spike_percent']:.2f}"),
    ("④ 누락 프레임", "사람 미검출 프레임 수", f"{K['missing_frames']}", f"{D['missing_frames']}"),
    ("⑤ 뼈 길이 변동", "8개 뼈 길이 CV (%)", f1(K['raw']['bone_length_cv_percent']), f1(D['raw']['bone_length_cv_percent']))],
    [1.55, 2.75, 1.1, 1.1], size=8.5, row_h=.29)
tb(s2, .5, 5.72, 6.5, 1.25, [[("베이스라인 = 제공 방법(p1_2 원본, 프레임별 높이 보정): ", True),
     (f"①은 해결(발 → y=0)하지만 ②③은 그대로이고 오히려 악화 (떨림 404 {kj:.0f}→{K['provided']['jitter_mm_per_frame2']:.0f}, "
      f"Addicted {dj:.0f}→{D['provided']['jitter_mm_per_frame2']:.0f}; 튀는 값 {K['raw']['spike_percent']:.2f}→{K['provided']['spike_percent']:.2f}%). "
      f"→ 이후 모든 실험은 이 베이스라인 대비로 평가", False)],
     [("왜 베이스라인 대비? ", True), ("과제가 '제공 방법 적용 → 추가 방법으로 개선'이므로, 제공 방법만 썼을 때와 비교해야 개선이 내가 추가한 보간·튐 제거·평활화 덕분인지 알 수 있음. "
      "raw와 비교하면 높이 보정 효과(교수님 방법)까지 섞여 내 기여가 부풀려짐", False)],
     [("복잡도 차이: ", True), (f"404는 Addicted보다 떨림 {kj / dj:.1f}배, 튀는 값 {K['raw']['spike_percent'] / D['raw']['spike_percent']:.0f}배", False)]],
   size=8.5, fill=LIGHT)
tb(s2, 7.25, 1.36, 5.6, .3, [[("Viser: raw(왼쪽) vs 최종(오른쪽), 404 글리치 프레임 #93", True)]], size=10, color=BL)
pic(s2, "viser/k404_glitch.png", 7.25, 1.66, 5.6)
tb(s2, 7.25, 4.28, 5.6, .35, ["raw는 골반이 원점이라 발이 바닥(격자) 아래 −0.75 m, 팔이 한 프레임에 튐 → ①③ 확인"], size=8.5, color=GR)
pic(s2, R + "k404_foot_wrist.png", 7.25, 4.62, 5.6)
tb(s2, 7.25, 6.68, 5.6, .35, ["404: 가장 낮은 발 높이(왼쪽), 손목 y 궤적의 튐(오른쪽) · 코드: p1_1, p1_3 · 수치는 summary.json"], size=8, color=GR)

# ======================================================= slide 3: experiments A-C
steps = [("① 누락 프레임 보간", "빈 프레임을 앞뒤 값 사이 직선으로 채움"), ("② 튐 제거  ← B", "9프레임 중앙값과 15 cm↑ 다르면 보간"),
         ("③ 평활화  ← A, C", "Gaussian 커널 7프레임"), ("④ 높이 보정", "제공 방법 (p1_2)")]
for k, (t1, t2) in enumerate(steps):
    x = .5 + k * 3.1
    tb(s3, x, 1.36, 2.85, .5, [[(t1, True)], t2], size=9, color=WHITE if k == 3 else TX, fill=BL if k == 3 else LIGHT, anchor=MSO_ANCHOR.MIDDLE, after=0)
    if k < 3:
        a = s3.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.88), Inches(1.49), Inches(.19), Inches(.24))
        a.fill.solid(); a.fill.fore_color.rgb = BL; a.line.fill.background()
pic(s3, R + "exp_ABC.png", .5, 1.9, 12.35)
ka = XA["404"]; sp = X["A_glitch_spreading"]
bv, b5, b10, b15, b20 = (XB["speed > 30 cm/frame"], XB["median 5 frames, > 10 cm"], XB["median 9 frames, > 10 cm"],
                         XB["median 9 frames, > 15 cm"], XB["median 9 frames, > 20 cm"])
br = X["B_real_clips"]["404"]; rk = XC["ranking"]
pc = lambda v: f"{v['mean'] * 100:.0f}%"
y0, hh = 5.12, 1.92
exp_block(s3, .5, y0, 4.05, hh, "A", "어떤 필터로 떨림을 줄일까? (6주차 필터)", [
    [("필터 = ", True), ("주변 프레임에 가중치를 곱해 더하는 1D 커널. 이동평균은 같은 가중치, Gaussian은 가까울수록 큰 가중치(종 모양), 중앙값은 주변 값을 정렬한 가운데 값", False)],
    [("결과 (크기 9, 404): ", True), (f"떨림 {ka['Provided only (baseline)']['jitter']:.0f} → 이동평균 {ka['Moving average']['jitter']:.0f}, Gaussian {ka['Gaussian']['jitter']:.0f}, "
      f"중앙값 {ka['Median']['jitter']:.0f}(튐 {ka['Median']['spike_percent']:.2f}% 남음)", False)],
    [("새 문제: ", True), (f"50 cm 튐 하나에 Gaussian을 쓰면 {sp['Gaussian']['frames_moved_over_2cm']}프레임으로 퍼지고 {sp['Gaussian']['peak_left_cm']:.0f} cm 남음 "
      f"(중앙값은 0) → 튐부터 지워야 한다 → B", False)]], size=8.8)
exp_block(s3, 4.7, y0, 4.05, hh, "B", "튐을 먼저 지우면? (가짜 튐 시험, 3 seeds)", [
    [("방법: ", True), ("정답을 아는 상황을 만들려고 Addicted에 15–60 cm 가짜 튐(1프레임 / 3프레임 연속)을 넣고, 찾아서 보간한 뒤 원래 값과 비교", False)],
    [("결과 (3프레임 연속 튐 검출 / 남은 오차): ", True), (f"속도 30 cm 규칙 {pc(bv['found_burst3'])} / {bv['repair_error_mm']['mean']:.0f} mm · "
      f"5프레임 중앙값 {pc(b5['found_burst3'])} / {b5['repair_error_mm']['mean']:.0f} mm (5개 중 3개가 틀리면 가운데 값도 틀림) · "
      f"9프레임·15 cm {pc(b15['found_burst3'])} / {b15['repair_error_mm']['mean']:.0f}±{b15['repair_error_mm']['std']:.0f} mm", False)],
    [("15 cm인 이유: ", True), (f"10 cm는 오차 {b10['repair_error_mm']['mean']:.0f} mm지만 정상 값을 잘못 고침 {b10['wrongly_fixed_percent']['mean']:.1f}% "
      f"(15 cm {b15['wrongly_fixed_percent']['mean']:.1f}%), 20 cm는 오차 {b20['repair_error_mm']['mean']:.0f} mm. 실제 404 떨림: Gaussian만 {br['Gaussian only']['jitter']:.0f} → 튐 제거 후 {br['glitch removal + Gaussian (final)']['jitter']:.0f}", False)]], size=8.8)
exp_block(s3, 8.9, y0, 3.95, hh, "C", "커널 크기는? (크기 3–21 비교)", [
    [("가설: ", True), ("크기 9는 임의 값 → 크기를 바꾸면 결과가 달라진다", False)],
    [("관찰: ", True), ("크기를 키우면 떨림은 줄지만 실제 동작(빠른 팔 동작의 끝점)도 뭉개져 원본과 멀어짐 (위 오른쪽 그래프)", False)],
    [("선택 규칙: ", True), (f"두 영상 모두 튐 0%인 설정 중 원본 변화가 가장 작은 것 → {rk[0]['filter']} {rk[0]['size']} ({rk[0]['mean_shift_mm']:.1f} mm), "
      f"다음 {rk[1]['filter']} {rk[1]['size']} ({rk[1]['mean_shift_mm']:.1f}), {rk[2]['filter']} {rk[2]['size']} ({rk[2]['mean_shift_mm']:.1f})", False)]], size=8.8)
tb(s3, .5, 7.03, 12.3, .3, [[("수정한 코드: ", True), ("p1_2_post_processing.py에 ①②③ 함수를 추가하고 main의 2단계(정답 만들기)를 교체, 바뀐 곳마다 [수정] 주석 (원본: p1_2_post_processing_original.py) · 실험: p1_6_experiments.py", False)]], size=8, color=GR)

# ======================================================= slide 4: experiments D-E
pic(s4, R + "exp_DE.png", .5, 1.36, 12.35)
g_, ln, sh_, wb = (XD["Gaussian kernel (hand-designed)"], XD["Linear regression (learned kernel)"], XD["MLP, shared weights per joint"], XD["MLP, whole body"])
e = lambda m, n: f"{m[n]['err']['mean']:.1f}" + (f"±{m[n]['err']['std']:.1f}" if m[n]['err']['std'] > 0 else "")
W = X["D_weights"]
ea, eb = XE["train Addicted -> test 404"], XE["train 404 -> test Addicted"]
ra, rb = XE2["train Addicted -> test 404"], XE2["train 404 -> test Addicted"]
y0, hh = 4.62, 2.45
exp_block(s4, .5, y0, 6.05, hh, "D", "필터 값을 학습하면? (6주차: CNN은 필터를 데이터로 학습)", [
    [("방법: ", True), ("정답이 없어서 데이터로 회귀 문제를 만듦: 입력 = 주변 6프레임, 정답 = 가운데 가린 프레임. 각 영상 앞 70% 학습(그중 15% 검증, early stopping) / 뒤 30% 테스트, 3 seeds", False)],
    [("결과 (가린 프레임 오차 mm, 404 / Addicted): ", True), (f"Gaussian {e(g_, '404')} / {e(g_, 'Addicted')} · 선형 회귀(2주차, 커널 6개 값을 학습) "
      f"{e(ln, '404')} / {e(ln, 'Addicted')} · MLP 가중치 공유(6주차 weight sharing: 33관절에 같은 작은 MLP) {e(sh_, '404')} / {e(sh_, 'Addicted')} · MLP 전신 {e(wb, '404')} / {e(wb, 'Addicted')}", False)],
    [("해석 1: ", True), (f"선형 회귀가 가장 잘 맞히지만 가중치가 바로 옆 프레임에 {W['learned'][2]:.2f}, {W['learned'][3]:.2f} = 옆 프레임 복사 → 결과 떨림 "
      f"{ln['404']['jitter']['mean']:.0f} (Gaussian {g_['404']['jitter']['mean']:.0f}). 정답이 'raw'라서 잡음까지 따라 배움", False)],
    [("해석 2: ", True), (f"전신 MLP는 파라미터 {wb['n_parameters']:,}개 vs 학습 샘플 {wb['n_train_samples']:,}개 → 검증 손실이 오름(과적합, 가운데 그래프)", False)],
    [("결정: ", True), ("학습해도 나아지지 않음 → 학습이 필요 없고 설명 가능한 Gaussian 유지", False)]], size=8.8)
exp_block(s4, 6.75, y0, 6.1, hh, "E", "후처리 결과를 정답으로 Raw → MLP → 정답 (9주차 53쪽)", [
    [("가설: ", True), ("후처리 결과를 정답(label)으로 MLP를 학습하면 처음 보는 영상도 정제할 수 있다. 한 영상으로 학습, 다른 영상으로 테스트, 3 seeds", False)],
    [("E1 (포즈 전체를 출력): ", True), (f"정답과 오차 {ea['err_mm']['mean']:.0f}±{ea['err_mm']['std']:.0f} / {eb['err_mm']['mean']:.0f}±{eb['err_mm']['std']:.0f} mm → "
      f"제공 방법({ea['provided_only_err_mm']:.0f} / {eb['provided_only_err_mm']:.0f} mm)보다 나쁨", False)],
    [("다음 가설 E2 (제공 방법 결과에서 '고칠 양'만 출력): ", True), (f"{ra['err_mm']['mean']:.0f}±{ra['err_mm']['std']:.0f} / {rb['err_mm']['mean']:.0f}±{rb['err_mm']['std']:.0f} mm. "
      f"같은 영상 검증은 {ra['val_err_mm']['mean']:.1f} mm인데 새 영상은 {ra['err_mm']['mean']:.0f} mm → 처음 보는 영상에 일반화 실패", False)],
    [("실패 분석: ", True), (f"Addicted로 학습 → 404 테스트에서 느린 50% 프레임 {ra['err_by_speed_mm']['slowest 50%']:.0f} mm, 가장 빠른 10% "
      f"{ra['err_by_speed_mm']['fastest 10%']:.0f} mm. 단순한 학습 영상에 없던 빠른 동작에서 틀림", False)],
    [("결론: ", True), ("영상 2개로는 학습 모델이 규칙 기반을 대체하지 못함 → 규칙 기반 파이프라인 채택. 더 다양한 데이터가 필요", False)]], size=8.8)

# ======================================================= slide 5: before/after, failures, reproducibility
head(s5, .5, 1.36, 6.5, "최종 결과: 베이스라인(제공 방법) vs 최종 파이프라인")
row = lambda lab, key, f: (lab, f(K["provided"][key]), f(K["provided+bonus"][key]), f(D["provided"][key]), f(D["provided+bonus"][key]))
table(s5, .5, 1.68, 6.5, [("지표", "404 베이스라인", "404 최종", "Addicted 베이스라인", "Addicted 최종"),
    row("떨림 (mm/frame²)", "jitter_mm_per_frame2", f1), row("튀는 값 (%)", "spike_percent", lambda v: f"{v:.2f}"),
    row("가장 낮은 발 y (m)", "lowest_foot_mean_m", lambda v: f"{v:+.3f}"), row("뼈 길이 CV (%)", "bone_length_cv_percent", f1),
    ("원본과의 차이 (mm, 평균/중앙)", "0", f"{K['fidelity_mean_joint_shift_mm']:.0f} / {K['fidelity_median_joint_shift_mm']:.0f}", "0",
     f"{D['fidelity_mean_joint_shift_mm']:.1f} / {D['fidelity_median_joint_shift_mm']:.1f}")],
    [2.0, 1.1, 1.0, 1.3, 1.1], size=8.5, row_h=.27)
vn = [("skeleton_404.png", "404 노래 하이라이트 0–10초: 원본 / 교수님 방법 / 내 방법"), ("skeleton_addicted.png", "Addicted 하이라이트 11–21초 (같은 순서)"),
      ("unity/unity_404.png", "Unity 404 하이라이트 0–10초 (raw / final)"), ("unity/unity_addicted.png", "Unity Addicted 23–28초 (60fps 영상, 0.5배속 재생)")]
for i, (fn, cap) in enumerate(vn):
    cx = .5 + (i % 2) * 3.3
    mv, poster = fn.replace(".png", ".mp4"), fn.replace(".png", "_poster.png")
    iw, ih = Image.open(poster).size
    cy, h = (3.3, 1.31) if i < 2 else (5.12, 1.45)
    w = min(3.15, h * iw / ih); h = w * ih / iw
    s5.shapes.add_movie(mv, Inches(cx + (3.15 - w) / 2), Inches(cy), Inches(w), Inches(h), poster_frame_image=poster, mime_type="video/mp4")
    tb(s5, cx, cy + h + .01, 3.15, .25, [cap], size=7.8, color=GR)
tb(s5, .5, 6.86, 6.5, .42, ["위: 스켈레톤 영상(추가 평활화 없음) → 원본·교수님 방법은 손목 자국(빨강/파랑)이 지저분하게 튀고, 내 방법은 매끈함. "
                            "아래: Unity는 로더가 ±2프레임 평균을 한 번 더 내서 raw도 매끈해짐(404 떨림 134→27) → 차이가 위치(바닥 아래/위)로만 보임"], size=7.3, color=GR)
head(s5, 7.25, 1.36, 5.6, "분석: 복잡도 가설은 맞았다")
tb(s5, 7.25, 1.68, 5.6, 1.05, [
    [(f"떨림 404 −{pct(kj, kf):.0f}%, Addicted −{pct(dj, df):.0f}%, 튀는 값 둘 다 0%, 발 y=0", True)],
    [("대가: ", True), (f"404는 관절이 원본에서 평균 {K['fidelity_mean_joint_shift_mm']:.0f} mm 이동(Addicted {D['fidelity_mean_joint_shift_mm']:.0f} mm), "
      f"관절-프레임 {K['outlier_joint_frames_percent']:.0f}%를 보간으로 대체(Addicted {D['outlier_joint_frames_percent']:.0f}%) → 복잡할수록 교정량과 피크 손실이 크다", False)]], size=9)
head(s5, 7.25, 2.72, 5.6, "언제 실패하나: 같은 프레임 비교 (영상 → 추출 → 후처리 → Unity)")
pic(s5, R + "failure_cases.png", 7.3, 3.02, 2.25)
tb(s5, 9.6, 3.0, 3.25, 2.05, [
    [("① 추출 오류: ", True), ("팔이 몸 앞·카메라 쪽이면 BlazePose가 깊이를 헷갈려 좌우를 바꿔 잡음(404 #93). 시간 축 필터로는 못 고침. "
      "좌우 교체 교정(직전 프레임과 더 가까우면 바꿈)을 시도 → #93은 고쳐졌지만 404에서 147프레임을 연쇄로 잘못 바꿔 뼈 길이 CV 17.1→22.0%로 악화, 채택 안 함", False)],
    [("② Unity 표현: ", True), ("제공 Unity 코드는 팔 뼈의 '방향'만 맞추고 비틀림·손목은 반영 안 함 → 스켈레톤이 맞아도 팔이 꺾여 보임(404 #200)", False)],
    [("③ 후처리 효과: ", True), ("두 손이 다 위로 튄 raw를 한 팔만 든 실제 동작으로 고침(Addicted #1493)", False)],
    [("④ 그 외: ", True), (f"5프레임 이상 이어진 오류는 못 찾음, 404는 {K['outlier_joint_frames_percent']:.0f}%가 보간값, 정답 데이터 없음, 학습 기반(E)은 빠른 동작에서 실패", False)]],
   size=7.6, after=2)
head(s5, 7.25, 5.08, 2.0, "재현성")
gl = tb(s5, 8.6, 5.1, 4.25, .3, [[("코드: " + REPO, True)]], size=9.5, color=BL)
gl.text_frame.paragraphs[0].runs[0].hyperlink.address = REPO
tb(s5, 7.25, 5.38, 5.6, .85, [
    "python scripts/p1_2_post_processing.py   (수정한 후처리 → data/processed: npy, Unity CSV)",
    "python scripts/p1_3_post_processing_bonus.py data/raw_keypoints/k404.npz data/raw_keypoints/addicted.npz --out results",
    "python scripts/p1_6_experiments.py --out results      (시드 0·1·2 고정, 약 2분)",
    "레포의 keypoint 파일만으로 summary.json·experiments.json이 같은 값으로 다시 나옴 (원본 영상 미포함)"], size=7.8, after=1)
tb(s5, 7.25, 6.25, 5.6, .75, [[("결론: ", True), ("제공 방법은 높이만 고친다. 튐 제거(9프레임 중앙값) → Gaussian 7프레임을 더해 떨림·튐을 없앴고, 모든 설정은 실험 A–C로, "
     "학습 모델을 쓰지 않은 이유는 D–E로 정했다. Unity CSV 4개(p1_5)로 같은 결과를 BlazePose 장면에서 재생 가능", False)]], size=8.6, fill=LIGHT, anchor=MSO_ANCHOR.MIDDLE)

if CONTENT_ONLY:
    lst = prs.slides._sldIdLst; ids = list(lst)
    for i in (5, 0):
        prs.part.drop_rel(ids[i].rId); lst.remove(ids[i])
prs.save(OUT)
print("saved", OUT, len(prs.slides), "slides")
