# 34. 블로그 그림(matplotlib) → 편집할 수 있는 PPT 슬라이드로 옮기기.
# 30번 틀의 저장()이 환경변수 블로그_PPT=1일 때 이 모듈의 추가(fig, 편, 이름)를 부른다.
# 도화지(첫 axes)의 상자·글자·선 → PowerPoint 도형/글상자
# 그래프 칸: 막대 그래프 → PowerPoint 기본 차트 (+숫자·기준선·범례는 글상자/선으로 얹음), 그 밖(선·산점도·로그축 등) → 그림
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import atexit, io, os
import numpy as np
import matplotlib.colors as mcolors
from matplotlib.container import BarContainer
from matplotlib.patches import FancyBboxPatch, FancyArrow, Rectangle
from matplotlib.text import Annotation
from matplotlib.lines import Line2D
from matplotlib.collections import PathCollection
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt
from lxml import etree

슬라이드_가로, 슬라이드_세로 = Emu(12192000), Emu(6858000)   # 13.333 × 7.5 in (16:9)
글꼴 = "맑은 고딕"
_편별PPT = {}


# ───────── 좌표 ─────────
class 좌표:
    def __init__(self, fig):
        self.w, self.h = fig.bbox.width, fig.bbox.height      # display px
        self.배율 = 슬라이드_가로 / self.w                      # EMU per px
        self.글배율 = (슬라이드_가로 / 914400) / fig.get_figwidth()   # 글자 크기 배율 (≈1.111)

    def x(self, px): return int(px * self.배율)
    def y(self, py): return int((self.h - py) * self.배율)
    def 상자(self, x0, y0, x1, y1):       # display bbox → (left, top, width, height) EMU
        return self.x(min(x0, x1)), self.y(max(y0, y1)), int(abs(x1 - x0) * self.배율), int(abs(y1 - y0) * self.배율)


def _rgb(c):
    r, g, b, a = mcolors.to_rgba(c)
    return RGBColor(int(round(r * 255)), int(round(g * 255)), int(round(b * 255))), a


def _글꼴지정(run, 크기, 색, 굵게):
    f = run.font
    f.size = Pt(크기); f.bold = 굵게; f.name = 글꼴
    rgb, _ = _rgb(색); f.color.rgb = rgb
    rPr = run._r.get_or_add_rPr()
    for 태그 in ("a:ea", "a:cs"):
        e = rPr.find(qn(태그))
        if e is None:
            e = etree.SubElement(rPr, qn(태그))
        e.set("typeface", 글꼴)


def _선끝(line_shape, 시작=False, 끝=False):
    ln = line_shape.line._get_or_add_ln()
    for 태그, 켜기 in (("a:headEnd", 시작), ("a:tailEnd", 끝)):
        if 켜기:
            e = etree.SubElement(ln, qn(태그)); e.set("type", "triangle"); e.set("w", "med"); e.set("len", "med")


