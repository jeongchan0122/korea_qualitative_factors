# 07. 주제 2: 사업 설명이 비슷한 회사(이웃)들의 이번 달 수익률 → 내 종목 다음 달 수익률.
# 규칙: 아이디어 리서치/주제2_3_규칙고정.md
# 실행: python 07_기술연결.py        (IS: 점수 월 2001-06 ~ 2015-11)
#       python 07_기술연결.py OOS    (OOS: 점수 월 2015-12 ~ 2026-08, IS 판정 뒤 한 번만)
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys, re, gzip, glob
import numpy as np
import pandas as pd
from collections import Counter
from scipy import sparse


def tfidf(글들, 최소문서=5, 최대비율=0.5):
    """scikit-learn TfidfVectorizer 기본값과 같은 계산 (설치 안 돼 있어서 직접 구현).
    tf = 단어 횟수, idf = ln((1+n)/(1+df)) + 1, 문서마다 L2 정규화. min_df=5, max_df=0.5."""
    세기 = [Counter(w.upper() for w in 단어.findall(s)) for s in 글들]
    n = len(세기)
    df = Counter(w for c in 세기 for w in c)
    사전 = {w: i for i, w in enumerate(sorted(w for w, k in df.items() if 최소문서 <= k <= 최대비율 * n))}
    idf = np.array([np.log((1 + n) / (1 + df[w])) + 1 for w in sorted(사전, key=사전.get)])
    행, 열, 값 = [], [], []
    for i, c in enumerate(세기):
        for w, k in c.items():
            j = 사전.get(w)
            if j is not None:
                행.append(i); 열.append(j); 값.append(k * idf[j])
    X = sparse.csr_matrix((값, (행, 열)), shape=(n, len(사전)))
    노름 = np.sqrt(np.asarray(X.multiply(X).sum(axis=1)).ravel())
    노름[노름 == 0] = 1
    return sparse.diags(1 / 노름) @ X

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import 분석대상, 시장안_z, 시장안_순위z, 연월_이동, 연월_정수, 뉴이웨스트_t, 표_불러오기, 한글_그림설정, 시가총액, 시장, 최소종목수

sys.stdout.reconfigure(encoding="utf-8")
구간 = "OOS" if len(sys.argv) > 1 and sys.argv[1] == "OOS" else "IS"
점수시작, 점수끝 = ("2001-06", "2015-11") if 구간 == "IS" else ("2015-12", "2026-08")
앞끝 = "2007-12"
수익률 = "수정주가수익률_배당포함_상폐반영_%"
업종 = "업종_FnGuide"
이웃수 = 10
내용폴더 = rf"{루트}\데이터\사업내용"
신호폴더 = rf"{루트}\데이터\신호"
출력 = rf"{루트}\주제2_텍스트이웃\결과\{구간}" + ""
os.makedirs(출력, exist_ok=True)
단어 = re.compile(r"[가-힣A-Za-z]{2,}")


def 로그(*a):
    print(*a, flush=True)


# ───────── 1. 해마다 이웃 찾기 (결과는 저장해 두고 다시 씀) ─────────
이웃경로 = os.path.join(신호폴더, "기술이웃.csv")
if not os.path.exists(이웃경로):
    대상 = pd.concat([pd.read_csv(f, dtype=str) for f in glob.glob(rf"{루트}\데이터\목록\다운로드대상*.csv")])
    대상 = 대상.sort_values("접수일").drop_duplicates(["종목코드", "회계연도", "결산월"], keep="first")
    대상["경로"] = [os.path.join(내용폴더, y, f"{r}.txt.gz") for y, r in zip(대상["회계연도"], 대상["접수번호"])]
    대상 = 대상[대상["경로"].map(os.path.exists)]
    # 데이터 품질 필터 (주제 1과 같음): 깨진 글자 ≥ 1%인 원문은 제외
    품질 = pd.read_csv(os.path.join(신호폴더, "문서품질.csv"), dtype={"접수번호": str})
    대상 = 대상[~대상["접수번호"].isin(set(품질.loc[품질["깨진글자비율"] >= 0.01, "접수번호"]))]
    대상 = 대상.sort_values("접수일").drop_duplicates(["종목코드", "회계연도"], keep="last")
    줄 = []
    for 연도, g in 대상.groupby("회계연도"):
        if len(g) < 50:
            continue
        글들 = [gzip.open(p, "rt", encoding="utf-8").read() for p in g["경로"]]
        X = tfidf(글들)
        S = (X @ X.T).toarray()
        np.fill_diagonal(S, -1)
        코드 = g["종목코드"].values
        접수월 = (g["접수일"].str[:4] + "-" + g["접수일"].str[4:6]).values
        for i in range(len(g)):
            상위 = np.argsort(-S[i])[:이웃수]
            for j in 상위:
                if S[i, j] > 0:
                    줄.append((코드[i], 연도, 접수월[i], 코드[j], S[i, j]))
        로그(f"  회계연도 {연도}: 보고서 {len(g):,}건, 단어 {X.shape[1]:,}개")
    pd.DataFrame(줄, columns=["종목코드", "회계연도", "접수월", "이웃코드", "유사도"]).to_csv(
        이웃경로, index=False, encoding="utf-8-sig")
