# 03b. DART 원문 서비스 점검이 끝났는지 10분마다 요청 1번으로 확인한다. 풀리면 바로 끝난다(최대 00:30까지).
import sys, time, datetime, urllib.request, urllib.parse
from 다트키 import 키읽기

sys.stdout.reconfigure(encoding="utf-8")
키 = 키읽기("DART_API_KEY_2")
시험번호 = "20170330000701"  # 아까 800 오류가 났던 2016 회계연도 보고서
마감 = datetime.datetime.now().replace(hour=0, minute=30, second=0) + datetime.timedelta(days=1)
while True:
    주소 = "https://opendart.fss.or.kr/api/document.xml?" + urllib.parse.urlencode({"crtfc_key": 키, "rcept_no": 시험번호})
    try:
        내용 = urllib.request.urlopen(주소, timeout=60).read()
        상태 = "정상(압축 파일)" if 내용.startswith(b"PK") else 내용[:150].decode("utf-8", "replace")
    except Exception as e:
        상태 = f"연결 오류 {type(e).__name__}"
    print(datetime.datetime.now().strftime("%H:%M:%S"), 상태, flush=True)
    if 상태.startswith("정상"):
        print("점검 끝남", flush=True)
        break
    if datetime.datetime.now() >= 마감:
        print("00:30까지 안 풀림", flush=True)
        break
    time.sleep(600)
