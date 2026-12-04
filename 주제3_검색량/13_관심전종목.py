# 13. 주제 3 변형 A: 전 종목 기업명(투자자) 검색 급등 → 이후 수익률 (한국판 In Search of Attention)
# 규칙: 아이디어 리서치/주제2_3_규칙고정.md "변형 A"
# 실행: python 13_관심전종목.py (IS 2016-03 ~ 2022-12)  /  python 13_관심전종목.py OOS (2023-01 ~ 2026-09, IS 판정 뒤 한 번)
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
한국데이터 = str(데이터가이드)
출력 = rf"{루트}\주제3_검색량\결과\변형A\{구간}"
os.makedirs(출력, exist_ok=True)
보유들 = [1, 2, 4, 12]
최소 = 30


def 로그(*a):
    print(*a, flush=True)


# ───────── 검색량 → 주간 ASVI (네이버 주간 = 월요일 시작 → 그 주 금요일로) ─────────
svi = pd.read_csv(rf"{루트}\데이터\검색량전종목\주간검색량.csv", encoding="utf-8-sig", index_col=0)
svi.index = pd.to_datetime(svi.index) + pd.Timedelta(days=4)
L = np.log1p(svi)
ASVI = L - L.shift(1).rolling(8, min_periods=8).median()
종목들 = list(svi.columns)
로그(f"[{구간}] 검색량 종목 {len(종목들):,}개, 주 {len(svi)}개")


def 일간읽기(파일):
    rows = CalamineWorkbook.from_path(os.path.join(한국데이터, 파일)).get_sheet_by_index(0).to_python()
    머리 = [i for i, r in enumerate(rows) if r and r[0] == "코드"][0]
    코드 = rows[머리]
    시작행 = [i for i, r in enumerate(rows) if i > 머리 and str(r[0])[:2] in ("19", "20")][0]
    열 = [j for j, c in enumerate(코드) if c in set(종목들)]
    d = pd.DataFrame([[r[0]] + [r[j] for j in 열] for r in rows[시작행:]], columns=["날짜"] + [코드[j] for j in 열])
    d["날짜"] = pd.to_datetime(d["날짜"])
    d = d.set_index("날짜").apply(pd.to_numeric, errors="coerce")
    d = d.T.groupby(level=0).first().T
    return d[d.index >= "2015-01-01"]


일간 = pd.concat([일간읽기("49_전종목_일간수익률_2010_2019.xlsx"), 일간읽기("47_전종목_일간수익률_2020_2026.xlsx")])
일간 = 일간[~일간.index.duplicated()].sort_index()
주수익 = (1 + 일간 / 100).resample("W-FRI").prod(min_count=1) - 1
거래 = pd.concat([일간읽기("54_전종목_일간거래대금_2010_2019.xlsx"), 일간읽기("55_전종목_일간거래대금_2020_2026.xlsx")])
거래 = 거래[~거래.index.duplicated()].sort_index().resample("W-FRI").sum(min_count=1)
로그(f"수익률 종목 {주수익.shape[1]:,}개, 거래대금 종목 {거래.shape[1]:,}개")

로그수익 = np.log1p(주수익)
앞 = {h: np.expm1(로그수익.rolling(h).sum().shift(-h)) for h in 보유들}
지난4 = np.expm1(로그수익.rolling(4).sum())
지난52 = np.expm1(로그수익.rolling(52).sum())


def 긴(표, 이름):
    s = 표.stack().rename(이름).reset_index()
    s.columns = ["주", "종목코드", 이름]
    return s


d = 긴(ASVI, "ASVI")
d = d[(d["주"] >= 시작) & (d["주"] <= 끝)]
for h in 보유들:
    d = d.merge(긴(앞[h], f"앞{h}"), on=["주", "종목코드"], how="left")
for 표, 이름 in [(지난4, "지난4주"), (지난52, "지난52주"), (거래.rolling(4).sum(), "거래4주")]:
    d = d.merge(긴(표, 이름), on=["주", "종목코드"], how="left")

# 분석대상·시가총액: 직전 월말 월별패널
패널 = 표_불러오기("월별패널", ["연월", "종목코드", "종목명", "시장구분", "거래정지구분", "관리감리구분", "시가총액_백만원", "종가_수정안됨_원"])
패널 = 패널[분석대상(패널)][["연월", "종목코드", "시가총액_백만원"]]
d["연월"] = 연월_이동(d["주"].dt.strftime("%Y-%m"), -1)
d = d.merge(패널, on=["연월", "종목코드"], how="inner")
d["log시총"] = np.log(d["시가총액_백만원"])
d["회전율4주"] = d["거래4주"] / (d["시가총액_백만원"] * 1e6)
로그(f"분석 표: {len(d):,}줄, 주당 평균 종목 {d.groupby('주').size().mean():.0f}개")


def 기간안(x, h):
    return x[x["주"] + pd.Timedelta(weeks=h) <= pd.Timestamp(끝)]


def nw(x, h=1):
    x = pd.Series(x).dropna()
    T = len(x)
    return 뉴이웨스트_t(x, max(int(np.floor(4 * (T / 100) ** (2 / 9))), h - 1))


def 자른z(s):
    lo, hi = s.quantile([0.01, 0.99])
    s = s.clip(lo, hi)
    return (s - s.mean()) / s.std()


# 5분위 Q5 − Q1 (동일가중 누적)
표1 = []
for h in 보유들:
    x = 기간안(d, h).dropna(subset=["ASVI", f"앞{h}"])
    s = {}
    for 주, g in x.groupby("주"):
        if len(g) < 최소:
            continue
        q = pd.qcut(g["ASVI"].rank(method="first"), 5, labels=False)
        s[주] = (g.loc[q == 4, f"앞{h}"].mean() - g.loc[q == 0, f"앞{h}"].mean()) * 100
    s = pd.Series(s)
    표1.append({"보유주": h, "Q5−Q1_%": s.mean(), "NW_t": nw(s, h), "주수": len(s)})
표1 = pd.DataFrame(표1)

# 주별 횡단면 회귀 (주 검정): 4주 수익률 ~ ASVI + log시총 + 지난4주 + 지난52주 + 회전율4주 (1/99% 자른 z)
설명 = ["ASVI", "log시총", "지난4주", "지난52주", "회전율4주"]
계수 = {}
for 주, g in 기간안(d, 4).dropna(subset=["앞4", *설명]).groupby("주"):
    if len(g) < 최소:
        continue
    X = np.column_stack([np.ones(len(g))] + [자른z(g[c]).values for c in 설명])
    if not np.isfinite(X).all():
        continue
    b, *_ = np.linalg.lstsq(X, g["앞4"].values * 100, rcond=None)
    계수[주] = b[1:]
c = pd.DataFrame.from_dict(계수, orient="index", columns=설명)
표2 = pd.DataFrame([{"변수": v, "평균계수_%": c[v].mean(), "NW_t": nw(c[v], 4), "주수": len(c)} for v in 설명])

표1.round(3).to_csv(os.path.join(출력, "5분위.csv"), index=False, encoding="utf-8-sig")
표2.round(3).to_csv(os.path.join(출력, "주별회귀.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 200)
로그("\n===== 5분위 Q5−Q1 (검색 급등 상위 − 하위, 동일가중 누적 %)"); 로그(표1.round(3).to_string(index=False))
로그("\n===== 주 검정: 주별 횡단면 회귀 (4주 수익률, 1 표준편차당 %)"); 로그(표2.round(3).to_string(index=False))
