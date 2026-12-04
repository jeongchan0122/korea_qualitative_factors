# 18. 롱온리 검정: A) ③·기존 가치 벤치마크 기울이기(k = 0.5, 6편와 같음)  B) 주제 2 상위 20% 롱온리(기본·정한 구현)
# 규칙: 아이디어 리서치/주제2_3_규칙고정.md "롱온리 검정"
# 실행: python 18_롱온리.py (IS)  /  python 18_롱온리.py OOS (판정 뒤 한 번)
# 미래 정보 방지: 다음 달 수익률이 없는 종목을 미리 빼지 않음 (수익 없으면 0, 10편 수익_회전과 같음)
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import 분석대상, 시장안_순위z, 연월_이동, 연월_정수, 뉴이웨스트_t, 표_불러오기, 시가총액, 시장, 최소종목수
import 한국_포트폴리오 as P

sys.stdout.reconfigure(encoding="utf-8")
구간 = "OOS" if "OOS" in sys.argv[1:] else "IS"
시작, 끝 = ("2001-06", "2015-11") if 구간 == "IS" else ("2015-12", "2026-08")
수익률 = "수정주가수익률_배당포함_상폐반영_%"
출력 = rf"{루트}\주제2_텍스트이웃\결과\롱온리\{구간}"
os.makedirs(출력, exist_ok=True)
k = 0.5


def 로그(*a):
    print(*a, flush=True)


# ───────── 신호 (텍스트 이웃) ─────────
이웃 = pd.read_csv(rf"{루트}\데이터\신호\기술이웃.csv", dtype={"회계연도": str})
보고 = 이웃[["종목코드", "회계연도", "접수월"]].drop_duplicates()
보고["_t"] = 연월_정수(보고["접수월"])
테마 = 표_불러오기("노출_테마", ["연월", "종목코드", "가치"])
가치표 = 테마.set_index(["연월", "종목코드"])["가치"]
패널 = 표_불러오기("월별패널", ["연월", "종목코드", "종목명", 시장, "거래정지구분", "관리감리구분", 시가총액,
                         "종가_수정안됨_원", 수익률, "거래대금_월합계_원"])
월수익 = 패널.pivot_table(index="연월", columns="종목코드", values=수익률)
줄 = []
for m in sorted(x for x in 월수익.index if 시작 <= x <= 끝):
    t = 연월_정수([m])[0]
    쓸 = 보고[(보고["_t"] <= t) & (보고["_t"] > t - 15)].sort_values("_t").drop_duplicates("종목코드", keep="last")
    e = 이웃.merge(쓸[["종목코드", "회계연도"]], on=["종목코드", "회계연도"])
    가 = 가치표.xs(m, level="연월") if m in 가치표.index.get_level_values(0) else pd.Series(dtype=float)
    e = e.assign(수=e["이웃코드"].map(월수익.loc[m]), 가=e["이웃코드"].map(가))
    a = e.dropna(subset=["수"]); a = a.assign(곱=a["유사도"] * a["수"]).groupby("종목코드")[["곱", "유사도"]].sum()
    b = e.dropna(subset=["가"]); b = b.assign(곱=b["유사도"] * b["가"]).groupby("종목코드").agg(곱=("곱", "sum"), 유사도=("유사도", "sum"), n=("가", "size"))
    b = b[b["n"] >= 2]
    d = pd.DataFrame({"종목코드": sorted(set(a.index) | set(b.index))}); d["연월"] = m
    d["이웃수익"] = d["종목코드"].map(a["곱"] / a["유사도"]); d["이웃가치평균"] = d["종목코드"].map(b["곱"] / b["유사도"])
    줄.append(d)
신호 = pd.concat(줄, ignore_index=True)

