# 08. 주제 3 검정: 검색량(기업명·브랜드) → 이후 수익률·개인 수급. 규칙: 아이디어 리서치/주제2_3_규칙고정.md
# 실행: python 08_관심검정.py        (IS: 2016-03 ~ 2022-12)
#       python 08_관심검정.py OOS    (OOS: 2023-01 ~ 2026-09, IS 판정 뒤 한 번만)
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys
import numpy as np
import pandas as pd
from python_calamine import CalamineWorkbook

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import 뉴이웨스트_t, 표_불러오기, 한글_그림설정, 연월_이동

sys.stdout.reconfigure(encoding="utf-8")
#       python 08_관심검정.py 보완후 [OOS]   (생존 편향 보완: 시점별 음식료 지수 구성 91개 종목, 최종 검색어 목록)
구간 = "OOS" if "OOS" in sys.argv[1:] else "IS"
보완 = "보완후" in sys.argv[1:]
시작, 끝 = ("2016-03-01", "2022-12-31") if 구간 == "IS" else ("2023-01-01", "2026-09-12")
폴더_검색원자료 = str(검색원자료)
한국데이터 = str(데이터가이드)
출력 = rf"{루트}\주제3_검색량\결과\보완후\{구간}" if 보완 else rf"{루트}\주제3_검색량\결과\{구간}"
os.makedirs(출력, exist_ok=True)
최소 = 15
보유들 = [1, 2, 4, 12]


def 로그(*a):
    print(*a, flush=True)


# ───────── 검색량 → 주간 ASVI·가속도 ─────────
if 보완:
    연결 = pd.read_csv(os.path.join(폴더_검색원자료, "universe_keywords_final.csv"), dtype=str).fillna("")
    svi = pd.read_csv(rf"{루트}\데이터\검색량\svi_panel.csv", encoding="utf-8-sig",
                      parse_dates=["date"]).set_index("date")
else:
    연결 = pd.read_csv(os.path.join(폴더_검색원자료, "universe_keywords.csv"), dtype=str).fillna("")
    svi = pd.read_csv(os.path.join(폴더_검색원자료, "data", "svi_panel.csv"), parse_dates=["date"]).set_index("date")
연결 = 연결[연결["group_type"].isin(["corp", "brand"])].copy()
연결["종목코드"] = "A" + 연결["code"].str.zfill(6)
연결.loc[연결["valid_from"] == "", "valid_from"] = "2016-01-01"
for _, r in 연결.iterrows():  # 브랜드 등장 전 값은 지움
    if r["group_id"] in svi:
        svi.loc[svi.index < pd.Timestamp(r["valid_from"]), r["group_id"]] = np.nan
주간 = svi.resample("W-FRI").mean()
L = np.log1p(주간)
ASVI = L - L.shift(1).rolling(8, min_periods=8).median()
가속 = L.diff() - L.diff().shift(1)


def 긴표(df, 이름):
    s = df.stack().rename(이름).reset_index()
    s.columns = ["주", "group_id", 이름]
    return s.merge(연결[["group_id", "종목코드", "group_type"]], on="group_id")


신호 = 긴표(ASVI, "ASVI").merge(긴표(가속, "가속도")[["주", "group_id", "가속도"]], on=["주", "group_id"], how="left")

# ───────── 주간 수익률 (DataGuide 일간, 배당 포함) ─────────
종목들 = sorted(연결["종목코드"].unique())


def 일간읽기(파일):
    rows = CalamineWorkbook.from_path(os.path.join(한국데이터, 파일)).get_sheet_by_index(0).to_python()
    머리 = [i for i, r in enumerate(rows) if r and r[0] == "코드"][0]
    코드 = rows[머리]
    시작행 = [i for i, r in enumerate(rows) if i > 머리 and str(r[0])[:2] in ("19", "20")][0]
    열 = [j for j, c in enumerate(코드) if c in 종목들]
    d = pd.DataFrame([[r[0]] + [r[j] for j in 열] for r in rows[시작행:]], columns=["날짜"] + [코드[j] for j in 열])
    d["날짜"] = pd.to_datetime(d["날짜"])
    d = d.set_index("날짜").apply(pd.to_numeric, errors="coerce")
    return d.T.groupby(level=0).first().T  # 같은 종목 열이 여러 개면 하나만


일간 = pd.concat([일간읽기("49_전종목_일간수익률_2010_2019.xlsx"), 일간읽기("47_전종목_일간수익률_2020_2026.xlsx")])
일간 = 일간[~일간.index.duplicated()].sort_index()
일간 = 일간[일간.index >= "2015-01-01"]
주수익 = (1 + 일간 / 100).resample("W-FRI").prod(min_count=1) - 1
로그(f"[{구간}] 종목 {len(종목들)}개 중 수익률 있는 종목 {주수익.shape[1]}개, 주 {len(주수익)}개")

