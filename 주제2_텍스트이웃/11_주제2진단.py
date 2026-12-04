# 11. 주제 2 실행 가능성: 진단(D1 수명, D2 회전율, D3 유동성) → 규칙대로 구현 결정 → 비용 전후 백테스트
# 규칙: 아이디어 리서치/주제2_3_규칙고정.md "주제 2 실행 가능성 진단"
# 실행: python 11_주제2진단.py   (IS)   /   python 11_주제2진단.py OOS  (정한 구현 하나만, 한 번)
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import 분석대상, 시장안_z, 시장안_순위z, 연월_이동, 연월_정수, 뉴이웨스트_t, 표_불러오기, 시가총액, 시장, 최소종목수
from 한국_포트폴리오 import 수익_회전, 비용차감

sys.stdout.reconfigure(encoding="utf-8")
구간 = "OOS" if "OOS" in sys.argv[1:] else "IS"
점수시작, 점수끝, 수익끝 = ("2001-06", "2015-11", "2015-12") if 구간 == "IS" else ("2015-12", "2026-08", "2026-09")
수익률 = "수정주가수익률_배당포함_상폐반영_%"
업종 = "업종_FnGuide"
출력 = rf"{루트}\주제2_텍스트이웃\결과\진단\{구간}"
os.makedirs(출력, exist_ok=True)
결정경로 = rf"{루트}\주제2_텍스트이웃\결과\진단\IS\구현결정.csv"


def 로그(*a):
    print(*a, flush=True)


# ───────── 신호 (07과 같음) ─────────
이웃 = pd.read_csv(rf"{루트}\데이터\신호\기술이웃.csv", dtype={"회계연도": str})
패널 = 표_불러오기("월별패널", ["연월", "종목코드", "종목명", 시장, "거래정지구분", "관리감리구분", 시가총액,
                         "종가_수정안됨_원", 업종, "베타_52주_일간", 수익률, "거래대금_월합계_원"])
월수익 = 패널.pivot_table(index="연월", columns="종목코드", values=수익률)
업종표 = 패널.set_index(["연월", "종목코드"])[업종]
보고 = 이웃[["종목코드", "회계연도", "접수월"]].drop_duplicates()
보고["_t"] = 연월_정수(보고["접수월"])
줄 = []
for m in sorted(x for x in 월수익.index if 점수시작 <= x <= 점수끝):
    t = 연월_정수([m])[0]
    쓸 = 보고[(보고["_t"] <= t) & (보고["_t"] > t - 15)].sort_values("_t").drop_duplicates("종목코드", keep="last")
    e = 이웃.merge(쓸[["종목코드", "회계연도"]], on=["종목코드", "회계연도"])
    e = e.assign(이웃수익=e["이웃코드"].map(월수익.loc[m])).dropna(subset=["이웃수익"])
    합 = e.assign(곱=e["유사도"] * e["이웃수익"]).groupby("종목코드")[["곱", "유사도"]].sum()
    줄.append(pd.DataFrame({"연월": m, "종목코드": 합.index.values, "신호원값": (합["곱"] / 합["유사도"]).values}))
신호 = pd.concat(줄)

p = 패널[(패널["연월"] >= 점수시작) & (패널["연월"] <= 점수끝)].copy()
p = p[분석대상(p)].copy()
앞수익 = {}
for k in range(1, 7):
    x = 패널[["연월", "종목코드", 수익률]].dropna().copy()
    x["연월"] = 연월_이동(x["연월"], -k)
    x = x[연월_이동(x["연월"], k) <= 수익끝]
    p = p.merge(x.rename(columns={수익률: f"수익{k}"}), on=["연월", "종목코드"], how="left")
