# 05. 주제 1 시험 단계 검정 (IS만). 규칙: 아이디어 리서치/주제1_규칙고정.md
# T1 5분위 포트폴리오, T2 순수 Fama-MacBeth, T3 FnGuide 4요인 대비 알파, T4 테마 7개 통제, T5 다음 분기 서프라이즈
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import (분석대상, 시장안_z, 시장안_순위z, 연월_이동, 뉴이웨스트_t, 표_불러오기, 한글_그림설정,
                   시가총액, 시장, 최소종목수)

sys.stdout.reconfigure(encoding="utf-8")
# 실행: python 05_검정.py (IS)  /  python 05_검정.py OOS (규칙고정 6-2절 사후 가설 검정, 한 번만)
구간 = "OOS" if len(sys.argv) > 1 and sys.argv[1] == "OOS" else "IS"
출력 = rf"{루트}\주제1_사업보고서변화\결과" + ("\\OOS" if 구간 == "OOS" else "") + ""
os.makedirs(출력, exist_ok=True)
수익률 = "수정주가수익률_배당포함_상폐반영_%"
업종 = "업종_FnGuide"
점수시작, 점수끝 = ("2001-03", "2015-11") if 구간 == "IS" else ("2016-03", "2026-08")
앞끝 = "2007-12"
신호들 = ["자카드", "코사인"]
보유들 = [3, 12]
테마들 = ["가치", "수익성", "이익의질", "저변동성", "애널리스트", "모멘텀", "거래회전율"]


def 로그(*a):
    print(*a, flush=True)


# ───────── 데이터 ─────────
유사 = pd.read_csv(rf"{루트}\데이터\신호\유사도.csv", dtype={"접수일": str, "접수번호": str, "접수번호_전년": str})
유사["접수월"] = 유사["접수일"].str[:4] + "-" + 유사["접수일"].str[4:6]
# 데이터 품질 필터 (규칙고정 6-1절): 깨진 글자 ≥ 1% 또는 단어 < 300 → 그 비교 제외
품질 = pd.read_csv(rf"{루트}\데이터\신호\문서품질.csv", dtype={"접수번호": str})
깨짐 = set(품질.loc[품질["깨진글자비율"] >= 0.01, "접수번호"])
n0 = len(유사)
유사 = 유사[~유사["접수번호"].isin(깨짐) & ~유사["접수번호_전년"].isin(깨짐)
          & (유사["단어수"] >= 300) & (유사["단어수_전년"] >= 300)]
print(f"품질 필터: 비교 {n0:,} → {len(유사):,}건", flush=True)
print(유사.groupby("회계연도").size().to_string(), flush=True)

패널 = 표_불러오기("월별패널", ["연월", "종목코드", "종목명", 시장, "거래정지구분", "관리감리구분", 시가총액,
                         "종가_수정안됨_원", 업종, "베타_52주_일간", 수익률])
시장열 = 표_불러오기("시장시계열", ["연월", "무위험수익률_월_%"]).set_index("연월")["무위험수익률_월_%"]
팩터 = 표_불러오기("FnGuide팩터지수", ["연월", "코드", "수익률_%"])
테마 = 표_불러오기("노출_테마", ["연월", "종목코드", *[t for t in 테마들]])

# 분석 대상 + 통제 변수(전체 대상 종목 기준 z) + 다음 달 수익률
패널 = 패널[(패널["연월"] >= 점수시작) & (패널["연월"] <= 점수끝)].copy()
패널 = 패널[분석대상(패널)].copy()
다음 = 표_불러오기("월별패널", ["연월", "종목코드", 수익률]).dropna()
다음["연월"] = 연월_이동(다음["연월"], -1)
패널 = 패널.drop(columns=[수익률]).merge(다음.rename(columns={수익률: "다음달수익률"}), on=["연월", "종목코드"], how="left")
패널["_값"] = np.log(패널[시가총액]); 패널["사이즈"] = 시장안_z(패널, "_값")
패널["_값"] = 패널["베타_52주_일간"]; 패널["베타"] = 시장안_z(패널, "_값")
패널["코스닥"] = (패널[시장] == "KQ").astype(float)
패널["가중치"] = np.sqrt(패널[시가총액])
패널 = 패널.drop(columns=["_값"])
패널 = 패널.merge(테마, on=["연월", "종목코드"], how="left")
for t in 테마들:
    패널[t] = 패널[t].fillna(0.0)

# 시장 수익률(분석 대상 시가총액 가중) → 시장 초과수익률 (수익률 월 기준)
시장r = 패널.dropna(subset=["다음달수익률"]).groupby("연월").apply(
    lambda g: np.average(g["다음달수익률"], weights=g[시가총액]))
