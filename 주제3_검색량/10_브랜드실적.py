# 10. 주제 3 변형 B: 분기 브랜드 검색 증가(전년 같은 분기 대비) → 그 분기 매출 서프라이즈
# 규칙: 아이디어 리서치/주제2_3_규칙고정.md "변형 B"
# 실행: python 10_브랜드실적.py  (IS 2017Q1~2022Q4)  /  python 10_브랜드실적.py OOS (2023Q1~2026Q2, IS 판정 뒤 한 번)
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, str(루트 / "공통"))
from 한국_공통 import 뉴이웨스트_t, 표_불러오기

sys.stdout.reconfigure(encoding="utf-8")
구간 = "OOS" if "OOS" in sys.argv[1:] else "IS"
시작분기, 끝분기 = (pd.Period("2017Q1"), pd.Period("2022Q4")) if 구간 == "IS" else (pd.Period("2023Q1"), pd.Period("2026Q2"))
폴더_검색원자료 = str(검색원자료)
출력 = rf"{루트}\주제3_검색량\결과\변형B\{구간}"
os.makedirs(출력, exist_ok=True)
최소 = 10

연결 = pd.read_csv(os.path.join(폴더_검색원자료, "universe_keywords_final.csv"), dtype=str).fillna("")
연결 = 연결[연결["group_type"].isin(["corp", "brand"])].copy()
연결["종목코드"] = "A" + 연결["code"].str.zfill(6)
연결.loc[연결["valid_from"] == "", "valid_from"] = "2016-01-01"
svi = pd.read_csv(rf"{루트}\데이터\검색량\svi_panel.csv", encoding="utf-8-sig", parse_dates=["date"]).set_index("date")

# 분기 평균 → 전년 같은 분기 대비 로그 변화 (valid_from 이전 날은 지움 → 그 분기 값 없음)
for _, r in 연결.iterrows():
    if r["group_id"] in svi:
        svi.loc[svi.index < pd.Timestamp(r["valid_from"]), r["group_id"]] = np.nan
분기평균 = svi.groupby(svi.index.to_period("Q")).mean()
분기수 = svi.groupby(svi.index.to_period("Q")).count()
분기평균[분기수 < 60] = np.nan                  # 분기 중 60일 이상 값이 있어야
신호 = np.log1p(분기평균) - np.log1p(분기평균.shift(4))
s = 신호.stack().rename("검색증가").reset_index()
s.columns = ["분기", "group_id", "검색증가"]
s = s.merge(연결[["group_id", "종목코드", "group_type"]], on="group_id")

# 시점별 구성 (분기 말 기준 직전 6월 결정일)
pit = pd.read_csv(os.path.join(폴더_검색원자료, "data", "universe_pit.csv"), dtype=str)
pit["종목코드"] = "A" + pit["code"].str.zfill(6)
pit["결정일"] = pd.to_datetime(pit["decision_date"])
결정일들 = sorted(pit["결정일"].unique())
구성 = {k: set(g["종목코드"]) for k, g in pit.groupby("결정일")}
def 그때구성(분기):
    앞선 = [k for k in 결정일들 if k <= 분기.end_time]
    return 구성[앞선[-1] if 앞선 else 결정일들[0]]
s = s[[c in 그때구성(q) for c, q in zip(s["종목코드"], s["분기"])]]

# 분기 서프라이즈 (12월 결산)
q = 표_불러오기("분기실적", ["종목코드", "회계연도", "분기", "결산월_현재", "매출액_서프라이즈_%", "영업이익_서프라이즈_%"])
q = q[q["결산월_현재"] == 12].copy()
q["분기"] = [pd.Period(f"{int(y)}Q{p[0]}") for y, p in zip(q["회계연도"], q["분기"])]
d = s.merge(q[["종목코드", "분기", "매출액_서프라이즈_%", "영업이익_서프라이즈_%"]], on=["종목코드", "분기"])
d = d[(d["분기"] >= 시작분기) & (d["분기"] <= 끝분기)]
for c in ["매출액_서프라이즈_%", "영업이익_서프라이즈_%"]:
    lo, hi = d[c].quantile([0.01, 0.99])
    d[c] = d[c].clip(lo, hi)


def 순위z(x):
    r = x.rank()
    return (r - r.mean()) / r.std()


표 = []
for 채널, 이름 in [("brand", "브랜드"), ("corp", "기업명")]:
    for y in ["매출액_서프라이즈_%", "영업이익_서프라이즈_%"]:
        x = d[d["group_type"] == 채널].dropna(subset=["검색증가", y])
        기울기 = {}
        for 분기, g in x.groupby("분기"):
            if len(g) < 최소:
                continue
            기울기[분기] = float(np.polyfit(순위z(g["검색증가"]), 순위z(g[y]), 1)[0])
        k = pd.Series(기울기).sort_index()
        표.append({"채널": 이름, "결과변수": y.replace("_서프라이즈_%", " 서프라이즈"), "평균기울기": k.mean(),
                  "NW_t": 뉴이웨스트_t(k.values), "양수분기": int((k > 0).sum()), "분기수": len(k),
                  "분기당평균종목": x.groupby("분기").size().mean()})
표 = pd.DataFrame(표)
표.round(3).to_csv(os.path.join(출력, "브랜드검색_실적.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 200)
print(f"[{구간}] {시작분기} ~ {끝분기}")
print(표.round(3).to_string(index=False))