# 앞으로 h주 누적, 지난 4·52주
앞 = {h: (np.log1p(주수익).rolling(h).sum().shift(-h)).pipe(np.expm1) for h in 보유들}
지난4 = np.log1p(주수익).rolling(4).sum().pipe(np.expm1)
지난52 = np.log1p(주수익).rolling(52).sum().pipe(np.expm1)

# 시가총액(직전 월말), KRX 거래대금·개인 순매수
패널 = 표_불러오기("월별패널", ["연월", "종목코드", "시가총액_백만원"])
패널 = 패널[패널["종목코드"].isin(종목들)]
krx = pd.read_csv(os.path.join(폴더_검색원자료, "data", "krx_merged.csv"), parse_dates=["date"])
krx["종목코드"] = "A" + krx["code"].astype(str).str.zfill(6)
krx거래 = krx.pivot_table(index="date", columns="종목코드", values="trading_value").resample("W-FRI").sum(min_count=1)
개인 = krx.pivot_table(index="date", columns="종목코드", values="retail_net_value").resample("W-FRI").sum(min_count=1)
개인수급 = 개인 / krx거래.shift(1).rolling(4).mean()   # 개인 순매수는 예전에 받아 둔 KRX 파일에 있는 종목만
if 보완:  # 회전율용 거래대금은 91개 전부 있는 DataGuide 일간 거래대금(원)
    거래 = pd.concat([일간읽기("54_전종목_일간거래대금_2010_2019.xlsx"), 일간읽기("55_전종목_일간거래대금_2020_2026.xlsx")])
    거래 = 거래[~거래.index.duplicated()].sort_index()
    거래 = 거래[거래.index >= "2015-01-01"].resample("W-FRI").sum(min_count=1)
else:
    거래 = krx거래


def 붙이기(df, 표, 이름):
    s = 표.stack().rename(이름).reset_index()
    s.columns = ["주", "종목코드", 이름]
    return df.merge(s, on=["주", "종목코드"], how="left")


d = 신호.copy()
for h in 보유들:
    d = 붙이기(d, 앞[h], f"앞{h}")
d = 붙이기(d, 지난4, "지난4주")
d = 붙이기(d, 지난52, "지난52주")
d = 붙이기(d, 거래.rolling(4).sum(), "거래4주")
d = 붙이기(d, 개인수급, "개인수급")
d = 붙이기(d, 개인수급.shift(-1), "다음주개인수급")
d["연월"] = 연월_이동(d["주"].dt.strftime("%Y-%m"), -1)  # 직전 월말 시가총액
d = d.merge(패널.rename(columns={"시가총액_백만원": "시총"}), on=["연월", "종목코드"], how="left")
d["log시총"] = np.log(d["시총"])
d["회전율4주"] = d["거래4주"] / (d["시총"] * 1e6)
d = d[(d["주"] >= 시작) & (d["주"] <= 끝)]

if 보완:  # 시점별 구성: 그 주 직전 6월 말 결정일 기준 음식료 지수에 있던 종목만 (첫 결정일 전은 2016년 목록)
    pit = pd.read_csv(os.path.join(폴더_검색원자료, "data", "universe_pit.csv"), dtype=str)
    pit["종목코드"] = "A" + pit["code"].str.zfill(6)
    pit["결정일"] = pd.to_datetime(pit["decision_date"])
    결정일들 = sorted(pit["결정일"].unique())
    구성 = {k: set(g["종목코드"]) for k, g in pit.groupby("결정일")}
    def 그때구성(주):
        앞선 = [k for k in 결정일들 if k <= 주]
        return 구성[앞선[-1] if 앞선 else 결정일들[0]]
    n0 = len(d)
    d = d[[c in 그때구성(w) for c, w in zip(d["종목코드"], d["주"])]]
    로그(f"[보완후] 시점별 구성 필터: {n0:,} → {len(d):,}줄, 주당 평균 종목 수(기업명) "
       f"{d[d['group_type'] == 'corp'].groupby('주').size().mean():.1f}")


def 기간안(df, h):
    """앞 h주 수익률이 구간 안에서 끝나는 주만"""
    return df[df["주"] + pd.Timedelta(weeks=h) <= pd.Timestamp(끝)]


def nw(x, h=1):
    x = pd.Series(x).dropna()
    T = len(x)
    기본 = int(np.floor(4 * (T / 100) ** (2 / 9))) if T > 1 else 0
    return 뉴이웨스트_t(x, max(기본, h - 1))


