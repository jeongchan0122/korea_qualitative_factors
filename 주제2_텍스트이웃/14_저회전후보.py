# 14. 회전율 낮은 후보 ① 이웃 실적 서프라이즈, ③ 텍스트 이웃 대비 가치
# 규칙: 아이디어 리서치/주제2_3_규칙고정.md "회전율 낮은 후보 ①·③"
# 실행: python 14_저회전후보.py (IS: 순수 FM, 신호 회전율, 비용 전후 롱숏, 3층) / python 14_저회전후보.py OOS (순수 FM·비용 롱숏만, 한 번)
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import 분석대상, 시장안_z, 시장안_순위z, 연월_이동, 연월_정수, 뉴이웨스트_t, 표_불러오기, 시가총액, 시장, 최소종목수
import 한국_포트폴리오 as P

sys.stdout.reconfigure(encoding="utf-8")
구간 = "OOS" if "OOS" in sys.argv[1:] else "IS"
점수시작, 점수끝 = ("2001-06", "2015-11") if 구간 == "IS" else ("2015-12", "2026-08")
앞끝 = "2007-12"
수익률 = "수정주가수익률_배당포함_상폐반영_%"
업종 = "업종_FnGuide"
출력 = rf"{루트}\주제2_텍스트이웃\결과\저회전후보\{구간}" + ""
os.makedirs(출력, exist_ok=True)


def 로그(*a):
    print(*a, flush=True)


# ───────── 재료 ─────────
이웃 = pd.read_csv(rf"{루트}\데이터\신호\기술이웃.csv", dtype={"회계연도": str})
보고 = 이웃[["종목코드", "회계연도", "접수월"]].drop_duplicates()
보고["_t"] = 연월_정수(보고["접수월"])
분기 = 표_불러오기("분기실적", ["종목코드", "사용가능일", "영업이익_서프라이즈_%"]).dropna()
분기["사용가능월"] = 분기["사용가능일"].dt.strftime("%Y-%m")
테마 = 표_불러오기("노출_테마", ["연월", "종목코드", "가치"])
가치표 = 테마.set_index(["연월", "종목코드"])["가치"]

신호줄 = []
for m in sorted(테마["연월"].unique()):
    if not (점수시작 <= m <= 점수끝):
        continue
    t = 연월_정수([m])[0]
    쓸 = 보고[(보고["_t"] <= t) & (보고["_t"] > t - 15)].sort_values("_t").drop_duplicates("종목코드", keep="last")
    e = 이웃.merge(쓸[["종목코드", "회계연도"]], on=["종목코드", "회계연도"])
    # ① 최근 3개월 안 발표된 가장 최근 서프라이즈 (월별 1~99% 윈저라이즈)
    창 = set(연월_이동([m] * 3, [-2, -1, 0]))
    s = 분기[분기["사용가능월"].isin(창)].sort_values("사용가능일").drop_duplicates("종목코드", keep="last")
    lo, hi = s["영업이익_서프라이즈_%"].quantile([0.01, 0.99])
    서프 = s.set_index("종목코드")["영업이익_서프라이즈_%"].clip(lo, hi)
    e1 = e.assign(값=e["이웃코드"].map(서프)).dropna(subset=["값"])
    합1 = e1.assign(곱=e1["유사도"] * e1["값"]).groupby("종목코드").agg(곱=("곱", "sum"), 유사도=("유사도", "sum"), 수=("값", "size"))
    합1 = 합1[합1["수"] >= 2]
    # ③ 이웃 가치 평균
    가 = 가치표.xs(m, level="연월") if m in 가치표.index.get_level_values(0) else pd.Series(dtype=float)
    e3 = e.assign(값=e["이웃코드"].map(가)).dropna(subset=["값"])
    합3 = e3.assign(곱=e3["유사도"] * e3["값"]).groupby("종목코드").agg(곱=("곱", "sum"), 유사도=("유사도", "sum"), 수=("값", "size"))
    합3 = 합3[합3["수"] >= 2]
    d = pd.DataFrame({"종목코드": sorted(set(합1.index) | set(합3.index) | set(서프.index))})
    d["연월"] = m
    d["이웃서프"] = d["종목코드"].map(합1["곱"] / 합1["유사도"])
    d["자기서프"] = d["종목코드"].map(서프)
    d["이웃가치평균"] = d["종목코드"].map(합3["곱"] / 합3["유사도"])
    신호줄.append(d)
신호 = pd.concat(신호줄, ignore_index=True)
로그(f"[{구간}] 신호 {len(신호):,}줄, {신호['연월'].min()} ~ {신호['연월'].max()}")

