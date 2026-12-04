# 02. DART 사업보고서 목록을 월별패널(DataGuide, 상폐 포함) 종목코드와 연결한다.
# 연결 1: DART 종목코드 → 'A' + 코드
# 연결 2: 종목코드가 비어 있으면 회사명(정규화)으로 맞춤
# 조건: 보고서 접수월에 그 종목이 월별패널에 있어야 함 (그때 상장돼 있었음)
# 결과: 데이터/목록/다운로드대상.csv, 연결률 출력
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys, re
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
목록폴더 = rf"{루트}\데이터\목록"
패널경로 = str(가공데이터 / "월별패널.parquet")

꼬리 = sys.argv[1] if len(sys.argv) > 1 else ""   # 최근 목록: _최근
목록 = pd.read_csv(os.path.join(목록폴더, f"사업보고서목록{꼬리}.csv"), dtype=str)
목록["접수월"] = 목록["접수일"].str[:4] + "-" + 목록["접수일"].str[4:6]
목록["회계연도"] = 목록["회계연도"].astype(float).astype(int).astype(str)  # 01번에서 '1999.0'으로 저장됨
목록["결산월"] = 목록["결산월"].astype(float).astype(int)
패널 = pd.read_parquet(패널경로, columns=["연월", "종목코드", "종목명", "시장구분"])


def 이름정리(s):
    s = str(s)
    s = re.sub(r"\(주\)|㈜|주식회사|\s", "", s)
    return s.upper()


# 종목코드-월 존재 표 (그 달에 상장돼 있었는지)
있던달 = set(zip(패널["종목코드"], 패널["연월"]))

# 연결 1: 종목코드
목록["종목코드"] = None
코드있음 = 목록["종목코드_다트"].notna() & (목록["종목코드_다트"].str.strip() != "")
목록.loc[코드있음, "종목코드"] = "A" + 목록.loc[코드있음, "종목코드_다트"].str.strip().str.zfill(6)
목록["연결방법"] = None
맞음 = [(c, m) in 있던달 for c, m in zip(목록["종목코드"], 목록["접수월"])]
목록.loc[맞음, "연결방법"] = "종목코드"

# 연결 2: 아직 안 맞은 것 → 이름 + 그 달 상장
이름표 = 패널.assign(이름=패널["종목명"].map(이름정리))[["연월", "이름", "종목코드"]].drop_duplicates()
이름월 = 이름표.groupby(["이름", "연월"])["종목코드"].agg(lambda x: list(set(x)))
남은 = 목록["연결방법"].isna()
for i in 목록.index[남은]:
    키 = (이름정리(목록.at[i, "회사명"]), 목록.at[i, "접수월"])
    if 키 in 이름월.index and len(이름월[키]) == 1:
        목록.at[i, "종목코드"] = 이름월[키][0]
        목록.at[i, "연결방법"] = "회사명"

대상 = 목록[목록["연결방법"].notna()].copy()
# 같은 종목·회계연도에 두 건 이상이면 먼저 접수된 것
대상 = 대상.sort_values(["종목코드", "회계연도", "접수일"]).drop_duplicates(["종목코드", "회계연도"], keep="first")
대상.to_csv(os.path.join(목록폴더, f"다운로드대상{꼬리}.csv"), index=False, encoding="utf-8-sig")

print("연결 방법:", 대상["연결방법"].value_counts().to_dict())
print(f"다운로드 대상 {len(대상):,}건, 종목 {대상['종목코드'].nunique():,}개")

# 연결률: 회계연도 t의 12월 결산 사업보고서 ↔ t+1년 4월 말 상장 보통주(코드 끝자리 0)
print("\n회계연도 | 4월말 상장 보통주 | 보고서 연결 | 연결률")
연도들 = sorted(대상["회계연도"].astype(int).unique())
for t in range(연도들[0], min(연도들[-1], 2025) + 1):
    월 = f"{t + 1}-04"
    상장 = set(패널.loc[(패널["연월"] == 월) & 패널["종목코드"].str.endswith("0") &
                      패널["시장구분"].isin(["KS", "KQ"]), "종목코드"])
    보고 = set(대상.loc[대상["회계연도"] == str(t), "종목코드"])
    print(f"{t} | {len(상장):,} | {len(상장 & 보고):,} | {len(상장 & 보고) / max(len(상장), 1):.1%}")