시장r.index = 연월_이동(시장r.index, 1)
시장초과 = 시장r - 시장열.reindex(시장r.index)
요인 = 팩터[팩터["코드"].isin(["3FM.2B3.SMB", "3FM.2B3.HML", "3FM.2M3.MOM"])].pivot(index="연월", columns="코드", values="수익률_%")
요인 = 요인.rename(columns={"3FM.2B3.SMB": "SMB", "3FM.2B3.HML": "HML", "3FM.2M3.MOM": "MOM"})
요인["시장초과"] = 시장초과


def 신호패널(보유):
    """보고서 접수월 f → 점수 월 f ~ f+보유-1. 같은 종목·월에 여러 개면 가장 최근 접수."""
    줄 = []
    for k in range(보유):
        d = 유사[["종목코드", "접수월", "접수일", "회계연도", *신호들, "길이변화_로그"]].copy()
        d["연월"] = 연월_이동(d["접수월"], k)
        줄.append(d)
    d = pd.concat(줄).sort_values("접수일").drop_duplicates(["종목코드", "연월"], keep="last")
    df = 패널.merge(d, on=["연월", "종목코드"], how="inner").dropna(subset=["다음달수익률", *신호들])
    df = df.groupby("연월").filter(lambda g: len(g) >= 최소종목수)
    for s in 신호들:
        df[f"{s}_z"] = 시장안_순위z(df, s)
    df["길이변화"] = 시장안_z(df, "길이변화_로그")
    return df


# ───────── 회귀 도구 ─────────
def 한달회귀(g, 노출, 통제):
    """순수 버전 WLS: 업종 더미(절편 대신) + 노출 + 통제. 노출 b = 노출 1, 나머지 0 포트폴리오 수익률."""
    더미 = pd.get_dummies(g[업종], dtype=float).values
    통제 = 통제 + (["코스닥"] if g[시장].nunique() > 1 else [])
    X = np.column_stack([더미, g[노출].values, g[통제].values])
    XtW = X.T * g["가중치"].values
    H = np.linalg.lstsq(XtW @ X, XtW, rcond=None)[0]
    k = 더미.shape[1]
    return H[k:k + len(노출)] @ g["다음달수익률"].values


def 월별b(df, 노출, 통제):
    d = df.dropna(subset=[*노출, *통제, 업종, "가중치"])
    줄 = {m: 한달회귀(g, 노출, 통제) for m, g in d.groupby("연월") if len(g) >= 최소종목수}
    out = pd.DataFrame.from_dict(줄, orient="index", columns=노출).sort_index()
    out.index = 연월_이동(out.index, 1)
    return out


def 요약(x):
    x = pd.Series(x).dropna()
    앞, 뒤 = x[x.index <= 앞끝], x[x.index > 앞끝]
    return {"평균_월%": x.mean(), "NW_t": 뉴이웨스트_t(x), "개월": len(x),
            "앞절반_평균": 앞.mean(), "뒤절반_평균": 뒤.mean()}


def 다변량NW(y, X):
    d = pd.concat([y.rename("y"), X], axis=1).dropna()
    Xm = np.column_stack([np.ones(len(d)), d[X.columns].values])
    b, *_ = np.linalg.lstsq(Xm, d["y"].values, rcond=None)
    e = d["y"].values - Xm @ b
    T = len(d); L = int(np.floor(4 * (T / 100) ** (2 / 9)))
    S = (Xm * e[:, None]).T @ (Xm * e[:, None]) / T
    for l in range(1, L + 1):
        G = (Xm[l:] * e[l:, None]).T @ (Xm[:-l] * e[:-l, None]) / T
        S += (1 - l / (L + 1)) * (G + G.T)
    역 = np.linalg.inv(Xm.T @ Xm / T)
    se = np.sqrt(np.diag(역 @ S @ 역) / T)
    return pd.Series({"알파_월%": b[0], "알파_t": b[0] / se[0], "개월": T,
                      **{f"{c}_베타": b[i + 1] for i, c in enumerate(X.columns)}})