# ───────── 글자 ─────────
def _글상자(slide, 좌, t, renderer):
    s = t.get_text()
    if not t.get_visible() or not s.strip():
        return
    bb = t.get_window_extent(renderer)
    if bb.width <= 0 or bb.height <= 0:
        return
    회전 = round(t.get_rotation()) % 360
    pad = 2
    cx, cy = (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2
    if 회전 in (90, 270):
        w, h = bb.height + 2 * pad, bb.width + 2 * pad
    else:
        w, h = bb.width + 2 * pad, bb.height + 2 * pad
    left, top, cw, ch = 좌.상자(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    tb = slide.shapes.add_textbox(left, top, cw, ch)
    if 회전 in (90, 270):
        tb.rotation = 270 if 회전 == 90 else 90
    tf = tb.text_frame
    tf.word_wrap = False; tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    정렬 = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}.get(
        getattr(t, "_multialignment", None) or t.get_ha(), PP_ALIGN.CENTER)
    굵게 = str(t.get_fontweight()) in ("bold", "heavy", "black", "semibold", "demibold") or (str(t.get_fontweight()).isdigit() and int(t.get_fontweight()) >= 600)
    크기 = t.get_fontsize() * 좌.글배율
    줄간 = getattr(t, "_linespacing", 1.2) / 1.2
    for i, 줄 in enumerate(s.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = 정렬; p.line_spacing = 줄간
        run = p.add_run(); run.text = 줄
        _글꼴지정(run, 크기, t.get_color(), 굵게)
    tb.name = "글_" + s.split("\n")[0][:20]


# ───────── 도형 ─────────
def _채우기(shape, 면, 테, 굵기):
    rgb, a = _rgb(면)
    if a == 0:
        shape.fill.background()
    else:
        shape.fill.solid(); shape.fill.fore_color.rgb = rgb
    trgb, ta = _rgb(테)
    if ta == 0 or 굵기 <= 0:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = trgb; shape.line.width = Pt(굵기)


def _패치(slide, 좌, p):
    if not p.get_visible():
        return
    tr = p.get_transform()
    if isinstance(p, FancyBboxPatch):
        (x0, y0), (x1, y1) = tr.transform([(p.get_x(), p.get_y()), (p.get_x() + p.get_width(), p.get_y() + p.get_height())])
        left, top, w, h = 좌.상자(x0, y0, x1, y1)
        style = p.get_boxstyle()
        r = getattr(style, "rounding_size", None)
        if r:
            sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, w, h)
            r_px = abs(tr.transform([(r, 0)])[0][0] - tr.transform([(0, 0)])[0][0])
            sh.adjustments[0] = min(0.5, r_px / max(1, min(abs(x1 - x0), abs(y1 - y0))))
        else:
            sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, w, h)
    elif isinstance(p, FancyArrow):
        v = tr.transform(p.get_xy())
        x0, y0, x1, y1 = v[:, 0].min(), v[:, 1].min(), v[:, 0].max(), v[:, 1].max()
        left, top, w, h = 좌.상자(x0, y0, x1, y1)
        sh = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW if (x1 - x0) >= (y1 - y0) else MSO_SHAPE.DOWN_ARROW, left, top, w, h)
    elif isinstance(p, Rectangle):
        bb = p.get_window_extent()
        left, top, w, h = 좌.상자(bb.x0, bb.y0, bb.x1, bb.y1)
        sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, w, h)
    else:
        return
    _채우기(sh, p.get_facecolor(), p.get_edgecolor(), p.get_linewidth())
    sh.shadow.inherit = False
    if sh.has_text_frame:
        sh.text_frame.text = ""


def _선(slide, 좌, ln):
    if not ln.get_visible():
        return
    xy = ln.get_transform().transform(np.column_stack(ln.get_data()).astype(float))
    if len(xy) < 2:
        return
    a, b = xy[0], xy[-1]
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, 좌.x(a[0]), 좌.y(a[1]), 좌.x(b[0]), 좌.y(b[1]))
    rgb, _ = _rgb(ln.get_color()); c.line.color.rgb = rgb; c.line.width = Pt(ln.get_linewidth() * 좌.글배율)
    if ln.get_linestyle() in ("--", "dashed"):
        c.line.dash_style = 4   # MSO_LINE.DASH


def _주석화살표(slide, 좌, ann):
    ap = getattr(ann, "arrow_patch", None)
    if ap is None or not ann.get_visible():
        return
    pos = getattr(ap, "_posA_posB", None)
    if not pos:
        return
    (ax_, ay_), (bx_, by_) = pos
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, 좌.x(ax_), 좌.y(ay_), 좌.x(bx_), 좌.y(by_))
    rgb, _ = _rgb(ap.get_edgecolor()); c.line.color.rgb = rgb; c.line.width = Pt(max(1.0, ap.get_linewidth() * 좌.글배율))
    style = str((ann.arrowprops or {}).get("arrowstyle", "->"))
    _선끝(c, 시작=style.startswith("<"), 끝=style.endswith(">"))


def _점들(slide, 좌, col):
    off = col.get_offset_transform().transform(col.get_offsets())
    sizes = col.get_sizes(); faces = col.get_facecolors()
    for i, (x, y) in enumerate(off):
        d = np.sqrt(sizes[i % len(sizes)]) / 72 * 100   # px (dpi 100)
        left, top, w, h = 좌.상자(x - d / 2, y - d / 2, x + d / 2, y + d / 2)
        sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, left, top, w, h)
        _채우기(sh, faces[i % len(faces)], (0, 0, 0, 0), 0)


