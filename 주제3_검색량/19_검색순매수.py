# 19. 주제 3 보강 H7-DG: 검색 급등 → 다음 주 개인 순매수 (DataGuide 개인·외국인 순매수대금)
# 규칙: 아이디어 리서치/주제2_3_규칙고정.md "개인 순매수 보강: H7-DG"
# 실행: python 19_검색순매수.py (IS 2016-03 ~ 2022-12)  /  python 19_검색순매수.py OOS (IS 판정 뒤, 통과한 검정만 읽음)
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys
import numpy as np
import pandas as pd
from python_calamine import CalamineWorkbook

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import 분석대상, 연월_이동, 뉴이웨스트_t, 표_불러오기

sys.stdout.reconfigure(encoding="utf-8")
구간 = "OOS" if "OOS" in sys.argv[1:] else "IS"
시작, 끝 = ("2016-03-01", "2022-12-31") if 구간 == "IS" else ("2023-01-01", "2026-09-12")
폴더_검색원자료 = str(검색원자료)
한국데이터 = str(데이터가이드)
출력 = rf"{루트}\주제3_검색량\결과\순매수\{구간}"
os.makedirs(출력, exist_ok=True)


def 로그(*a):
    print(*a, flush=True)


# ───────── 검색량: 전 종목(변형 A)과 91개(보완후) ─────────
sviA = pd.read_csv(rf"{루트}\데이터\검색량전종목\주간검색량.csv", encoding="utf-8-sig", index_col=0)
sviA.index = pd.to_datetime(sviA.index) + pd.Timedelta(days=4)   # 월요일 시작 주 → 그 주 금요일
LA = np.log1p(sviA)
ASVI_A = LA - LA.shift(1).rolling(8, min_periods=8).median()

연결 = pd.read_csv(os.path.join(폴더_검색원자료, "universe_keywords_final.csv"), dtype=str).fillna("")
연결 = 연결[연결["group_type"].isin(["corp", "brand"])].copy()
연결["종목코드"] = "A" + 연결["code"].str.zfill(6)
연결.loc[연결["valid_from"] == "", "valid_from"] = "2016-01-01"
svi91 = pd.read_csv(rf"{루트}\데이터\검색량\svi_panel.csv", encoding="utf-8-sig", parse_dates=["date"]).set_index("date")
for _, r in 연결.iterrows():
    if r["group_id"] in svi91:
        svi91.loc[svi91.index < pd.Timestamp(r["valid_from"]), r["group_id"]] = np.nan
L91 = np.log1p(svi91.resample("W-FRI").mean())
ASVI_91 = L91 - L91.shift(1).rolling(8, min_periods=8).median()

필요 = set(sviA.columns) | set(연결["종목코드"])
로그(f"[{구간}] 검색량 종목: 전 종목 {sviA.shape[1]:,}개, 91개 그룹 {svi91.shape[1]}개")


# ───────── DataGuide 일간 읽기 (아이템 여러 개) ─────────
def 일간읽기(파일, 아이템=None):
    rows = CalamineWorkbook.from_path(os.path.join(한국데이터, 파일)).get_sheet_by_index(0).to_python()
    i코드 = [i for i, r in enumerate(rows) if r and r[0] == "코드"][0]
    i이름 = [i for i, r in enumerate(rows) if r and r[0] == "아이템명"]
    코드 = rows[i코드]
    이름 = rows[i이름[0]] if i이름 else [""] * len(코드)
    시작행 = [i for i, r in enumerate(rows) if i > i코드 and str(r[0])[:2] in ("19", "20")][0]
    날짜 = pd.to_datetime([r[0] for r in rows[시작행:]])
    결과 = {}
    for 키, 글 in (아이템 or {"값": ""}).items():
        열 = [j for j, c in enumerate(코드) if j > 0 and c in 필요 and 글 in str(이름[j])]
        d = pd.DataFrame([[r[j] for j in 열] for r in rows[시작행:]], index=날짜, columns=[코드[j] for j in 열])
        d = d.apply(pd.to_numeric, errors="coerce")
        결과[키] = d.T.groupby(level=0).first().T
    return 결과