이웃 = pd.read_csv(이웃경로, dtype={"회계연도": str})

# ───────── 2. 매달 신호 ─────────
패널 = 표_불러오기("월별패널", ["연월", "종목코드", "종목명", 시장, "거래정지구분", "관리감리구분", 시가총액,
                         "종가_수정안됨_원", 업종, "베타_52주_일간", 수익률])
월수익 = 패널.pivot_table(index="연월", columns="종목코드", values=수익률)
월들 = sorted(m for m in 월수익.index if 점수시작 <= m <= 점수끝)

# 점수 월 m에 쓸 보고서: 접수월 ≤ m, 15개월 이내, 가장 최근
보고 = 이웃[["종목코드", "회계연도", "접수월"]].drop_duplicates()
보고["_t"] = 연월_정수(보고["접수월"])
업종표 = 패널.set_index(["연월", "종목코드"])[업종]
신호줄 = []
for m in 월들:
    t = 연월_정수([m])[0]
    쓸 = 보고[(보고["_t"] <= t) & (보고["_t"] > t - 15)].sort_values("_t").drop_duplicates("종목코드", keep="last")
    e = 이웃.merge(쓸[["종목코드", "회계연도"]], on=["종목코드", "회계연도"])
    r = 월수익.loc[m]
    e = e.assign(이웃수익=e["이웃코드"].map(r)).dropna(subset=["이웃수익"])
    내업종 = e["종목코드"].map(lambda c: 업종표.get((m, c)))
    이웃업종 = e["이웃코드"].map(lambda c: 업종표.get((m, c)))
    e["다른업종"] = 내업종.notna() & 이웃업종.notna() & (내업종 != 이웃업종)
    for 이름, ee in [("기술모멘텀_전체", e), ("기술모멘텀_다른업종", e[e["다른업종"]])]:
        if ee.empty:
            continue
        합 = ee.assign(곱=ee["유사도"] * ee["이웃수익"]).groupby("종목코드")[["곱", "유사도"]].sum()
        s = 합["곱"] / 합["유사도"]
        신호줄.append(pd.DataFrame({"연월": m, "종목코드": s.index.values, "버전": 이름, "값": s.values}))
신호 = pd.concat(신호줄).pivot_table(index=["연월", "종목코드"], columns="버전", values="값").reset_index()
로그(f"[{구간}] 신호 종목-월 {len(신호):,}줄, {신호['연월'].min()} ~ {신호['연월'].max()}")

# ───────── 3. 검정 표 만들기 ─────────
p = 패널[(패널["연월"] >= 점수시작) & (패널["연월"] <= 점수끝)].copy()
p = p[분석대상(p)].copy()
다음 = 패널[["연월", "종목코드", 수익률]].dropna().copy()
다음["연월"] = 연월_이동(다음["연월"], -1)
p = p.merge(다음.rename(columns={수익률: "다음달수익률"}), on=["연월", "종목코드"], how="left")
# 자기 1개월 수익률, 12-1 모멘텀
로그수익 = np.log1p(월수익 / 100)
모멘텀 = np.expm1(로그수익.shift(1).rolling(11, min_periods=9).sum()) * 100
p["자기1개월"] = [월수익.at[m, c] if c in 월수익.columns else np.nan for m, c in zip(p["연월"], p["종목코드"])]
p["자기모멘텀"] = [모멘텀.at[m, c] if c in 모멘텀.columns else np.nan for m, c in zip(p["연월"], p["종목코드"])]
p["_값"] = np.log(p[시가총액]); p["사이즈"] = 시장안_z(p, "_값")
p["_값"] = p["베타_52주_일간"]; p["베타"] = 시장안_z(p, "_값")
p["반전z"] = 시장안_z(p, "자기1개월"); p["모멘텀z"] = 시장안_z(p, "자기모멘텀")
p["코스닥"] = (p[시장] == "KQ").astype(float); p["가중치"] = np.sqrt(p[시가총액])
df = p.merge(신호, on=["연월", "종목코드"], how="inner").dropna(subset=["다음달수익률"])
버전들 = ["기술모멘텀_전체", "기술모멘텀_다른업종"]
for v in 버전들:
    df[f"{v}_z"] = 시장안_순위z(df, v)