p["다음달수익률"] = p["수익1"]
로그수익 = np.log1p(월수익 / 100)
모멘텀 = np.expm1(로그수익.shift(1).rolling(11, min_periods=9).sum()) * 100
자기1 = 월수익.stack().rename("자기1개월").reset_index()
모12 = 모멘텀.stack().rename("자기모멘텀").reset_index()
p = p.merge(자기1, on=["연월", "종목코드"], how="left").merge(모12, on=["연월", "종목코드"], how="left")
p["_값"] = np.log(p[시가총액]); p["사이즈"] = 시장안_z(p, "_값")
p["_값"] = p["베타_52주_일간"]; p["베타"] = 시장안_z(p, "_값")
p["반전z"] = 시장안_z(p, "자기1개월"); p["모멘텀z"] = 시장안_z(p, "자기모멘텀")
p["_값"] = np.log(p["거래대금_월합계_원"].clip(lower=1)); p["유동성z"] = 시장안_z(p, "_값")
p["코스닥"] = (p[시장] == "KQ").astype(float); p["가중치"] = np.sqrt(p[시가총액])
df = p.merge(신호, on=["연월", "종목코드"], how="inner")
df["신호z"] = 시장안_순위z(df, "신호원값")
df["신호x유동성"] = df["신호z"] * df["유동성z"]
df["유동성상위"] = df.groupby("연월")["거래대금_월합계_원"].transform(lambda s: s >= s.median())
통제 = ["사이즈", "베타", "반전z", "모멘텀z"]


def 순수b(d, 노출, 통제, y="다음달수익률"):
    d = d.dropna(subset=[*노출, *통제, 업종, "가중치", y])
    b = {}
    for m, g in d.groupby("연월"):
        if len(g) < 최소종목수:
            continue
        더미 = pd.get_dummies(g[업종], dtype=float).values
        c = 통제 + (["코스닥"] if g[시장].nunique() > 1 else [])
        X = np.column_stack([더미, g[노출].values, g[c].values])
        XtW = X.T * g["가중치"].values
        H = np.linalg.lstsq(XtW @ X, XtW, rcond=None)[0]
        b[m] = H[더미.shape[1]:더미.shape[1] + len(노출)] @ g[y].values
    return pd.DataFrame.from_dict(b, orient="index", columns=노출)


def nwt(x, 시차=None):
    x = pd.Series(x).dropna()
    return 뉴이웨스트_t(x, 시차)


# ───────── 진단 (IS에서만) ─────────
if 구간 == "IS":
    D1 = []
    for k in range(1, 7):
        b = 순수b(df, ["신호z"], 통제, y=f"수익{k}")["신호z"]
        D1.append({"k개월뒤": k, "b_월%": b.mean(), "NW_t": nwt(b), "개월": len(b)})
    D1 = pd.DataFrame(D1)
    자기상관 = []
    for m, g in df.groupby("연월"):
        다음 = df[df["연월"] == 연월_이동([m], 1)[0]].set_index("종목코드")["신호원값"]
        공통 = g.set_index("종목코드")["신호원값"].reindex(다음.index).dropna()
        if len(공통) >= 최소종목수:
            자기상관.append(공통.rank().corr(다음.reindex(공통.index).rank()))
    D3a = 순수b(df, ["신호z", "유동성z", "신호x유동성"], 통제)
    D3b = 순수b(df[df["유동성상위"]], ["신호z"], 통제)["신호z"]
    D3 = pd.DataFrame([{"검정": "교차항 신호×유동성", "b_월%": D3a["신호x유동성"].mean(), "NW_t": nwt(D3a["신호x유동성"])},
                       {"검정": "신호 (교차항 회귀 안)", "b_월%": D3a["신호z"].mean(), "NW_t": nwt(D3a["신호z"])},
                       {"검정": "거래대금 상위 50%만", "b_월%": D3b.mean(), "NW_t": nwt(D3b)}])
    버퍼 = bool(D1.loc[D1["k개월뒤"] == 2, "b_월%"].iloc[0] > 0 and D1.loc[D1["k개월뒤"] == 2, "NW_t"].iloc[0] >= 1.5)
    상위만 = bool(D3.loc[2, "NW_t"] >= 2.0)
    pd.DataFrame([{"버퍼": 버퍼, "유동성상위50만": 상위만}]).to_csv(결정경로, index=False, encoding="utf-8-sig")
    D1.round(3).to_csv(os.path.join(출력, "D1_수명.csv"), index=False, encoding="utf-8-sig")
    D3.round(3).to_csv(os.path.join(출력, "D3_유동성.csv"), index=False, encoding="utf-8-sig")
    로그("===== D1 수명 (점수 월 신호 → k개월 뒤 수익률, 순수 FM)"); 로그(D1.round(3).to_string(index=False))
    로그(f"\n===== D2 신호의 달 간 순위 상관 평균: {np.mean(자기상관):.3f}")
    로그("\n===== D3 유동성"); 로그(D3.round(3).to_string(index=False))
    로그(f"\n▶ 구현 결정 (규칙대로): 버퍼 = {버퍼}, 거래대금 상위 50%만 = {상위만}")
