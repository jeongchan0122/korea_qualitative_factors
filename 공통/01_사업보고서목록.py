# 01. 2000~2015년에 접수된 사업보고서 목록을 DART에서 날짜 구간으로 받는다.
# 결과: 데이터/목록/사업보고서목록_원본.csv (정정·첨부추가 포함 모든 판)
#       데이터/목록/사업보고서목록.csv      (회사·회계연도마다 가장 먼저 접수된 판 하나)
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys, json, time, re, urllib.request, urllib.parse
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
# 실행: python 01_사업보고서목록.py [시작연도 끝연도 키이름 꼬리표]
#   기본(IS): 2000 2015 DART_API_KEY ""   /   최근: 2016 2026 DART_API_KEY_2 _최근
from 다트키 import 키읽기

시작연도, 끝연도, 키이름, 꼬리 = (int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]) \
    if len(sys.argv) > 1 else (2000, 2015, "DART_API_KEY", "")
기본 = rf"{루트}\데이터\목록"
os.makedirs(기본, exist_ok=True)
조각폴더 = os.path.join(기본, "조각")
os.makedirs(조각폴더, exist_ok=True)
키 = 키읽기(키이름)

구간들 = [("0101", "0331"), ("0401", "0630"), ("0701", "0930"), ("1001", "1231")]


def 요청(인자):
    주소 = "https://opendart.fss.or.kr/api/list.json?" + urllib.parse.urlencode(dict(인자, crtfc_key=키))
    for 시도 in range(5):
        try:
            return json.loads(urllib.request.urlopen(주소, timeout=60).read())
        except Exception as e:
            print("   다시 시도", 시도 + 1, e)
            time.sleep(3 * (시도 + 1))
    raise RuntimeError("요청 실패")


요청수 = 0
for 연도 in range(시작연도, 끝연도 + 1):
    for 시작, 끝 in 구간들:
        조각 = os.path.join(조각폴더, f"{연도}{시작}.json")
        if os.path.exists(조각):  # 이미 받은 구간은 건너뜀 (중간에 끊겨도 이어받기)
            continue
        행들, 쪽 = [], 1
        while True:
            j = 요청({"bgn_de": f"{연도}{시작}", "end_de": f"{연도}{끝}",
                      "pblntf_detail_ty": "A001", "page_count": 100, "page_no": 쪽})
            요청수 += 1
            if j["status"] == "013":  # 조회된 데이터 없음
                break
            if j["status"] != "000":
                sys.exit(f"중단: {j['status']} {j.get('message')}")
            행들 += j["list"]
            if 쪽 >= int(j["total_page"]):
                break
            쪽 += 1
            time.sleep(0.2)
        with open(조각, "w", encoding="utf-8") as f:
            json.dump(행들, f, ensure_ascii=False)
        print(f"{연도}-{시작}~{끝}: {len(행들):,}건 (누적 요청 {요청수})")

# 합치기
행들 = []
for 파일 in sorted(os.listdir(조각폴더)):
    if not (시작연도 <= int(파일[:4]) <= 끝연도):
        continue
    with open(os.path.join(조각폴더, 파일), encoding="utf-8") as f:
        행들 += json.load(f)
원본 = pd.DataFrame(행들).drop_duplicates("rcept_no")
원본 = 원본.rename(columns={"corp_code": "다트고유번호", "corp_name": "회사명", "stock_code": "종목코드_다트",
                        "corp_cls": "법인구분", "report_nm": "보고서명", "rcept_no": "접수번호",
                        "flr_nm": "제출인", "rcept_dt": "접수일", "rm": "비고"})
원본["종목코드_다트"] = 원본["종목코드_다트"].str.strip()

# 외국기업 서식 제외, 보고서명에서 회계기간(YYYY.MM) 추출
원본 = 원본[~원본["보고서명"].str.contains("외국기업")]
기간 = 원본["보고서명"].str.extract(r"\((\d{4})\.(\d{2})\)")
원본["회계연도"] = pd.to_numeric(기간[0])
원본["결산월"] = pd.to_numeric(기간[1])
원본["기재정정"] = 원본["보고서명"].str.contains("기재정정")
원본 = 원본.dropna(subset=["회계연도"])
원본.to_csv(os.path.join(기본, f"사업보고서목록_원본{꼬리}.csv"), index=False, encoding="utf-8-sig")

# 회사·회계연도마다 가장 먼저 접수된 판 하나 (그 시점에 투자자가 볼 수 있던 판)
대표 = 원본.sort_values(["다트고유번호", "회계연도", "결산월", "접수일", "접수번호"])
대표 = 대표.drop_duplicates(["다트고유번호", "회계연도", "결산월"], keep="first")
대표.to_csv(os.path.join(기본, f"사업보고서목록{꼬리}.csv"), index=False, encoding="utf-8-sig")

print(f"\n전체 판 {len(원본):,}건 → 회사·연도별 대표 {len(대표):,}건")
print("대표판 중 기재정정판:", int(대표["기재정정"].sum()))
print(대표.groupby("회계연도").size().to_string())
print("법인구분:", 대표["법인구분"].value_counts().to_dict())
print("종목코드 있음:", int((대표["종목코드_다트"] != "").sum()))
