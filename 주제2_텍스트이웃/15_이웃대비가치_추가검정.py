# 15. ③ 텍스트 이웃 대비 가치 추가 검정: 1층(FnGuide 3·4요인 알파, IS·OOS), 3층 OOS(SC 통제판 가치 → ③)
# 규칙: 아이디어 리서치/주제2_3_규칙고정.md "③ 추가 검정"
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import 분석대상, 시장안_순위z, 연월_이동, 연월_정수, 뉴이웨스트_t, 표_불러오기, 시가총액, 시장, 최소종목수
import 한국_포트폴리오 as P

sys.stdout.reconfigure(encoding="utf-8")
출력 = rf"{루트}\주제2_텍스트이웃\결과\저회전후보\추가검정" + ""
os.makedirs(출력, exist_ok=True)
수익률 = "수정주가수익률_배당포함_상폐반영_%"
구간들 = {"IS": ("2001-06", "2015-11"), "OOS": ("2015-12", "2026-08")}


def 로그(*a):
    print(*a, flush=True)


이웃 = pd.read_csv(rf"{루트}\데이터\신호\기술이웃.csv", dtype={"회계연도": str})
보고 = 이웃[["종목코드", "회계연도", "접수월"]].drop_duplicates()
보고["_t"] = 연월_정수(보고["접수월"])
테마 = 표_불러오기("노출_테마", ["연월", "종목코드", "가치"])
가치표 = 테마.set_index(["연월", "종목코드"])["가치"]


def 이웃대비가치(시작, 끝):
    줄 = []
    for m in sorted(테마["연월"].unique()):
        if not (시작 <= m <= 끝):
            continue
        t = 연월_정수([m])[0]
        쓸 = 보고[(보고["_t"] <= t) & (보고["_t"] > t - 15)].sort_values("_t").drop_duplicates("종목코드", keep="last")
        e = 이웃.merge(쓸[["종목코드", "회계연도"]], on=["종목코드", "회계연도"])
        e = e.assign(값=e["이웃코드"].map(가치표.xs(m, level="연월"))).dropna(subset=["값"])
        합 = e.assign(곱=e["유사도"] * e["값"]).groupby("종목코드").agg(곱=("곱", "sum"), 유사도=("유사도", "sum"), 수=("값", "size"))
        합 = 합[합["수"] >= 2]
        줄.append(pd.DataFrame({"연월": m, "종목코드": 합.index.values, "이웃가치평균": (합["곱"] / 합["유사도"]).values}))
    return pd.concat(줄, ignore_index=True)


패널 = 표_불러오기("월별패널", ["연월", "종목코드", "종목명", 시장, "거래정지구분", "관리감리구분", 시가총액, "종가_수정안됨_원", 수익률])
다음 = 패널[["연월", "종목코드", 수익률]].dropna().copy()
다음["연월"] = 연월_이동(다음["연월"], -1)
무위험 = 표_불러오기("시장시계열", ["연월", "무위험수익률_월_%"]).set_index("연월")["무위험수익률_월_%"]
팩 = 표_불러오기("FnGuide팩터지수", ["연월", "코드", "수익률_%"])
요인 = 팩[팩["코드"].isin(["3FM.2B3.SMB", "3FM.2B3.HML", "3FM.2M3.MOM"])].pivot(index="연월", columns="코드", values="수익률_%")
요인 = 요인.rename(columns={"3FM.2B3.SMB": "SMB", "3FM.2B3.HML": "HML", "3FM.2M3.MOM": "MOM"})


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
    return {"알파_월%": b[0], "알파_t": b[0] / se[0], "개월": T, **{f"{c}_베타": b[i + 1] for i, c in enumerate(X.columns)}}


def 롱숏(p, 열):
    줄, 전 = [], None
    월들 = sorted(p["연월"].unique())
    n = 연월_정수([월들[-1]])[0] - 연월_정수([월들[0]])[0] + 1
    묶 = dict(tuple(p.groupby("연월")))
    for m in 연월_이동([월들[0]] * n, list(range(n))):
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
    return P.수익_회전(pd.DataFrame(줄, columns=["연월", "종목코드", "비중"]), p)