# ───────── 회귀 표 ─────────
패널 = 표_불러오기("월별패널", ["연월", "종목코드", "종목명", 시장, "거래정지구분", "관리감리구분", 시가총액,
                         "종가_수정안됨_원", 업종, "베타_52주_일간", 수익률])
월수익 = 패널.pivot_table(index="연월", columns="종목코드", values=수익률)
p = 패널[(패널["연월"] >= 점수시작) & (패널["연월"] <= 점수끝)].copy()
p = p[분석대상(p)].copy()
다음 = 패널[["연월", "종목코드", 수익률]].dropna().copy()
다음["연월"] = 연월_이동(다음["연월"], -1)
p = p.merge(다음.rename(columns={수익률: "다음달수익률"}), on=["연월", "종목코드"], how="left")
모멘텀 = np.expm1(np.log1p(월수익 / 100).shift(1).rolling(11, min_periods=9).sum()) * 100
p = p.merge(월수익.stack().rename("자기1개월").reset_index(), on=["연월", "종목코드"], how="left")
p = p.merge(모멘텀.stack().rename("자기모멘텀").reset_index(), on=["연월", "종목코드"], how="left")
p = p.merge(테마, on=["연월", "종목코드"], how="left").merge(신호, on=["연월", "종목코드"], how="left")
p["_값"] = np.log(p[시가총액]); p["사이즈"] = 시장안_z(p, "_값")
p["_값"] = p["베타_52주_일간"]; p["베타"] = 시장안_z(p, "_값")
p["반전z"] = 시장안_z(p, "자기1개월"); p["모멘텀z"] = 시장안_z(p, "자기모멘텀")
p["자기서프z"] = 시장안_z(p, "자기서프").fillna(0.0)
p["코스닥"] = (p[시장] == "KQ").astype(float); p["가중치"] = np.sqrt(p[시가총액])
p["이웃대비가치"] = p["가치"] - p["이웃가치평균"]
p = p.dropna(subset=["다음달수익률"])
p["①이웃서프z"] = 시장안_순위z(p, "이웃서프")
p["③이웃대비가치z"] = 시장안_순위z(p, "이웃대비가치")
p["기존가치z"] = 시장안_순위z(p.assign(_v=p["가치"].where(p["이웃대비가치"].notna())), "_v")
통제 = ["사이즈", "베타", "반전z", "모멘텀z"]


def 월별b(d, 노출, 통제):
    d = d.dropna(subset=[*노출, *통제, 업종, "가중치"])
    b = {}
    for m, g in d.groupby("연월"):
        if len(g) < 최소종목수:
            continue
        더미 = pd.get_dummies(g[업종], dtype=float).values
        c = 통제 + (["코스닥"] if g[시장].nunique() > 1 else [])
        X = np.column_stack([더미, g[노출].values, g[c].values])
        XtW = X.T * g["가중치"].values
        H = np.linalg.lstsq(XtW @ X, XtW, rcond=None)[0]
        b[m] = H[더미.shape[1]:더미.shape[1] + len(노출)] @ g["다음달수익률"].values
    out = pd.DataFrame.from_dict(b, orient="index", columns=노출).sort_index()
    out.index = 연월_이동(out.index, 1)
    return out


def 요약(x, 이름):
    x = pd.Series(x).dropna()
    return {"신호": 이름, "b_월%": x.mean(), "NW_t": 뉴이웨스트_t(x), "개월": len(x),
            "앞절반": x[x.index <= 앞끝].mean(), "뒤절반": x[x.index > 앞끝].mean()}


표 = [요약(월별b(p, ["①이웃서프z"], 통제 + ["자기서프z"])["①이웃서프z"], "① 이웃 실적 서프라이즈 (+자기 서프 통제)"),
     요약(월별b(p, ["③이웃대비가치z"], 통제)["③이웃대비가치z"], "③ 텍스트 이웃 대비 가치"),
     요약(월별b(p, ["기존가치z"], 통제)["기존가치z"], "(비교) 기존 가치, ③과 같은 표본")]
표 = pd.DataFrame(표)


def 순위상관(열):
    r = []
    for m, g in p.groupby("연월"):
        다음 = p[p["연월"] == 연월_이동([m], 1)[0]].set_index("종목코드")[열].dropna()
        x = g.set_index("종목코드")[열].reindex(다음.index).dropna()
        if len(x) >= 최소종목수:
            r.append(x.rank().corr(다음.reindex(x.index).rank()))
    return np.mean(r)


