# 35. 경쟁사 대비 가치 분해 (설명용 분석, 새 가설 아님. 검증 기간은 이미 열었던 결과를 쪼개 보는 것)
# 질문: 좋아진 게 어디서 왔는지 쪼개 보기
#  1번: 경쟁사 대비 가치 = 내 가치 − 이웃 가치 → 두 조각을 회귀에 함께 넣어 각각의 계수
#  2번: 업종 사이 vs 업종 안 vs 텍스트 이웃
#       (가) 신호별 롱숏(상위 30% − 하위 30%, √시가총액 가중) 성과
#       (나) 업종 더미 없는 회귀 / (다) 업종 대비 가치 vs 경쟁사 대비 가치 맞대결 / (라) 상관·업종 설명력
# 신호·표본·통제는 14_저회전후보.py와 같음 (이웃 = 기술이웃.csv, 최근 15개월 안 보고서 기준 텍스트 이웃)
# 결과: 주제2_텍스트이웃/결과/저회전후보/분해/
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import 분석대상, 시장안_순위z, 시장안_z, 연월_이동, 연월_정수, 뉴이웨스트_t, 표_불러오기, 시가총액, 시장, 최소종목수

sys.stdout.reconfigure(encoding="utf-8")
점수시작, 점수끝, IS끝 = "2001-06", "2026-08", "2015-11"     # 신호 월 기준: IS 2001-06~2015-11, OOS 2015-12~2026-08 (14번과 같음)
수익률 = "수정주가수익률_배당포함_상폐반영_%"
업종 = "업종_FnGuide"
출력 = rf"{루트}\주제2_텍스트이웃\결과\저회전후보\분해"
os.makedirs(출력, exist_ok=True)


def 로그(*a):
    print(*a, flush=True)


# ───────── 재료: 이웃 가치 평균 (14번과 같은 방식) ─────────
이웃 = pd.read_csv(rf"{루트}\데이터\신호\기술이웃.csv", dtype={"회계연도": str})
보고 = 이웃[["종목코드", "회계연도", "접수월"]].drop_duplicates()
보고["_t"] = 연월_정수(보고["접수월"])
테마 = 표_불러오기("노출_테마", ["연월", "종목코드", "가치"])
가치표 = 테마.set_index(["연월", "종목코드"])["가치"]

신호줄 = []
for m in sorted(테마["연월"].unique()):
    if not (점수시작 <= m <= 점수끝):
        continue
    t = 연월_정수([m])[0]
    쓸 = 보고[(보고["_t"] <= t) & (보고["_t"] > t - 15)].sort_values("_t").drop_duplicates("종목코드", keep="last")
    e = 이웃.merge(쓸[["종목코드", "회계연도"]], on=["종목코드", "회계연도"])
    가 = 가치표.xs(m, level="연월")
    e = e.assign(값=e["이웃코드"].map(가)).dropna(subset=["값"])
    합 = e.assign(곱=e["유사도"] * e["값"]).groupby("종목코드").agg(곱=("곱", "sum"), 유사도=("유사도", "sum"), 수=("값", "size"))
    합 = 합[합["수"] >= 2]
    신호줄.append(pd.DataFrame({"연월": m, "종목코드": 합.index.values, "이웃가치평균": (합["곱"] / 합["유사도"]).values}))
신호 = pd.concat(신호줄, ignore_index=True)
로그(f"이웃 가치 {len(신호):,}줄, {신호['연월'].min()} ~ {신호['연월'].max()}")

# ───────── 회귀 표 (14번과 같음) ─────────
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
p["코스닥"] = (p[시장] == "KQ").astype(float); p["가중치"] = np.sqrt(p[시가총액])

# 업종 평균 가치: 그 달 분석 대상 전체(가치 있는 종목)의 FnGuide 업종 단순 평균
p["업종평균가치"] = p.groupby(["연월", 업종])["가치"].transform("mean")
p["업종대비가치"] = p["가치"] - p["업종평균가치"]
p["이웃대비가치"] = p["가치"] - p["이웃가치평균"]
p = p.dropna(subset=["다음달수익률"])
# 같은 표본: 경쟁사 대비 가치가 있는 종목만 (14번의 기존가치z와 같은 규칙)
표본 = p["이웃대비가치"].notna() & p[업종].notna()
s = p[표본].copy()
for 원, z in [("가치", "내가치z"), ("이웃가치평균", "이웃가치z"), ("이웃대비가치", "경쟁사대비z"),
              ("업종평균가치", "업종평균z"), ("업종대비가치", "업종대비z")]:
    s[z] = 시장안_순위z(s, 원)
통제 = ["사이즈", "베타", "반전z", "모멘텀z"]
s["구간"] = np.where(s["연월"] <= IS끝, "IS", "OOS")
로그(f"표본 {len(s):,}줄, {s['연월'].nunique()}개월")


def 월별b(d, 노출, 업종더미=True):
    d = d.dropna(subset=[*노출, *통제, 업종, "가중치"])
    b = {}
    for m, g in d.groupby("연월"):
        if len(g) < 최소종목수:
            continue
        c = 통제 + (["코스닥"] if g[시장].nunique() > 1 else [])
        if 업종더미:
            앞 = pd.get_dummies(g[업종], dtype=float).values
        else:
            앞 = np.ones((len(g), 1))
        X = np.column_stack([앞, g[노출].values, g[c].values])
        XtW = X.T * g["가중치"].values
        H = np.linalg.lstsq(XtW @ X, XtW, rcond=None)[0]
        b[m] = H[앞.shape[1]:앞.shape[1] + len(노출)] @ g["다음달수익률"].values
    return pd.DataFrame.from_dict(b, orient="index", columns=노출).sort_index()