def 이어붙이기(a, b):
    x = pd.concat([a, b]).sort_index()
    return x[~x.index.duplicated(keep="last")]


항목 = {"개인": "개인 순매수", "외국인": "외국인총합계 순매수"}
앞판 = 일간읽기("56_전종목_일간순매수대금_개인외국인_2015_2019.xlsx", 항목)
뒤판 = 일간읽기("57_전종목_일간순매수대금_개인외국인_2020_2026.xlsx", 항목)
순매수 = {k: 이어붙이기(앞판[k], 뒤판[k]).resample("W-FRI").sum(min_count=1) * 1e4 for k in 항목}   # 만원 → 원
거래 = 이어붙이기(일간읽기("54_전종목_일간거래대금_2010_2019.xlsx")["값"], 일간읽기("55_전종목_일간거래대금_2020_2026.xlsx")["값"])
거래 = 거래[거래.index >= "2015-01-01"].resample("W-FRI").sum(min_count=1)
수익 = 이어붙이기(일간읽기("49_전종목_일간수익률_2010_2019.xlsx")["값"], 일간읽기("47_전종목_일간수익률_2020_2026.xlsx")["값"])
주수익 = (1 + 수익[수익.index >= "2015-01-01"] / 100).resample("W-FRI").prod(min_count=1) - 1
분모 = 거래.shift(1).rolling(4).mean()
수급 = {k: (순매수[k] / 분모.reindex_like(순매수[k])).replace([np.inf, -np.inf], np.nan) for k in 항목}
로그(f"순매수 종목 {순매수['개인'].shape[1]:,}개, 주 {순매수['개인'].shape[0]}개 "
   f"({순매수['개인'].index.min().date()} ~ {순매수['개인'].index.max().date()})")


def 긴(표, 이름, 열="종목코드"):
    s = 표.stack().rename(이름).reset_index()
    s.columns = ["주", 열, 이름]
    return s


def 붙이기(d, 표, 이름):
    return d.merge(긴(표, 이름), on=["주", "종목코드"], how="left")


def 수급붙이기(d):
    d = 붙이기(d, 수급["개인"], "개인수급")
    d = 붙이기(d, 수급["개인"].shift(-1), "다음주개인수급")
    d = 붙이기(d, 수급["외국인"], "외국인수급")
    d = 붙이기(d, 수급["외국인"].shift(-1), "다음주외국인수급")
    d = 붙이기(d, 주수익, "이번주수익")
    return d


def nw(x):
    x = pd.Series(x).dropna()
    return 뉴이웨스트_t(x, int(np.floor(4 * (len(x) / 100) ** (2 / 9))))


def 자른z(s):
    lo, hi = s.quantile([0.01, 0.99])
    s = s.clip(lo, hi)
    return (s - s.mean()) / s.std()


def 주별회귀(x, y, 설명, 최소, 자르기):
    계수 = {}
    x = x[x["주"] < pd.Timestamp(끝) - pd.Timedelta(days=6)]   # 다음 주가 구간 안에 있는 주만
    for 주, g in x.dropna(subset=[y, *설명]).groupby("주"):
        if len(g) < 최소:
            continue
        z = (lambda s: 자른z(s)) if 자르기 else (lambda s: (s - s.mean()) / s.std())
        X = np.column_stack([np.ones(len(g))] + [z(g[c]).values for c in 설명])
        yy = g[y].clip(*g[y].quantile([0.01, 0.99])).values if 자르기 else g[y].values   # 결과는 1/99%만 자름
        if not (np.isfinite(X).all() and np.isfinite(yy).all()):
            continue
        b, *_ = np.linalg.lstsq(X, yy * 100, rcond=None)   # 결과 단위: 거래대금 대비 %p
        계수[주] = b[1:]
    c = pd.DataFrame.from_dict(계수, orient="index", columns=설명)
    return [{"변수": v, "평균계수_%p": c[v].mean(), "NW_t": nw(c[v]), "주수": len(c)} for v in 설명]


