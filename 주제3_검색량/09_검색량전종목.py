# 09. 주제 3 변형 A: 전 종목 기업명(투자자) 검색량 수집 — 네이버 데이터랩(NAVER API HUB)
# 검색어: "회사명 주가" + "종목코드 6자리" (투자자 관심만, 원 논문의 AAPL처럼)
# 대상: 2016-01 ~ 2026-09에 한 번이라도 코스피·코스닥 상장된 보통주(상폐 포함, 스팩 제외)
# 방식: 주간, 2016-01-01 ~ 2026-09-12 한 번에, 한 요청에 한 회사 (자기 최댓값 기준 → 이어붙이기 불필요)
# 결과: 데이터/검색량전종목/원본json/{종목코드}.json, 데이터/검색량전종목/주간검색량.csv
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys, json, time, re, urllib.request
import pandas as pd
from 다트키 import 키읽기

sys.stdout.reconfigure(encoding="utf-8")
주소 = "https://naverapihub.apigw.ntruss.com/search-trend/v1/search"
아이디, 비번 = 키읽기("NAVER_CLIENT_ID"), 키읽기("NAVER_CLIENT_SECRET")
폴더 = rf"{루트}\데이터\검색량전종목"
원본 = os.path.join(폴더, "원본json")
os.makedirs(원본, exist_ok=True)

패널 = pd.read_parquet(str(가공데이터 / "월별패널.parquet"), columns=["연월", "종목코드", "종목명", "시장구분"])
패널 = 패널[(패널["연월"] >= "2016-01") & (패널["연월"] <= "2026-09") & 패널["시장구분"].isin(["KS", "KQ"])
          & 패널["종목코드"].str.endswith("0") & ~패널["종목명"].fillna("").str.contains("스팩")]
종목 = 패널.sort_values("연월").drop_duplicates("종목코드", keep="last")[["종목코드", "종목명"]]
종목["이름"] = 종목["종목명"].str.replace(r"\(주\)|㈜|주식회사", "", regex=True).str.strip()
종목.to_csv(os.path.join(폴더, "대상종목.csv"), index=False, encoding="utf-8-sig")
print(f"대상 {len(종목):,}개", flush=True)

실패 = 0
for i, (_, r) in enumerate(종목.iterrows(), 1):
    파일 = os.path.join(원본, f"{r['종목코드']}.json")
    if os.path.exists(파일):
        continue
    본문 = {"startDate": "2016-01-01", "endDate": "2026-09-12", "timeUnit": "week",
          "keywordGroups": [{"groupName": r["종목코드"], "keywords": [f"{r['이름']} 주가", r["종목코드"][1:]]}]}
    for 시도 in range(3):
        try:
            요청 = urllib.request.Request(주소, data=json.dumps(본문, ensure_ascii=False).encode("utf-8"), method="POST",
                                        headers={"x-ncp-apigw-api-key-id": 아이디, "x-ncp-apigw-api-key": 비번,
                                                 "Content-Type": "application/json"})
            응답 = urllib.request.urlopen(요청, timeout=30).read()
            with open(파일, "wb") as f:
                f.write(응답)
            break
        except Exception as e:
            if 시도 == 2:
                실패 += 1
                print(f"  실패 {r['종목코드']} {type(e).__name__} {str(e)[:120]}", flush=True)
            time.sleep(3 * (시도 + 1))
    time.sleep(0.3)
    if i % 200 == 0:
        print(f"[{time.strftime('%H:%M:%S')}] {i:,}/{len(종목):,} · 실패 {실패}", flush=True)

# 합치기
열 = {}
for f in os.listdir(원본):
    js = json.load(open(os.path.join(원본, f), encoding="utf-8"))
    for res in js.get("results", []):
        열[res["title"]] = pd.Series({d["period"]: float(d["ratio"]) for d in res["data"]})
판 = pd.DataFrame(열).sort_index()
판.index.name = "주"
판.to_csv(os.path.join(폴더, "주간검색량.csv"), encoding="utf-8-sig")
print(f"끝: {판.shape}, 실패 {실패}", flush=True)