층1, 층3 = [], []
for 구간, (시작, 끝) in 구간들.items():
    신호 = 이웃대비가치(시작, 끝)
    p = 패널[(패널["연월"] >= 시작) & (패널["연월"] <= 끝)].copy()
    p = p[분석대상(p)].merge(다음.rename(columns={수익률: "다음달수익률"}), on=["연월", "종목코드"], how="left")
    p = p.dropna(subset=["다음달수익률"]).merge(테마, on=["연월", "종목코드"], how="left").merge(신호, on=["연월", "종목코드"], how="left")
    p["이웃대비가치"] = p["가치"] - p["이웃가치평균"]
    p["③"] = 시장안_순위z(p, "이웃대비가치")
    p["기존가치"] = 시장안_순위z(p.assign(_v=p["가치"].where(p["이웃대비가치"].notna())), "_v")
    # 시장 초과수익률 (분석 대상 시총가중)
    시장r = p.groupby("연월").apply(lambda g: np.average(g["다음달수익률"], weights=g[시가총액]), include_groups=False)
    시장r.index = 연월_이동(시장r.index, 1)
    X = 요인.copy(); X["시장초과"] = 시장r - 무위험.reindex(시장r.index)
    for 열, 이름 in [("③", "③ 이웃 대비 가치"), ("기존가치", "(비교) 기존 가치")]:
        ls = 롱숏(p, 열)["수익_%"]
        for 모형, 열들 in [("3요인", ["시장초과", "SMB", "HML"]), ("4요인", ["시장초과", "SMB", "HML", "MOM"])]:
            층1.append({"구간": 구간, "신호": 이름, "모형": 모형, **다변량NW(ls, X[열들])})
    로그(f"[{구간}] 1층 완료")

    if 구간 == "OOS":
        테마5 = ["가치", "수익성", "이익의질", "저변동성", "애널리스트"]
        df = P.기본자료(테마5, 끝)
        df = df[df["연월"] >= 시작].reset_index(drop=True)
        df = df.merge(p[["연월", "종목코드", "이웃대비가치"]], on=["연월", "종목코드"], how="left")
        df["③"] = 시장안_순위z(df, "이웃대비가치")
        결과 = {}
        for 이름, 테 in [("SC 5개 (기존)", 테마5), ("SC 가치→③", ["③", "수익성", "이익의질", "저변동성", "애널리스트"])]:
            w, _ = P.노출목표_비중(df.assign(종합=P.종합점수(df, 테)), "종합")
            결과[이름] = P.수익_회전(w, df)
            로그(f"  3층 OOS {이름} 완료")
        기준 = P.비용차감(결과["SC 5개 (기존)"])
        for 이름, r in 결과.items():
            순 = P.비용차감(r); 차 = (순 - 기준).dropna()
            층3.append({"구간": 구간, "포트폴리오": 이름, "비용전_샤프": r["수익_%"].mean() / r["수익_%"].std() * np.sqrt(12),
                       "비용후_월%": 순.mean(), "비용후_샤프": 순.mean() / 순.std() * np.sqrt(12), "월회전율": r["회전율"].mean(),
                       "기준대비_비용후차이_월%": 차.mean(), "차이_t": 뉴이웨스트_t(차) if 차.abs().sum() > 0 else np.nan})

층1 = pd.DataFrame(층1); 층3 = pd.DataFrame(층3)
층1.round(3).to_csv(os.path.join(출력, "1층_3요인4요인.csv"), index=False, encoding="utf-8-sig")
층3.round(3).to_csv(os.path.join(출력, "3층_OOS.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 230)
로그("\n===== 1층: 시가총액가중 5분위 롱숏(비용 전)의 FnGuide 요인 대비 알파"); 로그(층1.round(3).to_string(index=False))
로그("\n===== 3층 OOS: SC 통제판 가치 → ③ (10편 비용)"); 로그(층3.round(3).to_string(index=False))