p = 패널[(패널["연월"] >= 시작) & (패널["연월"] <= 끝)].copy()
p = p[분석대상(p)].copy()
다음 = 패널[["연월", "종목코드", 수익률]].dropna().copy(); 다음["연월"] = 연월_이동(다음["연월"], -1)
p = p.merge(다음.rename(columns={수익률: "다음달수익률"}), on=["연월", "종목코드"], how="left")
p = p.merge(테마, on=["연월", "종목코드"], how="left").merge(신호, on=["연월", "종목코드"], how="left")
p["이웃대비가치"] = p["가치"] - p["이웃가치평균"]
p["③z"] = 시장안_순위z(p, "이웃대비가치")
p["기존가치z"] = 시장안_순위z(p.assign(_v=p["가치"].where(p["이웃대비가치"].notna())), "_v")
p["유동성상위"] = p.groupby("연월")["거래대금_월합계_원"].transform(lambda s: s >= s.median())
로그(f"[{구간}] 분석 표 {len(p):,}줄, 점수 월 {p['연월'].nunique()}개")


# ───────── 비중 ─────────
def 벤치마크():
    d = p.dropna(subset=[시가총액])
    return d.assign(비중=d[시가총액] / d.groupby("연월")[시가총액].transform("sum"))[["연월", "종목코드", "비중"]]


def 기울이기(열):
    d = p.dropna(subset=[시가총액]).copy()
    z = d[열].fillna(0.0)
    d["_w"] = d[시가총액] * np.maximum(0, 1 + k * z)
    d["비중"] = d["_w"] / d.groupby("연월")["_w"].transform("sum")
    return d[["연월", "종목코드", "비중"]]


def 상위롱(버퍼, 상위만, 진입=0.2, 청산=0.4):
    줄, 롱, 전 = [], set(), None
    월들 = sorted(p["연월"].unique()); n = 연월_정수([월들[-1]])[0] - 연월_정수([월들[0]])[0] + 1
    묶 = dict(tuple(p.groupby("연월")))
    for m in 연월_이동([월들[0]] * n, list(range(n))):
        g = 묶.get(m, p.iloc[:0])
        if 상위만:
            g = g[g["유동성상위"]]
        g = g.dropna(subset=["이웃수익", 시가총액])
        if len(g) >= 최소종목수:
            r = g.set_index("종목코드")["이웃수익"].rank(pct=True)
            if 버퍼:
                롱 = {c for c in 롱 if r.get(c, 0) >= 1 - 청산} | set(r[r >= 1 - 진입].index)
            else:
                롱 = set(r[r >= 1 - 진입].index)
            전 = g.set_index("종목코드")[시가총액]
        if 전 is None:
            continue
        w = 전.reindex(sorted(롱)).dropna()
        for c, v in (w / w.sum()).items():
            줄.append((m, c, v))
    return pd.DataFrame(줄, columns=["연월", "종목코드", "비중"])


def 성적(r, rb, 이름):
    순 = P.비용차감(r) - P.비용차감(rb)
    총 = r["수익_%"] - rb["수익_%"]
    순 = 순.dropna(); 총 = 총.dropna()
    부 = (1 + 순 / 100).cumprod()
    return {"전략": 이름, "연초과_비용전_%": 총.mean() * 12, "연초과_비용후_%": 순.mean() * 12,
            "추적오차_%": 순.std() * np.sqrt(12), "정보비율": 순.mean() / 순.std() * np.sqrt(12),
            "초과_NW_t": 뉴이웨스트_t(순), "월회전율": r["회전율"].mean(), "초과누적_MDD_%": (부 / 부.cummax() - 1).min() * 100,
            "개월": len(순)}


rb = P.수익_회전(벤치마크(), p)
표 = [성적(P.수익_회전(기울이기("③z"), p), rb, "A ③ 이웃 대비 가치 기울이기"),
     성적(P.수익_회전(기울이기("기존가치z"), p), rb, "A (비교) 기존 가치 기울이기"),
     성적(P.수익_회전(상위롱(False, False), p), rb, "B 주제 2 상위 20% (기본)"),
     성적(P.수익_회전(상위롱(True, True), p), rb, "B 주제 2 버퍼 + 유동성 상위 50%")]
표 = pd.DataFrame(표)
표.round(3).to_csv(os.path.join(출력, "롱온리.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 230)
로그(f"\n===== 롱온리 ({구간}, 벤치마크 = 분석대상 시가총액가중, 10편 비용)"); 로그(표.round(3).to_string(index=False))