# ───────── H1·H2·H3: 3분위 Q3−Q1 ─────────
스프레드 = {}
표1 = []
for 채널 in ["corp", "brand"]:
    for h in 보유들:
        x = 기간안(d[d["group_type"] == 채널], h).dropna(subset=["ASVI", f"앞{h}"])
        줄 = {}
        for 주, g in x.groupby("주"):
            if len(g) < 최소:
                continue
            q = pd.qcut(g["ASVI"].rank(method="first"), 3, labels=False)
            줄[주] = (g.loc[q == 2, f"앞{h}"].mean() - g.loc[q == 0, f"앞{h}"].mean()) * 100
        s = pd.Series(줄)
        스프레드[(채널, h)] = s
        표1.append({"채널": "기업명" if 채널 == "corp" else "브랜드", "보유주": h, "Q3−Q1_%": s.mean(),
                   "NW_t": nw(s, h), "주수": len(s), "평균종목수": x.groupby("주").size().mean()})
표1 = pd.DataFrame(표1)
차 = (스프레드[("brand", 4)] - 스프레드[("corp", 4)]).dropna()
표1.loc[len(표1)] = {"채널": "H3 브랜드−기업명", "보유주": 4, "Q3−Q1_%": 차.mean(), "NW_t": nw(차, 4), "주수": len(차)}
표1.round(3).to_csv(os.path.join(출력, "H1_H2_H3_3분위.csv"), index=False, encoding="utf-8-sig")


# ───────── 매주 횡단면 회귀 (z점수) ─────────
def 주별회귀(x, y, 설명, h):
    계수 = {}
    for 주, g in x.dropna(subset=[y, *설명]).groupby("주"):
        if len(g) < 최소:
            continue
        X = np.column_stack([np.ones(len(g))] + [(g[c] - g[c].mean()) / g[c].std() for c in 설명])
        if not np.isfinite(X).all():
            continue
        b, *_ = np.linalg.lstsq(X, g[y].values * (100 if y.startswith("앞") else 1), rcond=None)
        계수[주] = b[1:]
    c = pd.DataFrame.from_dict(계수, orient="index", columns=설명)
    return [{"변수": v, "평균계수": c[v].mean(), "NW_t": nw(c[v], h), "주수": len(c)} for v in 설명]


표2 = []
for 채널, 이름 in [("corp", "기업명"), ("brand", "브랜드")]:
    x = 기간안(d[d["group_type"] == 채널], 4)
    for r in 주별회귀(x, "앞4", ["ASVI", "가속도", "지난4주"], 4):
        표2.append({"검정": "H4", "채널": 이름, **r})
    for r in 주별회귀(x, "앞4", ["ASVI", "log시총", "지난4주", "지난52주", "회전율4주"], 4):
        표2.append({"검정": "H5", "채널": 이름, **r})
x = d[d["group_type"] == "corp"]
for r in 주별회귀(x, "다음주개인수급", ["ASVI", "개인수급"], 1):
    표2.append({"검정": "H7", "채널": "기업명", **r})
x = d[d["group_type"] == "brand"]
for r in 주별회귀(x, "다음주개인수급", ["ASVI", "개인수급"], 1):
    표2.append({"검정": "H7(참고)", "채널": "브랜드", **r})
표2 = pd.DataFrame(표2)
표2.round(3).to_csv(os.path.join(출력, "H4_H5_H7_회귀.csv"), index=False, encoding="utf-8-sig")

# 측정치 확인: ASVI와 회전율 상관 (매주 순위상관 평균)
상관 = d.dropna(subset=["ASVI", "회전율4주"]).groupby(["group_type", "주"]).apply(
    lambda g: g["ASVI"].rank().corr(g["회전율4주"].rank()) if len(g) >= 최소 else np.nan).groupby("group_type").mean()

# 그림: 보유 기간별 Q3−Q1
plt = 한글_그림설정()
fig, ax = plt.subplots(figsize=(7, 4.2))
for 채널, 이름, 색 in [("corp", "기업명 검색", "#7F8C8D"), ("brand", "브랜드 검색", "#004C86")]:
    t = 표1[표1["채널"] == 이름]
    ax.plot(t["보유주"], t["Q3−Q1_%"], marker="o", label=이름, color=색)
ax.axhline(0, color="black", lw=0.8)
ax.set_xticks(보유들); ax.set_xlabel("보유 기간 (주)"); ax.set_ylabel("검색 급등 상위 - 하위 누적 수익률 (%p)")
ax.set_title(f"검색 급등 3분위 스프레드 ({구간})"); ax.legend()
fig.tight_layout(); fig.savefig(os.path.join(출력, "그림_보유기간별스프레드.png"), dpi=150)

pd.set_option("display.width", 200)
로그("\n===== H1·H2·H3 (3분위 Q3−Q1, %)"); 로그(표1.round(3).to_string(index=False))
로그("\n===== H4·H5·H7 (주별 횡단면 회귀, 1 표준편차당)"); 로그(표2.round(3).to_string(index=False))
로그("\n===== ASVI와 4주 회전율의 순위상관 (주별 평균)"); 로그(상관.round(3).to_string())