else:
    결정 = pd.read_csv(결정경로).iloc[0]
    버퍼, 상위만 = bool(결정["버퍼"]), bool(결정["유동성상위50만"])
    로그(f"[OOS] IS에서 정한 구현: 버퍼 = {버퍼}, 거래대금 상위 50%만 = {상위만}")


# ───────── 백테스트: 시가총액가중 롱숏(롱 +1, 숏 −1) ─────────
def 비중만들기(d, 버퍼사용, 진입=0.2, 청산=0.4):
    줄, 롱, 숏 = [], set(), set()
    월들 = d["연월"].unique()
    전체월 = 연월_이동([min(월들)] * (연월_정수([max(월들)])[0] - 연월_정수([min(월들)])[0] + 1),
                    list(range(연월_정수([max(월들)])[0] - 연월_정수([min(월들)])[0] + 1)))
    묶음 = dict(tuple(d.groupby("연월")))
    시총전 = None
    for m in 전체월:
        g = 묶음.get(m, d.iloc[:0]).dropna(subset=["신호원값", 시가총액])
        if len(g) < 최소종목수:  # 신호가 모자란 달: 전달 포지션 유지 (비용 함수가 연속 월을 요구)
            if 시총전 is not None:
                for 묶, 부호 in [(롱, 1.0), (숏, -1.0)]:
                    w = 시총전.reindex(sorted(묶)).dropna()
                    for c, v in (w / w.sum()).items():
                        줄.append((m, c, 부호 * v))
            continue
        순위 = g["신호원값"].rank(pct=True)
        코드 = g["종목코드"].values
        if 버퍼사용:
            남은롱 = {c for c, r in zip(코드, 순위) if c in 롱 and r >= 1 - 청산}
            남은숏 = {c for c, r in zip(코드, 순위) if c in 숏 and r <= 청산}
            롱 = 남은롱 | {c for c, r in zip(코드, 순위) if r >= 1 - 진입}
            숏 = 남은숏 | {c for c, r in zip(코드, 순위) if r <= 진입}
        else:
            롱 = {c for c, r in zip(코드, 순위) if r >= 1 - 진입}
            숏 = {c for c, r in zip(코드, 순위) if r <= 진입}
        시총 = g.set_index("종목코드")[시가총액]
        시총전 = 시총
        for 묶, 부호 in [(롱, 1.0), (숏, -1.0)]:
            w = 시총.reindex(sorted(묶)).dropna()
            for c, v in (w / w.sum()).items():
                줄.append((m, c, 부호 * v))
    return pd.DataFrame(줄, columns=["연월", "종목코드", "비중"])


def 성적(r, 이름):
    총 = r["수익_%"]; 순 = 비용차감(r)
    return {"버전": 이름, "비용전_월%": 총.mean(), "비용전_t": nwt(총), "비용후_월%": 순.mean(), "비용후_t": nwt(순),
            "비용후_샤프": 순.mean() / 순.std() * np.sqrt(12), "월회전율": r["회전율"].mean(), "개월": len(r)}


표, 월별 = [], []
버전들 = [("V1 기준선 (버퍼 없음, 전 종목)", False, False), (f"정한 구현 (버퍼={버퍼}, 상위50%만={상위만})", 버퍼, 상위만)]
for 이름, b, 상 in 버전들:
    d = df[df["유동성상위"]] if 상 else df
    r = 수익_회전(비중만들기(d, b), df)
    표.append(성적(r, 이름))
    월별.append(r.assign(버전=이름, **{"비용후_%": 비용차감(r)}))   # 누적수익 그림용 (계산은 위와 같음)
pd.concat(월별).reset_index().to_csv(os.path.join(출력, "월별수익.csv"), index=False, encoding="utf-8-sig")
표 = pd.DataFrame(표)
표.round(3).to_csv(os.path.join(출력, "백테스트_비용전후.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 220)
로그(f"\n===== 백테스트 ({구간}, 시가총액가중 롱숏, 10편 비용)"); 로그(표.round(3).to_string(index=False))
