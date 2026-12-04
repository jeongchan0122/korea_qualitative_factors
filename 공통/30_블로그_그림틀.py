# 30. 블로그 그림 틀: [금융공학] 10·11편과 같은 모양 (남색 제목, 회색 둥근 상자, 남색 머리 표, 파랑·주황 그래프)
# 다른 코드에서: import importlib; 틀 = importlib.import_module("30_블로그_그림틀")
# 도화지 좌표: 가로 0~100, 세로 0~56.25 (16:9). 위가 56.25, 아래가 0.
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys
from matplotlib.patches import FancyBboxPatch, FancyArrow

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import 한글_그림설정

plt = 한글_그림설정()

# ── 색 (10·11편 그림에서 따온 값) ──
남색 = "#0B4F8A"      # 제목, 표 머리, 강조 상자
파랑 = "#3F6E9E"      # 두 번째 남색 (흐름 상자)
연파랑 = "#E3EAF5"    # 연한 강조 상자
회색상자 = "#EFEFEF"  # 기본 상자
회색 = "#A6A6A6"      # 보조 선, 화살표
진회색 = "#595959"    # 부제, 설명 글
글 = "#262626"        # 본문 글
# 색을 줄이기 위해 (2026-12-04): 주황·빨강 계열을 쓰지 않고 남색 계열과 회색으로만 그림
주황 = "#7C98B8"      # (예전 주황 자리) 흐린 남색: 비교 계열, 보조 강조
연주황 = 연파랑        # (예전 강조 행·상자) 연한 남색
빨강 = "#404040"      # (예전 강조 숫자·기준선) 진한 회색

가로, 세로 = 100, 56.25
편폴더 = {"12편": "주제1_사업보고서변화", "13편": "주제3_검색량", "14편": "주제2_텍스트이웃"}   # 그림은 각 주제 폴더의 그림/에 저장

plt.rcParams.update({
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": 회색, "axes.labelcolor": 글, "xtick.color": 글, "ytick.color": 글,
    "axes.grid": True, "grid.color": "#E6E6E6", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "font.size": 11,
})


def 새그림(제목, 부제=None, 크기=(12, 6.75)):
    """도화지 하나. 제목은 왼쪽 위 남색 굵게, 부제는 그 아래 회색."""
    fig = plt.figure(figsize=크기, dpi=100)
    도화지 = fig.add_axes([0, 0, 1, 1])
    도화지.set_xlim(0, 가로); 도화지.set_ylim(0, 세로); 도화지.axis("off")
    도화지.text(4, 세로 - 5.2, 제목, fontsize=26, fontweight="bold", color=남색, va="center")
    if 부제:
        도화지.text(4.2, 세로 - 9.6, 부제, fontsize=11, color=진회색, va="center")
    return fig, 도화지


def 상자(도화지, x, y, w, h, 제목=None, 내용=None, 색=회색상자, 글색=None, 제목크기=15, 내용크기=11.5, 둥글게=1.2):
    """둥근 상자. (x, y)는 왼쪽 아래. 제목이 있으면 위쪽, 내용은 그 아래 가운데."""
    도화지.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={둥글게}",
                                   fc=색, ec="none", zorder=1))
    진한색 = 색 in (남색, 파랑, 주황)
    제목색 = "white" if 진한색 else (글색 or 남색)
    내용색 = "white" if 진한색 else (글색 or 글)
    if 제목 and 내용:
        도화지.text(x + w / 2, y + h * 0.68, 제목, ha="center", va="center", fontsize=제목크기, fontweight="bold", color=제목색, zorder=2)
        도화지.text(x + w / 2, y + h * 0.32, 내용, ha="center", va="center", fontsize=내용크기, color=내용색, linespacing=1.5, zorder=2)
    elif 제목:
        도화지.text(x + w / 2, y + h / 2, 제목, ha="center", va="center", fontsize=제목크기, fontweight="bold", color=제목색, zorder=2)
    elif 내용:
        도화지.text(x + w / 2, y + h / 2, 내용, ha="center", va="center", fontsize=내용크기, color=내용색, linespacing=1.5, zorder=2)


def 화살표(도화지, x, y, 길이=3, 방향="오른쪽"):
    """회색 굵은 화살표 (10편 흐름 그림의 ➡)."""
    dx, dy = {"오른쪽": (길이, 0), "아래": (0, -길이)}[방향]
    도화지.add_patch(FancyArrow(x, y, dx, dy, width=1.1, head_width=2.4, head_length=1.3,
                               length_includes_head=True, fc=회색, ec="none", zorder=2))


