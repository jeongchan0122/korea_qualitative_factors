# 36. 블로그 14편 추가 절 그림: 경쟁사 대비 가치 분해 (35번 결과만 읽음). 30번 틀 사용.
# 그림 이름은 14편의 그림17(멀티팩터 누적) 뒤에 들어가도록 17b·17c·17d
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import importlib, os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")
틀 = importlib.import_module("30_블로그_그림틀")
상자, 표, 새그림, 저장 = 틀.상자, 틀.표, 틀.새그림, 틀.저장
남색, 연파랑, 주황, 회색상자, 회색, 글, 빨강 = 틀.남색, 틀.연파랑, 틀.주황, 틀.회색상자, 틀.회색, 틀.글, 틀.빨강
편 = "14편"
폴더 = rf"{루트}\주제2_텍스트이웃\결과\저회전후보\분해"
두조각 = pd.read_csv(os.path.join(폴더, "1_두조각_FM.csv"), encoding="utf-8-sig")
사이안 = pd.read_csv(os.path.join(폴더, "2_업종사이안_FM.csv"), encoding="utf-8-sig")
롱숏 = pd.read_csv(os.path.join(폴더, "2_롱숏성과.csv"), encoding="utf-8-sig")


def t값(d, 분석, 구간, 변수):
    return float(d[(d["분석"] == 분석) & (d["구간"] == 구간) & (d["변수"] == 변수)]["NW_t"].iloc[0])


def 막대값(ax, x, v, 굵게=False, 크기=12):
    ax.text(x, v + (0.15 if v >= 0 else -0.15), f"{v:.2f}", ha="center", va="bottom" if v >= 0 else "top",
            fontsize=크기, fontweight="bold" if 굵게 else "normal", color=글)


# ───────── 그림 17b: 두 조각 ─────────
fig, 도 = 새그림("쪼개 보기 ①: 내 가치 vs 이웃 가치",
              "경쟁사 대비 가치 = 내 가치 - 이웃 가치 · 두 조각을 회귀에 함께 넣음 · Fama-MacBeth Newey-West t (업종·크기·베타·코스닥·모멘텀 통제)")
ax = 틀.그래프칸(fig, 7, 8, 60, 36)
x = np.arange(2)
내 = [t값(두조각, "두 조각 함께", g, "내가치z") for g in ["IS", "OOS"]]
이웃 = [t값(두조각, "두 조각 함께", g, "이웃가치z") for g in ["IS", "OOS"]]
ax.bar(x - 0.19, 내, width=0.36, color=남색, label="내 가치")
ax.bar(x + 0.19, 이웃, width=0.36, color=회색, label="이웃 가치")
for i in range(2):
    막대값(ax, i - 0.19, 내[i], 굵게=True); 막대값(ax, i + 0.19, 이웃[i])
for y in (2, -2): ax.axhline(y, color=빨강, ls="--", lw=1)
ax.axhline(0, color=회색, lw=1)
ax.set_xticks(x); ax.set_xticklabels(["선택 기간", "검증 기간"]); ax.set_ylim(-5, 9)
ax.set_ylabel("Newey-West t"); ax.legend(frameon=False, loc="upper right")
따로 = [t값(두조각, "이웃 가치 단독", g, "이웃가치z") for g in ["IS", "OOS"]]
상자(도, 71, 24, 25, 19, "두 조각 모두 의미 있음", "내가 싸면 +\n경쟁사들이 싸면 -\n→ 다 같이 싼 '싸다'는\n돈이 안 됨", 색=연파랑, 제목크기=14, 내용크기=12)
상자(도, 71, 6, 25, 15, "이웃 가치만 따로 넣으면", f"t {따로[0]:.2f} / {따로[1]:.2f}\n혼자서는 의미 없고\n내 가치에서 뺄 때만 쓸모", 색=회색상자, 제목크기=14, 내용크기=12)
저장(fig, 편, "그림17b_분해_두조각")