def _도화지(slide, 좌, ax, renderer):
    항목 = []
    for p in ax.patches: 항목.append((p.get_zorder(), 0, p))
    for l in ax.lines: 항목.append((l.get_zorder(), 1, l))
    for c in ax.collections: 항목.append((c.get_zorder(), 2, c))
    for t in ax.texts: 항목.append((t.get_zorder(), 3, t))
    for _, 종류, a in sorted(항목, key=lambda z: (z[0], z[1])):
        if 종류 == 0: _패치(slide, 좌, a)
        elif 종류 == 1: _선(slide, 좌, a)
        elif 종류 == 2 and isinstance(a, PathCollection): _점들(slide, 좌, a)
        elif 종류 == 3:
            if isinstance(a, Annotation): _주석화살표(slide, 좌, a)
            _글상자(slide, 좌, a, renderer)


# ───────── 그래프 칸 ─────────
def _막대가능(ax):
    if ax.get_xscale() != "linear" or ax.get_yscale() != "linear" or ax.collections or ax.images:
        return None
    bars = [c for c in ax.containers if isinstance(c, BarContainer)]
    if not bars:
        return None
    방향 = bars[0].orientation
    if any(b.orientation != 방향 for b in bars):
        return None
    for b in bars:
        for p in b.patches:
            기준 = p.get_y() if 방향 == "vertical" else p.get_x()
            if abs(기준) > 1e-9:
                return None   # 쌓은 막대 → 그림으로
    for l in ax.lines:
        x, y = l.get_data()
        if len(x) != 2 or not (np.isclose(y[0], y[1]) or np.isclose(x[0], x[1])):
            return None
    return bars, 방향


def _그림으로(slide, 좌, fig, ax, renderer):
    보임 = {a: a.get_visible() for a in fig.axes}
    for a in fig.axes: a.set_visible(a is ax)
    bb = ax.get_tightbbox(renderer).expanded(1.01, 1.03)
    from matplotlib.transforms import Bbox
    인치 = Bbox.from_extents(bb.x0 / fig.dpi, bb.y0 / fig.dpi, bb.x1 / fig.dpi, bb.y1 / fig.dpi)
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=220, bbox_inches=인치, facecolor="white"); buf.seek(0)
    for a, v in 보임.items(): a.set_visible(v)
    left, top, w, h = 좌.상자(bb.x0, bb.y0, bb.x1, bb.y1)
    pic = slide.shapes.add_picture(buf, left, top, w, h); pic.name = "그래프(그림)"


def _수동배치(chart, x, y, w, h):
    plotArea = chart._chartSpace.chart.plotArea
    old = plotArea.find(qn("c:layout"))
    if old is not None: plotArea.remove(old)
    xml = ('<c:layout xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:manualLayout>'
           '<c:layoutTarget val="inner"/><c:xMode val="edge"/><c:yMode val="edge"/>'
           f'<c:x val="{x:.5f}"/><c:y val="{y:.5f}"/><c:w val="{w:.5f}"/><c:h val="{h:.5f}"/></c:manualLayout></c:layout>')
    plotArea.insert(0, etree.fromstring(xml))


def _축글꼴(axis, 크기, 색="#3D3D3D"):
    axis.tick_labels.font.size = Pt(크기); axis.tick_labels.font.name = 글꼴
    axis.tick_labels.font.color.rgb = _rgb(색)[0]