def 표(도화지, x, y, w, 머리, 행들, 열비율=None, 행높이=4.2, 강조행=(), 강조칸=None, 글크기=12, 첫열굵게=True):
    """남색 머리 표. (x, y)는 표 왼쪽 위. 행은 회색 줄무늬, 강조행은 연주황.
    강조칸 = {(행번호, 열번호): 색}  — 그 칸 글자를 그 색·굵게."""
    열수 = len(머리)
    열비율 = 열비율 or [1] * 열수
    합 = sum(열비율)
    열폭 = [w * r / 합 for r in 열비율]
    강조칸 = 강조칸 or {}

    def 한줄(글들, 윗변, 배경, 머리줄=False, 행번호=None):
        왼 = x
        도화지.add_patch(FancyBboxPatch((x, 윗변 - 행높이), w, 행높이, boxstyle="square,pad=0", fc=배경, ec="white", lw=1.5, zorder=1))
        for j, (값, 폭) in enumerate(zip(글들, 열폭)):
            if j > 0:
                도화지.plot([왼, 왼], [윗변 - 행높이, 윗변], color="white", lw=1.5, zorder=2)
            색, 굵기 = ("white", "bold") if 머리줄 else (글, "bold" if (첫열굵게 and j == 0) else "normal")
            if not 머리줄 and (행번호, j) in 강조칸:
                색, 굵기 = 강조칸[(행번호, j)], "bold"
            정렬, 위치 = ("left", 왼 + 1.2) if j == 0 else ("center", 왼 + 폭 / 2)
            도화지.text(위치, 윗변 - 행높이 / 2, str(값), ha=정렬, va="center", fontsize=글크기, color=색, fontweight=굵기, zorder=3)
            왼 += 폭

    한줄(머리, y, 남색, 머리줄=True)
    for i, 행 in enumerate(행들):
        배경 = 연주황 if i in 강조행 else ("#F2F2F2" if i % 2 == 0 else "#E7E7E7")
        한줄(행, y - 행높이 * (i + 1), 배경, 행번호=i)
    return y - 행높이 * (len(행들) + 1)   # 표 아래 y


def 큰숫자(도화지, x, y, 숫자, 설명, 색=남색, 숫자크기=40, 설명크기=12):
    """숫자 + 아래 설명. 숫자만 튀지 않게 크기를 18로 묶음 (숫자크기 인자는 무시)."""
    도화지.text(x, y, 숫자, fontsize=18, fontweight="bold", color=남색 if 색 in (주황, 빨강) else 색, va="bottom")
    도화지.text(x + 0.2, y - 1.2, 설명, fontsize=설명크기, color=진회색, va="top", linespacing=1.5)


def 그래프칸(fig, 왼, 아래, 너비, 높이):
    """도화지 좌표(0~100, 0~56.25)로 그래프 자리를 만든다."""
    return fig.add_axes([왼 / 가로, 아래 / 세로, 너비 / 가로, 높이 / 세로])


def 그래프제목(ax, 제목):
    ax.set_title(제목, loc="left", fontsize=12.5, fontweight="bold", color=남색, pad=8)


def 저장(fig, 편, 이름):
    폴더 = os.path.join(str(루트), 편폴더[편], "그림")
    os.makedirs(폴더, exist_ok=True)
    경로 = os.path.join(폴더, 이름 + ".png")
    fig.savefig(경로, dpi=150, facecolor="white")
    if os.environ.get("블로그_PPT"):          # 편집용 PPT에도 같은 그림을 도형으로 옮김 (34번)
        import importlib
        importlib.import_module("34_그림PPT변환").추가(fig, 편, 이름)
    plt.close(fig)
    print("저장:", 경로)
    return 경로


# ── 직접 실행하면 견본 한 장 (틀 확인용) ──
if __name__ == "__main__":
    fig, 도 = 새그림("질문과 설계", "견본: 틀이 10·11편과 같은 모양인지 확인용")
    for i, (번호, 질문) in enumerate([("Q1", "정성적 데이터로 새 팩터를 만들 수 있나?"),
                                     ("Q2", "처음 보는 2016년 이후에도 유지되나?"),
                                     ("Q3", "비용을 빼고 기존 멀티팩터에 넣어도 도움이 되나?")]):
        y = 36 - i * 7.5
        상자(도, 4, y, 7, 5.6, 번호, 색=남색, 둥글게=0.6)
        상자(도, 12.5, y, 83.5, 5.6, 둥글게=0.6)
        도.text(14.5, y + 2.8, 질문, fontsize=14, color=글, va="center")
    상자(도, 4, 4, 46, 7.5, "선택 기간(IS) 2001 ~ 2015", "가설 검정 · 규칙 확정", 색=남색, 둥글게=0.3)
    상자(도, 50, 4, 46, 7.5, "검증 기간(OOS) 2016 ~ 2026", "규칙 그대로 한 번만", 색=연파랑, 둥글게=0.3)
    저장(fig, "견본", "견본_질문과설계")