표 = []
# ───────── H7-DG-a: 91개 (보완후 시점별 구성) ─────────
신호 = 긴(ASVI_91, "ASVI", "group_id").merge(연결[["group_id", "종목코드", "group_type"]], on="group_id")
d = 수급붙이기(신호)
d = d[(d["주"] >= 시작) & (d["주"] <= 끝)]
pit = pd.read_csv(os.path.join(폴더_검색원자료, "data", "universe_pit.csv"), dtype=str)
pit["종목코드"] = "A" + pit["code"].str.zfill(6)
pit["결정일"] = pd.to_datetime(pit["decision_date"])
결정일들 = sorted(pit["결정일"].unique())
구성 = {k: set(g["종목코드"]) for k, g in pit.groupby("결정일")}
def 그때구성(주):
    앞선 = [k for k in 결정일들 if k <= 주]
    return 구성[앞선[-1] if 앞선 else 결정일들[0]]
d = d[[c in 그때구성(w) for c, w in zip(d["종목코드"], d["주"])]]
for 채널, 이름, 검정 in [("corp", "기업명", "H7-DG-a"), ("brand", "브랜드", "H7-DG-a(참고)")]:
    x = d[d["group_type"] == 채널]
    로그(f"[a] {이름}: 주당 평균 종목 {x.dropna(subset=['ASVI', '다음주개인수급']).groupby('주').size().mean():.1f}개")
    for r in 주별회귀(x, "다음주개인수급", ["ASVI", "개인수급"], 15, False):
        표.append({"검정": 검정, "표본": f"91개 {이름}", "결과": "다음 주 개인", **r})
    for r in 주별회귀(x, "다음주외국인수급", ["ASVI", "외국인수급"], 15, False):
        표.append({"검정": "참고: 외국인", "표본": f"91개 {이름}", "결과": "다음 주 외국인", **r})

# ───────── H7-DG-b: 전 종목 (변형 A, 주 검정) ─────────
d = 수급붙이기(긴(ASVI_A, "ASVI"))
d = d[(d["주"] >= 시작) & (d["주"] <= 끝)]
패널 = 표_불러오기("월별패널", ["연월", "종목코드", "종목명", "시장구분", "거래정지구분", "관리감리구분", "시가총액_백만원", "종가_수정안됨_원"])
패널 = 패널[분석대상(패널)][["연월", "종목코드", "시가총액_백만원"]]
d["연월"] = 연월_이동(d["주"].dt.strftime("%Y-%m"), -1)
d = d.merge(패널, on=["연월", "종목코드"], how="inner")
d["log시총"] = np.log(d["시가총액_백만원"])
로그(f"[b] 전 종목: 주당 평균 종목 {d.dropna(subset=['ASVI', '다음주개인수급']).groupby('주').size().mean():.0f}개")
for r in 주별회귀(d, "다음주개인수급", ["ASVI", "개인수급", "이번주수익", "log시총"], 30, True):
    표.append({"검정": "H7-DG-b", "표본": "전 종목", "결과": "다음 주 개인", **r})
for r in 주별회귀(d, "다음주외국인수급", ["ASVI", "외국인수급", "이번주수익", "log시총"], 30, True):
    표.append({"검정": "참고: 외국인", "표본": "전 종목", "결과": "다음 주 외국인", **r})
for r in 주별회귀(d, "개인수급", ["ASVI"], 30, True):
    표.append({"검정": "참고: 같은 주", "표본": "전 종목", "결과": "이번 주 개인", **r})

표 = pd.DataFrame(표)
표.round(4).to_csv(os.path.join(출력, "H7_DG_회귀.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 200)
로그(f"\n===== [{구간}] 검색 급등 → 순매수 (계수 = ASVI 1 표준편차당, 주간 거래대금 대비 %p)")
로그(표.round(4).to_string(index=False))
