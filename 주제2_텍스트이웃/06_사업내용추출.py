# 06. 사업보고서 원문에서 "사업의 내용" 섹션만 잘라 글자로 저장한다 (주제 2용).
# 섹션: 제목에 "사업의 내용"이 들어간 큰 제목(로마 숫자)부터 다음 큰 제목 전까지. 표·태그·기호 제거.
# 결과: 데이터/사업내용/{회계연도}/{접수번호}.txt.gz, 데이터/사업내용/추출기록.csv
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys, re, gzip, glob, html
from multiprocessing import Pool
import pandas as pd

원문폴더 = rf"{루트}\데이터\원문"
저장폴더 = rf"{루트}\데이터\사업내용"
제목 = re.compile(r"<TITLE[^>]*>(.*?)</TITLE>", re.S | re.I)
표 = re.compile(r"<TABLE\b.*?</TABLE>", re.S | re.I)
태그 = re.compile(r"<[^>]+>")
큰제목 = re.compile(r"^\s*[IVX]+\s*\.")


def 추출(경로):
    연도 = os.path.basename(os.path.dirname(경로))
    번호 = os.path.basename(경로).split(".")[0]
    출력 = os.path.join(저장폴더, 연도, f"{번호}.txt.gz")
    if os.path.exists(출력):
        return 번호, 연도, "이미있음", 0
    자료 = gzip.open(경로).read()
    try:
        글 = 자료.decode("utf-8")
    except UnicodeDecodeError:
        글 = 자료.decode("cp949", errors="replace")
    제목들 = [(m.start(), re.sub(r"<[^>]+>|\s+", " ", m.group(1)).strip()) for m in 제목.finditer(글)]
    시작 = [i for i, (_, t) in enumerate(제목들) if 큰제목.match(t) and "사업의 내용" in t.replace("  ", " ")]
    if not 시작:
        return 번호, 연도, "섹션없음", 0
    i = 시작[0]
    끝 = next((p for p, t in 제목들[i + 1:] if 큰제목.match(t)), len(글))
    부분 = 표.sub(" ", 글[제목들[i][0]:끝])
    부분 = re.sub(r"&[A-Za-z]+;", " ", html.unescape(태그.sub(" ", 부분)))
    부분 = re.sub(r"\s+", " ", 부분).strip()
    os.makedirs(os.path.dirname(출력), exist_ok=True)
    with gzip.open(출력, "wt", encoding="utf-8") as f:
        f.write(부분)
    return 번호, 연도, "성공", len(부분)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    파일들 = glob.glob(os.path.join(원문폴더, "*", "*.xml.gz"))
    print(f"원문 {len(파일들):,}건", flush=True)
    with Pool(4) as 풀:
        결과 = 풀.map(추출, 파일들, chunksize=50)
    기록 = pd.DataFrame(결과, columns=["접수번호", "회계연도", "상태", "글자수"])
    이전 = os.path.join(저장폴더, "추출기록.csv")
    if os.path.exists(이전):
        기록 = pd.concat([pd.read_csv(이전, dtype={"접수번호": str, "회계연도": str}),
                        기록[기록["상태"] != "이미있음"]]).drop_duplicates("접수번호", keep="last")
    os.makedirs(저장폴더, exist_ok=True)
    기록.to_csv(이전, index=False, encoding="utf-8-sig")
    print(기록["상태"].value_counts().to_string())
    print(기록[기록["상태"] == "성공"].groupby("회계연도")["글자수"].median().to_string())