# ───────── 검정 ─────────
표T1, 표T2, 표T3, 표T4, 분위평균, 롱숏들 = [], [], [], [], [], {}
for 보유 in 보유들:
    df = 신호패널(보유)
    로그(f"[{보유}개월 보유] 종목-월 {len(df):,}줄, 점수 월 {df['연월'].nunique()}개, "
       f"{df['연월'].min()} ~ {df['연월'].max()}")
    for s in 신호들:
        # T1 5분위
        d = df.copy()
        d["분위"] = d.groupby("연월")[s].transform(lambda x: pd.qcut(x.rank(method="first"), 5, labels=False) + 1)
        for 가중 in ["동일", "시가총액"]:
            w = (lambda g: np.ones(len(g))) if 가중 == "동일" else (lambda g: g[시가총액].values)
            r = d.groupby(["연월", "분위"]).apply(lambda g: np.average(g["다음달수익률"], weights=w(g))).unstack()
            r.index = 연월_이동(r.index, 1)
            ls = r[5] - r[1]
            롱숏들[(s, 보유, 가중)] = ls
            표T1.append({"신호": s, "보유": 보유, "가중": 가중, **{f"Q{q}": r[q].mean() for q in range(1, 6)},
                        **{f"Q5-Q1_{k}": v for k, v in 요약(ls).items()}})
            분위평균.append(r.mean().rename(f"{s}_{보유}개월_{가중}"))
            # T3 1층: 시가총액가중 롱숏
            if 가중 == "시가총액":
                표T3.append({"신호": s, "보유": 보유, **다변량NW(ls, 요인[["시장초과", "SMB", "HML", "MOM"]])})
        # T2 순수 FM (+ 길이 통제)
        for 이름, 통제 in [("순수", ["사이즈", "베타"]), ("순수+길이변화", ["사이즈", "베타", "길이변화"])]:
            b = 월별b(df, [f"{s}_z"], 통제)[f"{s}_z"]
            표T2.append({"신호": s, "보유": 보유, "버전": 이름, **요약(b)})
        # T4 2층: 테마 7개 통제
        b = 월별b(df, [f"{s}_z"], ["사이즈", "베타", *테마들])[f"{s}_z"]
        표T4.append({"신호": s, "보유": 보유, **요약(b)})

pd.DataFrame(표T1).round(3).to_csv(os.path.join(출력, "T1_5분위.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(표T2).round(3).to_csv(os.path.join(출력, "T2_순수FM.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(표T3).round(3).to_csv(os.path.join(출력, "T3_4요인알파.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(표T4).round(3).to_csv(os.path.join(출력, "T4_테마통제.csv"), index=False, encoding="utf-8-sig")

# T5 메커니즘: 회계연도 t 신호 → t+1 1분기 영업이익 서프라이즈 (12월 결산)
분기 = 표_불러오기("분기실적", ["종목코드", "회계연도", "분기", "결산월_현재", "영업이익_서프라이즈_%"])
분기 = 분기[(분기["분기"] == "1Q")].copy()
분기["회계연도"] = 분기["회계연도"].astype(int) - 1
d = 유사[유사["결산월"] == 12].merge(분기, on=["종목코드", "회계연도"]).dropna(subset=["영업이익_서프라이즈_%"])
표T5 = []
for s in 신호들:
    기울기 = {}
    for 연도, g in d.groupby("회계연도"):
        if (연도 > 2014 if 구간 == "IS" else not (2015 <= 연도 <= 2025)) or len(g) < 최소종목수:
            continue
        x = (g[s].rank() - g[s].rank().mean()) / g[s].rank().std()
        y = (g["영업이익_서프라이즈_%"].rank() - g["영업이익_서프라이즈_%"].rank().mean()) / g["영업이익_서프라이즈_%"].rank().std()
        기울기[연도] = float(np.polyfit(x, y, 1)[0])
    k = pd.Series(기울기)
    표T5.append({"신호": s, "연도수": len(k), "평균기울기": k.mean(), "t": k.mean() / (k.std() / np.sqrt(len(k))),
                "양수연도": int((k > 0).sum())})
pd.DataFrame(표T5).round(3).to_csv(os.path.join(출력, "T5_다음분기서프라이즈.csv"), index=False, encoding="utf-8-sig")

# 그림: 분위별 평균, 누적 롱숏
plt = 한글_그림설정()
fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
for s, 보유, 가중 in [("자카드", 3, "동일"), ("자카드", 3, "시가총액")]:
    m = [x for x in 분위평균 if x.name == f"{s}_{보유}개월_{가중}"][0]
    ax[0].plot(range(1, 6), m.values, marker="o", label=f"{가중}가중")
ax[0].set_xticks(range(1, 6)); ax[0].set_xticklabels(["Q1\n많이 바꿈", "Q2", "Q3", "Q4", "Q5\n안 바꿈"])
ax[0].set_ylabel("다음 달 평균 수익률 (%)"); ax[0].set_title("자카드 5분위 (3개월 보유, IS)"); ax[0].legend()
for (s, 보유, 가중), ls in 롱숏들.items():
    if s == "자카드" and 보유 == 12:
        ax[1].plot(pd.to_datetime(ls.index), (1 + ls.fillna(0) / 100).cumprod(), label=f"{가중}가중")
ax[1].set_title("자카드 Q5−Q1 누적 (12개월 보유, IS)"); ax[1].set_yscale("log"); ax[1].legend()
fig.tight_layout(); fig.savefig(os.path.join(출력, "그림1_분위와누적.png"), dpi=150)

pd.set_option("display.width", 200)
for 이름 in ["T1_5분위", "T2_순수FM", "T3_4요인알파", "T4_테마통제", "T5_다음분기서프라이즈"]:
    로그(f"\n===== {이름}")
    로그(pd.read_csv(os.path.join(출력, f"{이름}.csv")).to_string(index=False))