표["신호_달간순위상관"] = [순위상관("①이웃서프z"), 순위상관("③이웃대비가치z"), 순위상관("기존가치z")]


# ───────── 비용 전후 시가총액가중 5분위 롱숏 ─────────
def 롱숏비중(열):
    줄, 전 = [], None
    월들 = sorted(p["연월"].unique())
    전체 = 연월_이동([월들[0]] * (연월_정수([월들[-1]])[0] - 연월_정수([월들[0]])[0] + 1),
                 list(range(연월_정수([월들[-1]])[0] - 연월_정수([월들[0]])[0] + 1)))
    묶 = dict(tuple(p.groupby("연월")))
    for m in 전체:
        g = 묶.get(m, p.iloc[:0]).dropna(subset=[열, 시가총액])
        if len(g) >= 최소종목수:
            r = g[열].rank(pct=True)
            전 = [(g[r >= 0.8], 1.0), (g[r <= 0.2], -1.0)]
        if 전 is None:
            continue
        for gg, 부호 in 전:
            w = gg.set_index("종목코드")[시가총액]
            for c, v in (w / w.sum()).items():
                줄.append((m, c, 부호 * v))
    return pd.DataFrame(줄, columns=["연월", "종목코드", "비중"])


성적 = []
for 열, 이름 in [("①이웃서프z", "①"), ("③이웃대비가치z", "③"), ("기존가치z", "(비교) 기존 가치")]:
    r = P.수익_회전(롱숏비중(열), p)
    총, 순 = r["수익_%"], P.비용차감(r)
    성적.append({"신호": 이름, "비용전_월%": 총.mean(), "비용전_t": 뉴이웨스트_t(총.dropna()),
               "비용후_월%": 순.mean(), "비용후_t": 뉴이웨스트_t(순.dropna()), "월회전율": r["회전율"].mean()})
성적 = pd.DataFrame(성적)

pd.set_option("display.width", 220)
표.round(3).to_csv(os.path.join(출력, "순수FM.csv"), index=False, encoding="utf-8-sig")
성적.round(3).to_csv(os.path.join(출력, "롱숏_비용전후.csv"), index=False, encoding="utf-8-sig")
로그("\n===== 순수 Fama-MacBeth (주 검정)"); 로그(표.round(3).to_string(index=False))
로그("\n===== 시가총액가중 5분위 롱숏 (10편 비용)"); 로그(성적.round(3).to_string(index=False))

# ───────── 3층 (IS만): SC 통제판 5개 vs ① 6번째 테마 / ③ 가치 대체 ─────────
if 구간 == "IS":
    테마5 = ["가치", "수익성", "이익의질", "저변동성", "애널리스트"]
    df = P.기본자료(테마5, 점수끝)
    df = df[df["연월"] >= 점수시작].reset_index(drop=True)
    df = df.merge(p[["연월", "종목코드", "이웃서프", "이웃대비가치"]], on=["연월", "종목코드"], how="left")
    df["①"] = 시장안_순위z(df, "이웃서프")
    df["③"] = 시장안_순위z(df, "이웃대비가치")
    결과 = {}
    for 이름, 테 in [("SC 5개 (기존)", 테마5), ("SC + ① (6개)", 테마5 + ["①"]),
                    ("SC 가치→③ (5개)", ["③", "수익성", "이익의질", "저변동성", "애널리스트"])]:
        w, _ = P.노출목표_비중(df.assign(종합=P.종합점수(df, 테)), "종합")
        결과[이름] = P.수익_회전(w, df)
        로그(f"  3층 {이름} 완료")
    층 = []
    기준 = P.비용차감(결과["SC 5개 (기존)"])
    for 이름, r in 결과.items():
        순 = P.비용차감(r)
        차 = (순 - 기준).dropna()
        층.append({"포트폴리오": 이름, "비용전_샤프": r["수익_%"].mean() / r["수익_%"].std() * np.sqrt(12),
                  "비용후_샤프": 순.mean() / 순.std() * np.sqrt(12), "월회전율": r["회전율"].mean(),
                  "기준 대비 비용후 차이_월%": 차.mean(), "차이_t": 뉴이웨스트_t(차) if 차.abs().sum() > 0 else np.nan})
    층 = pd.DataFrame(층)
    층.round(3).to_csv(os.path.join(출력, "3층.csv"), index=False, encoding="utf-8-sig")
    로그("\n===== 3층 (IS, SC 통제판, 10편 비용)"); 로그(층.round(3).to_string(index=False))