# ───────── 그림 17c: 업종 사이 vs 업종 안 vs 텍스트 이웃 (롱숏) ─────────
이름 = {"업종평균z": "업종 평균 가치 (업종 사이)", "내가치z": "기존 가치", "업종대비z": "업종 대비 가치 (FnGuide 업종 안)", "경쟁사대비z": "경쟁사 대비 가치 (텍스트 이웃)"}
fig, 도 = 새그림("쪼개 보기 ②: 어디서 흔들림이 오나",
              "가치 신호 네 개 · 매달 상위 30% - 하위 30% 롱숏 · √시가총액 가중 · 비용 전 · 같은 표본")
행 = []
for 키, 라벨 in 이름.items():
    for 구간, 구간이름 in [("IS", "선택"), ("OOS", "검증")]:
        r = 롱숏[(롱숏["신호"] == 키) & (롱숏["구간"] == 구간)].iloc[0]
        행.append([라벨 if 구간 == "IS" else "", 구간이름, f"{r['월평균%']:.2f}%", f"{r['월변동성%']:.2f}%", f"{r['연샤프']:.2f}", f"{r['최대낙폭%']:.1f}%"])
표(도, 4, 44, 64, ["신호", "구간", "월평균", "월변동성", "연 샤프", "최대 낙폭"], 행, 열비율=[3.3, 0.9, 1.1, 1.1, 1, 1.1],
   행높이=4.3, 글크기=11.5, 강조행=(6, 7))
상자(도, 71, 26, 25, 17, "업종 사이 부분", "수익은 거의 없고\n낙폭만 큼\n(검증 기간 월 -0.02%)", 색=회색상자, 제목크기=14, 내용크기=12)
상자(도, 71, 5, 25, 19, "좋아진 건 '덜 흔들림'", "검증 기간\n변동성 4.79% → 2.85%\n낙폭 -38% → -23%\n수익은 비슷", 색=연파랑, 제목크기=14, 내용크기=12)
저장(fig, 편, "그림17c_분해_롱숏")

# ───────── 그림 17d: 맞대결 ─────────
fig, 도 = 새그림("쪼개 보기 ③: FnGuide 업종 vs 텍스트 이웃",
              "업종 대비 가치와 경쟁사 대비 가치를 회귀에 함께 넣음 · 업종 더미 포함 · Newey-West t")
ax = 틀.그래프칸(fig, 7, 8, 60, 36)
업 = [t값(사이안, "맞대결 (업종 더미 있음)", g, "업종대비z") for g in ["IS", "OOS"]]
경 = [t값(사이안, "맞대결 (업종 더미 있음)", g, "경쟁사대비z") for g in ["IS", "OOS"]]
ax.bar(x - 0.19, 경, width=0.36, color=남색, label="경쟁사 대비 가치 (텍스트 이웃)")
ax.bar(x + 0.19, 업, width=0.36, color=회색, label="업종 대비 가치 (FnGuide 업종)")
for i in range(2):
    막대값(ax, i - 0.19, 경[i], 굵게=True); 막대값(ax, i + 0.19, 업[i])
ax.axhline(2, color=빨강, ls="--", lw=1)
ax.set_xticks(x); ax.set_xticklabels(["선택 기간", "검증 기간"]); ax.set_ylim(0, 4.2)
ax.set_ylabel("Newey-West t"); ax.legend(frameon=False, loc="upper right")
상자(도, 71, 24, 25, 19, "선택 기간", "텍스트 이웃이\nFnGuide 업종을 이김", 색=연파랑, 제목크기=14, 내용크기=12.5)
상자(도, 71, 6, 25, 15, "검증 기간", "둘 다 t 2 미만\n우열을 가리기 어려움\n(두 신호 상관 0.79)", 색=회색상자, 제목크기=14, 내용크기=12)
저장(fig, 편, "그림17d_분해_맞대결")
