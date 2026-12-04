# 12. 주제 2 비교 기준 3층: 10편 SC 통제판(5개 테마) vs 주제 2 신호를 6번째 테마로 1/6씩 섞은 것, 비용 전후
# 규칙: 아이디어 리서치/주제2_3_규칙고정.md "주제 2 비교 기준 3층"
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import 시장안_순위z, 연월_정수, 뉴이웨스트_t, 표_불러오기, 시가총액, 시장
import 한국_포트폴리오 as P

sys.stdout.reconfigure(encoding="utf-8")
점수시작, 점수끝 = "2001-06", "2015-11"
수익률 = "수정주가수익률_배당포함_상폐반영_%"
출력 = rf"{루트}\주제2_텍스트이웃\결과\3층"
os.makedirs(출력, exist_ok=True)
테마5 = ["가치", "수익성", "이익의질", "저변동성", "애널리스트"]


def 로그(*a):
    print(*a, flush=True)


# 주제 2 신호 (07·11과 같음)
이웃 = pd.read_csv(rf"{루트}\데이터\신호\기술이웃.csv", dtype={"회계연도": str})
패널 = 표_불러오기("월별패널", ["연월", "종목코드", 수익률])
월수익 = 패널.pivot_table(index="연월", columns="종목코드", values=수익률)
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
로그(f"주제 2 신호: {len(신호):,}줄")

# 10편 기본자료 + 주제 2 신호 (10편와 같은 종목 범위, 시장 안 순위 z)
df = P.기본자료(테마5, 점수끝)
df = df[df["연월"] >= 점수시작].reset_index(drop=True)
df = df.merge(신호, on=["연월", "종목코드"], how="left")
df["텍스트이웃"] = 시장안_순위z(df, "신호원값")
로그(f"기본자료: {len(df):,}줄, 텍스트이웃 값 있는 비율 {df['텍스트이웃'].notna().mean():.1%}")

결과 = {}
for 이름, 테마 in [("SC_5개 (기존)", 테마5), ("SC_6개 (+텍스트이웃)", 테마5 + ["텍스트이웃"])]:
    d = df.assign(종합=P.종합점수(df, 테마))
    w, _ = P.노출목표_비중(d, "종합")
    r = P.수익_회전(w, df)
    결과[이름] = r
    로그(f"  {이름} 완료")


def 성적(r, 이름):
    총, 순 = r["수익_%"], P.비용차감(r)
    return {"포트폴리오": 이름, "비용전_월%": 총.mean(), "비용전_샤프": 총.mean() / 총.std() * np.sqrt(12),
            "비용후_월%": 순.mean(), "비용후_샤프": 순.mean() / 순.std() * np.sqrt(12), "비용후_NW_t": 뉴이웨스트_t(순.dropna()),
            "월회전율": r["회전율"].mean(), "개월": len(r)}


표 = pd.DataFrame([성적(r, k) for k, r in 결과.items()])
a, b = 결과["SC_5개 (기존)"], 결과["SC_6개 (+텍스트이웃)"]
차비용전 = (b["수익_%"] - a["수익_%"]).dropna()
차비용후 = (P.비용차감(b) - P.비용차감(a)).dropna()
차 = pd.DataFrame([{"비교": "6개 − 5개 (비용 전)", "월%": 차비용전.mean(), "NW_t": 뉴이웨스트_t(차비용전)},
                  {"비교": "6개 − 5개 (비용 후)", "월%": 차비용후.mean(), "NW_t": 뉴이웨스트_t(차비용후)}])
표.round(3).to_csv(os.path.join(출력, "3층_성과.csv"), index=False, encoding="utf-8-sig")
차.round(3).to_csv(os.path.join(출력, "3층_차이.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 220)
로그("\n===== 3층 (IS, SC 통제판, 10편 비용)"); 로그(표.round(3).to_string(index=False))
로그(""); 로그(차.round(3).to_string(index=False))
