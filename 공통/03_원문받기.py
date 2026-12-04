# 03. 다운로드대상.csv의 사업보고서 원문을 DART에서 받아 본문 파일만 gzip으로 저장한다.
# - 최근 회계연도부터 받는다 (다 못 받으면 오래된 연도가 빠지도록)
# - 이미 받은 파일은 건너뛴다 (다시 실행하면 이어받기)
# - 한도 초과(020) 응답이 오면 멈춘다
# 결과: 데이터/원문/{회계연도}/{접수번호}.xml.gz, 데이터/원문/받기기록.csv
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys, io, gzip, time, zipfile, threading, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

# 실행: python 03_원문받기.py [꼬리표 키이름]   기본: "" DART_API_KEY   /   최근: _최근 DART_API_KEY_2
from 다트키 import 키읽기

sys.stdout.reconfigure(encoding="utf-8")
꼬리, 키이름 = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else ("", "DART_API_KEY")
동시수 = int(sys.argv[3]) if len(sys.argv) > 3 else 4      # 18:48 DART 연결 끊김 이후 2로 줄여 씀
쉬기 = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0     # 요청마다 쉬는 초
키 = 키읽기(키이름)
원문폴더 = rf"{루트}\데이터\원문"
기록경로 = os.path.join(원문폴더, f"받기기록{꼬리}.csv")
os.makedirs(원문폴더, exist_ok=True)

대상 = pd.read_csv(rf"{루트}\데이터\목록\다운로드대상{꼬리}.csv", dtype=str)
대상 = 대상.sort_values(["회계연도", "접수번호"], ascending=[False, True])

멈춤 = threading.Event()
잠금 = threading.Lock()
세기 = {"성공": 0, "실패": 0, "건너뜀": 0}
시작시각 = time.time()

if not os.path.exists(기록경로):
    with open(기록경로, "w", encoding="utf-8-sig") as f:
        f.write("접수번호,회계연도,상태,본문파일,크기,시각\n")


def 기록(접수번호, 연도, 상태, 본문="", 크기=0):
    with 잠금:
        with open(기록경로, "a", encoding="utf-8-sig") as f:
            f.write(f"{접수번호},{연도},{상태},{본문},{크기},{time.strftime('%H:%M:%S')}\n")


def 받기(행):
    접수번호, 연도 = 행["접수번호"], 행["회계연도"]
    폴더 = os.path.join(원문폴더, 연도)
    경로 = os.path.join(폴더, f"{접수번호}.xml.gz")
    if 멈춤.is_set():
        return
    if os.path.exists(경로):
        with 잠금:
            세기["건너뜀"] += 1
        return
    주소 = "https://opendart.fss.or.kr/api/document.xml?" + urllib.parse.urlencode(
        {"crtfc_key": 키, "rcept_no": 접수번호})
    for 시도 in range(4):
        try:
            time.sleep(쉬기)
            내용 = urllib.request.urlopen(주소, timeout=120).read()
            break
        except Exception as e:
            if 시도 == 3:
                기록(접수번호, 연도, f"연결실패:{type(e).__name__}")
                with 잠금:
                    세기["실패"] += 1
                return
            time.sleep(5 * (시도 + 1))
    if not 내용.startswith(b"PK"):  # 압축이 아니면 오류 응답
        글 = 내용[:500].decode("utf-8", errors="replace")
        상태 = "한도초과" if "020" in 글 else "오류:" +글.replace(",", " ").replace("\n", " ")[:80]
        if 상태 == "한도초과":
            멈춤.set()
        기록(접수번호, 연도, 상태)
        with 잠금:
            세기["실패"] += 1
        return
    압축 = zipfile.ZipFile(io.BytesIO(내용))
    이름들 = 압축.namelist()
    본문후보 = [n for n in 이름들 if "_" not in os.path.basename(n)] or 이름들
    본문 = max(본문후보, key=lambda n: 압축.getinfo(n).file_size)
    자료 = 압축.read(본문)
    os.makedirs(폴더, exist_ok=True)
    with gzip.open(경로 + ".임시", "wb") as f:
        f.write(자료)
    os.replace(경로 + ".임시", 경로)
    기록(접수번호, 연도, "성공", 본문, len(자료))
    with 잠금:
        세기["성공"] += 1
        합 = 세기["성공"] + 세기["실패"]
        if 합 % 500 == 0:
            분 = (time.time() - 시작시각) / 60
            print(f"[{time.strftime('%H:%M:%S')}] 성공 {세기['성공']:,} 실패 {세기['실패']:,} "
                  f"건너뜀 {세기['건너뜀']:,} / 대상 {len(대상):,} · {분:.1f}분 · 지금 {연도}년", flush=True)


with ThreadPoolExecutor(max_workers=동시수) as 일꾼:
    list(일꾼.map(받기, [r for _, r in 대상.iterrows()]))

print(f"끝: 성공 {세기['성공']:,} 실패 {세기['실패']:,} 건너뜀 {세기['건너뜀']:,}"
      f"{' (한도초과로 멈춤)' if 멈춤.is_set() else ''}", flush=True)