def 회귀표(이름, 노출, 업종더미=True):
    줄 = []
    for 구간, d in s.groupby("구간"):
        b = 월별b(d, 노출, 업종더미)
        for 열 in 노출:
            줄.append({"분석": 이름, "구간": 구간, "업종더미": "있음" if 업종더미 else "없음", "변수": 열,
                      "b_월%": b[열].mean(), "NW_t": 뉴이웨스트_t(b[열]), "개월": b[열].notna().sum()})
    return 줄


# ───────── 1번: 두 조각 ─────────
표1 = []
표1 += 회귀표("재현: 경쟁사 대비 가치 단독", ["경쟁사대비z"])
표1 += 회귀표("재현: 기존 가치 단독", ["내가치z"])
표1 += 회귀표("두 조각 함께", ["내가치z", "이웃가치z"])
표1 += 회귀표("이웃 가치 단독", ["이웃가치z"])
표1 = pd.DataFrame(표1)
표1.round(3).to_csv(os.path.join(출력, "1_두조각_FM.csv"), index=False, encoding="utf-8-sig")
로그("\n===== 1번: 두 조각 (업종 더미·통제 포함, √시총 가중)"); 로그(표1.round(3).to_string(index=False))

# ───────── 2번 (나)(다): 업종 더미 없는 회귀, 맞대결 ─────────
표2 = []
for 열 in ["업종평균z", "내가치z", "업종대비z", "경쟁사대비z"]:
    표2 += 회귀표("단독 (업종 더미 없음)", [열], 업종더미=False)
표2 += 회귀표("단독 (업종 더미 있음)", ["업종대비z"])
표2 += 회귀표("맞대결 (업종 더미 있음)", ["업종대비z", "경쟁사대비z"])
표2 += 회귀표("맞대결 (업종 더미 없음)", ["업종대비z", "경쟁사대비z"], 업종더미=False)
표2 = pd.DataFrame(표2)
표2.round(3).to_csv(os.path.join(출력, "2_업종사이안_FM.csv"), index=False, encoding="utf-8-sig")
로그("\n===== 2번 (나)(다): 업종 사이 vs 업종 안 vs 텍스트 이웃 회귀"); 로그(표2.round(3).to_string(index=False))


# ───────── 2번 (가): 롱숏 성과 ─────────
def 롱숏(열):
    r = {}
    for m, g in s.dropna(subset=[열]).groupby("연월"):
        if len(g) < 최소종목수:
            continue
        lo, hi = g[열].quantile([0.3, 0.7])
        위, 아래 = g[g[열] >= hi], g[g[열] <= lo]
        r[m] = (np.average(위["다음달수익률"], weights=위["가중치"])
                - np.average(아래["다음달수익률"], weights=아래["가중치"]))
    return pd.Series(r).sort_index()


롱숏들 = {열: 롱숏(열) for 열 in ["업종평균z", "내가치z", "업종대비z", "경쟁사대비z"]}
표3 = []
for 열, r in 롱숏들.items():
    for 구간, 끝 in [("IS", r.index <= IS끝), ("OOS", r.index > IS끝)]:
        x = r[끝]
        누적 = (1 + x / 100).cumprod()
        표3.append({"신호": 열, "구간": 구간, "월평균%": x.mean(), "NW_t": 뉴이웨스트_t(x),
                   "월변동성%": x.std(), "연샤프": x.mean() / x.std() * np.sqrt(12),
                   "최대낙폭%": ((누적 / 누적.cummax()) - 1).min() * 100,
                   "업종평균롱숏과상관": x.corr(롱숏들["업종평균z"][끝]), "개월": len(x)})
표3 = pd.DataFrame(표3)
표3.round(3).to_csv(os.path.join(출력, "2_롱숏성과.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(롱숏들).round(4).to_csv(os.path.join(출력, "2_롱숏_월별수익.csv"), encoding="utf-8-sig")
로그("\n===== 2번 (가): 롱숏 (상위 30% − 하위 30%, √시총 가중, 비용 전)"); 로그(표3.round(3).to_string(index=False))

# ───────── 2번 (라): 상관, 업종이 신호를 얼마나 설명하나 ─────────
표4 = []
for 구간, d in s.groupby("구간"):
    상관 = {}
    for a, b in [("업종대비z", "경쟁사대비z"), ("내가치z", "경쟁사대비z"), ("내가치z", "업종대비z"), ("내가치z", "이웃가치z")]:
        상관[f"상관_{a}~{b}"] = d.groupby("연월").apply(lambda g: g[a].corr(g[b], method="spearman")).mean()
    설명 = {}
    for 열 in ["내가치z", "업종대비z", "경쟁사대비z"]:
        def R2(g):
            g = g.dropna(subset=[열])
            X = pd.get_dummies(g[업종], dtype=float).values
            e = g[열].values - X @ np.linalg.lstsq(X, g[열].values, rcond=None)[0]
            return 1 - e.var() / g[열].var(ddof=0)
        설명[f"업종설명력R2_{열}"] = d.groupby("연월").apply(R2).mean()
    표4.append({"구간": 구간, **상관, **설명})
표4 = pd.DataFrame(표4)
표4.round(3).to_csv(os.path.join(출력, "2_상관_업종설명력.csv"), index=False, encoding="utf-8-sig")
로그("\n===== 2번 (라): 달마다 순위상관 평균, 업종 더미가 신호를 설명하는 비율(R²) 평균"); 로그(표4.round(3).T.to_string())
로그("\n저장:", 출력)