def _막대차트(slide, 좌, fig, ax, renderer, bars, 방향):
    세로 = 방향 == "vertical"
    # 모든 막대를 한 목록으로: (중심, 값, 면색, 테색, 테굵기, 이름)
    막대 = []
    for b in bars:
        이름_ = b.get_label()
        for p in b.patches:
            c = p.get_x() + p.get_width() / 2 if 세로 else p.get_y() + p.get_height() / 2
            v = p.get_height() if 세로 else p.get_width()
            막대.append(dict(c=c, v=float(v), fc=p.get_facecolor(), ec=p.get_edgecolor(), lw=p.get_linewidth(),
                           w=p.get_width() if 세로 else p.get_height(), 이름=이름_))
    중심들 = np.array([m["c"] for m in 막대])
    # 범주 = 글자가 있는 눈금 (없으면 막대 중심을 묶음)
    tv = ax.get_xticks() if 세로 else ax.get_yticks()
    tl = [t.get_text() for t in (ax.get_xticklabels() if 세로 else ax.get_yticklabels())]
    눈금 = [(v, s) for v, s in zip(tv, tl) if s.strip() and 중심들.min() - 1 <= v <= 중심들.max() + 1]
    if len(bars) == 1 or not 눈금:
        # 계열이 하나면 막대 하나가 범주 하나 (눈금이 듬성듬성해도 됨)
        고유 = np.unique(np.round(중심들, 6))
        사전 = {round(v, 6): s for v, s in 눈금}
        눈금 = [(v, 사전.get(round(v, 6), "")) for v in 고유]
    눈금.sort()
    범주위치 = np.array([v for v, _ in 눈금])
    간격 = np.median(np.diff(범주위치)) if len(범주위치) > 1 else 1.0
    for m in 막대:
        m["k"] = int(np.argmin(np.abs(범주위치 - m["c"]))); m["off"] = round(m["c"] - 범주위치[m["k"]], 4)
    자리 = sorted({m["off"] for m in 막대})                        # 계열 = 범주 안 자리
    계열 = {o: [None] * len(범주위치) for o in 자리}
    for m in 막대:
        계열[m["off"]][m["k"]] = m
    lo, hi = 범주위치.min() - 간격 / 2, 범주위치.max() + 간격 / 2
    if 세로: ax.set_xlim(lo, hi)
    else: ax.set_ylim(lo, hi)
    # 값 축은 눈금 단위의 배수로 맞춤 (PowerPoint는 최솟값부터 눈금을 찍음)
    vt = ax.get_yticks() if 세로 else ax.get_xticks()
    단위 = float(np.median(np.diff(vt))) if len(vt) > 1 else None
    vlo, vhi = (ax.get_ylim() if 세로 else ax.get_xlim())
    if 단위:
        vlo, vhi = np.floor(vlo / 단위 + 1e-6) * 단위, np.ceil(vhi / 단위 - 1e-6) * 단위
        (ax.set_ylim if 세로 else ax.set_xlim)(vlo, vhi)
    fig.canvas.draw(); renderer = fig.canvas.get_renderer()

    cd = CategoryChartData(); cd.categories = [s for _, s in 눈금]
    for j, o in enumerate(자리):
        칸 = 계열[o]
        이름들 = [m["이름"] for m in 칸 if m and not str(m["이름"]).startswith("_")]
        cd.add_series(이름들[0] if 이름들 else f"계열{j + 1}", [m["v"] if m else None for m in 칸])

    abb = ax.get_window_extent(renderer)
    여유왼 = 75 if 세로 else 130; 여유아래 = 55 if 세로 else 35
    fx0, fy0, fx1, fy1 = abb.x0 - 여유왼, abb.y0 - 여유아래, abb.x1 + 4, abb.y1 + 4
    left, top, w, h = 좌.상자(fx0, fy0, fx1, fy1)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED if 세로 else XL_CHART_TYPE.BAR_CLUSTERED, left, top, w, h, cd)
    gf.name = "그래프(차트)"
    ch = gf.chart
    ch.has_legend = False; ch.has_title = False
    ch.font.name = 글꼴; ch.font.size = Pt(10.5 * 좌.글배율)
    _수동배치(ch, (abb.x0 - fx0) / (fx1 - fx0), (fy1 - abb.y1) / (fy1 - fy0), abb.width / (fx1 - fx0), abb.height / (fy1 - fy0))
    plot = ch.plots[0]
    # 막대 폭·간격
    폭 = float(np.median([m["w"] for m in 막대]))
    덩어리 = (max(자리) - min(자리)) + 폭
    plot.gap_width = int(np.clip((간격 - 덩어리) / 덩어리 * 100, 0, 500))
    if len(자리) > 1:
        사이 = float(np.median(np.diff(자리)))
        plot.overlap = int(np.clip(-(사이 - 폭) / 폭 * 100, -100, 100))
    for j, o in enumerate(자리):
        s = plot.series[j]
        s.invert_if_negative = False
        칸 = 계열[o]
        첫 = next(m for m in 칸 if m)
        s.format.fill.solid(); s.format.fill.fore_color.rgb = _rgb(첫["fc"])[0]
        s.format.line.fill.background()
        for i, m in enumerate(칸):
            if not m:
                continue
            테있음 = _rgb(m["ec"])[1] > 0 and m["lw"] > 0
            if tuple(m["fc"]) != tuple(첫["fc"]) or 테있음:
                pt = s.points[i]
                pt.format.fill.solid(); pt.format.fill.fore_color.rgb = _rgb(m["fc"])[0]
                dPt = pt._ser.get_or_add_dPt_for_point(i)
                if dPt.find(qn("c:invertIfNegative")) is None:   # 음수 막대가 흰색으로 뒤집히지 않게
                    e = etree.Element(qn("c:invertIfNegative")); e.set("val", "0")
                    dPt.find(qn("c:idx")).addnext(e)
                if 테있음:
                    pt.format.line.color.rgb = _rgb(m["ec"])[0]; pt.format.line.width = Pt(m["lw"])
    # 값 축
    va, ca = ch.value_axis, ch.category_axis
    va.minimum_scale, va.maximum_scale = float(vlo), float(vhi)
    if 단위: va.major_unit = 단위
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor(0xE6, 0xE6, 0xE6)
    va.format.line.fill.background()
    ca.format.line.color.rgb = RGBColor(0xA6, 0xA6, 0xA6)
    ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    va.has_minor_gridlines = False
    _축글꼴(va, 10 * 좌.글배율); _축글꼴(ca, 11 * 좌.글배율)
    if not 세로:
        ca.reverse_order = False

    # 얹을 것: 숫자 글자, 기준선, 제목, 축 이름, 범례
    for l in ax.lines: _선(slide, 좌, l)
    for t in ax.texts:
        if isinstance(t, Annotation): _주석화살표(slide, 좌, t)
        _글상자(slide, 좌, t, renderer)
    for t in (ax.title, ax._left_title, ax._right_title, ax.xaxis.label, ax.yaxis.label):
        _글상자(slide, 좌, t, renderer)
    leg = ax.get_legend()
    if leg is not None:
        핸들 = getattr(leg, "legend_handles", None) or getattr(leg, "legendHandles", [])
        for h_, t in zip(핸들, leg.get_texts()):
            bb = h_.get_window_extent(renderer)
            if isinstance(h_, Rectangle):
                l_, t_, w_, h2 = 좌.상자(bb.x0, bb.y0, bb.x1, bb.y1)
                sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, l_, t_, w_, h2)
                _채우기(sh, h_.get_facecolor(), h_.get_edgecolor(), h_.get_linewidth())
            _글상자(slide, 좌, t, renderer)


def 추가(fig, 편, 이름):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    if 편 not in _편별PPT:
        prs = Presentation(); prs.slide_width, prs.slide_height = 슬라이드_가로, 슬라이드_세로
        _편별PPT[편] = prs
    prs = _편별PPT[편]
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.notes_slide.notes_text_frame.text = 이름
    좌 = 좌표(fig)
    도화지, *그래프들 = fig.axes
    _도화지(slide, 좌, 도화지, renderer)
    for ax in 그래프들:
        if not ax.get_visible():
            continue
        가능 = _막대가능(ax)
        if 가능:
            _막대차트(slide, 좌, fig, ax, renderer, *가능)
            renderer = fig.canvas.get_renderer()
        else:
            _그림으로(slide, 좌, fig, ax, renderer)


def _모두저장():
    for 편, prs in _편별PPT.items():
        경로 = os.path.join(str(루트), {"12편": "주제1_사업보고서변화", "13편": "주제3_검색량", "14편": "주제2_텍스트이웃"}[편], "그림", f"{편}_그림편집용.pptx")
        prs.save(경로)
        print("PPT 저장:", 경로, f"({len(prs.slides)}장)")


atexit.register(_모두저장)