시장열 = 표_불러오기("시장시계열", ["연월", "무위험수익률_월_%"]).set_index("연월")["무위험수익률_월_%"]
팩터 = 표_불러오기("FnGuide팩터지수", ["연월", "코드", "수익률_%"])
요인 = 팩터[팩터["코드"].isin(["3FM.2B3.SMB", "3FM.2B3.HML", "3FM.2M3.MOM"])].pivot(index="연월", columns="코드", values="수익률_%")
요인 = 요인.rename(columns={"3FM.2B3.SMB": "SMB", "3FM.2B3.HML": "HML", "3FM.2M3.MOM": "MOM"})
시장r = p.dropna(subset=["다음달수익률"]).groupby("연월").apply(
    lambda g: np.average(g["다음달수익률"], weights=g[시가총액]), include_groups=False)
시장r.index = 연월_이동(시장r.index, 1)
요인["시장초과"] = 시장r - 시장열.reindex(시장r.index)


def 한달회귀(g, 노출, 통제):
    더미 = pd.get_dummies(g[업종], dtype=float).values
    통제 = 통제 + (["코스닥"] if g[시장].nunique() > 1 else [])
    X = np.column_stack([더미, g[노출].values, g[통제].values])
    XtW = X.T * g["가중치"].values
    H = np.linalg.lstsq(XtW @ X, XtW, rcond=None)[0]
    k = 더미.shape[1]
    return H[k:k + len(노출)] @ g["다음달수익률"].values


def 월별b(d, 노출, 통제):
    d = d.dropna(subset=[*노출, *통제, 업종, "가중치"])
    줄 = {m: 한달회귀(g, 노출, 통제) for m, g in d.groupby("연월") if len(g) >= 최소종목수}
    out = pd.DataFrame.from_dict(줄, orient="index", columns=노출).sort_index()
    out.index = 연월_이동(out.index, 1)
    return out


def 요약(x):
    x = pd.Series(x).dropna()
    return {"평균_월%": x.mean(), "NW_t": 뉴이웨스트_t(x), "개월": len(x),
            "앞절반_평균": x[x.index <= 앞끝].mean(), "뒤절반_평균": x[x.index > 앞끝].mean()}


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


표T1, 표T2, 표T3, 누적 = [], [], [], {}
for v in 버전들:
    d = df.dropna(subset=[v]).copy()
    d = d.groupby("연월").filter(lambda g: len(g) >= 최소종목수)
    d["분위"] = d.groupby("연월")[v].transform(lambda x: pd.qcut(x.rank(method="first"), 5, labels=False) + 1)
    for 가중 in ["동일", "시가총액"]:
        w = (lambda g: np.ones(len(g))) if 가중 == "동일" else (lambda g: g[시가총액].values)
        r = d.groupby(["연월", "분위"]).apply(lambda g: np.average(g["다음달수익률"], weights=w(g)), include_groups=False).unstack()
        r.index = 연월_이동(r.index, 1)
        ls = r[5] - r[1]
        누적[(v, 가중)] = ls
        표T1.append({"버전": v, "가중": 가중, **{f"Q{q}": r[q].mean() for q in range(1, 6)},
                    **{f"Q5-Q1_{k}": x for k, x in 요약(ls).items()}})
        if 가중 == "시가총액":
            표T3.append({"버전": v, **다변량NW(ls, 요인[["시장초과", "SMB", "HML", "MOM"]])})
    b = 월별b(d, [f"{v}_z"], ["사이즈", "베타", "반전z", "모멘텀z"])[f"{v}_z"]
    표T2.append({"버전": v, **요약(b)})

for 이름, 표 in [("T1_5분위", 표T1), ("T2_순수FM", 표T2), ("T3_4요인알파", 표T3)]:
    pd.DataFrame(표).round(3).to_csv(os.path.join(출력, f"{이름}.csv"), index=False, encoding="utf-8-sig")

plt = 한글_그림설정()
fig, ax = plt.subplots(figsize=(7, 4.2))
for (v, 가중), ls in 누적.items():
    if 가중 == "시가총액":
        ax.plot(pd.to_datetime(ls.index), (1 + ls.fillna(0) / 100).cumprod(), label=v.replace("기술모멘텀_", ""))
ax.set_yscale("log"); ax.set_title(f"기술 이웃 모멘텀 Q5-Q1 누적 (시가총액가중, {구간})"); ax.legend()
fig.tight_layout(); fig.savefig(os.path.join(출력, "그림_누적.png"), dpi=150)

pd.set_option("display.width", 200)
for 이름 in ["T1_5분위", "T2_순수FM", "T3_4요인알파"]:
    로그(f"\n===== {이름}"); 로그(pd.read_csv(os.path.join(출력, f"{이름}.csv")).to_string(index=False))
