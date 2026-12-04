# 04b. 원문 품질 확인: 깨진 글자(U+FFFD) 비율과 단어 수. DART 초기(2000년 무렵) 원문 일부가 인코딩 변환으로 깨져 있음.
# 기준(결과 보기 전 확정): 깨진 글자 비율 ≥ 1% 또는 단어 < 300개 → 깨진 문서
# 결과: 데이터/신호/문서품질.csv
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys, re, gzip, glob, html
from multiprocessing import Pool
import pandas as pd

표 = re.compile(r"<TABLE\b.*?</TABLE>", re.S | re.I)
태그 = re.compile(r"<[^>]+>")
단어 = re.compile(r"[가-힣A-Za-z]{2,}")


def 품질(경로):
    자료 = gzip.open(경로).read()
    try:
        글 = 자료.decode("utf-8")
    except UnicodeDecodeError:
        글 = 자료.decode("cp949", errors="replace")
    본문 = re.sub(r"&[A-Za-z]+;", " ", html.unescape(태그.sub(" ", 표.sub(" ", 글))))
    본문 = re.sub(r"\s+", "", 본문)
    깨짐 = 본문.count("\ufffd") / max(len(본문), 1)
    return os.path.basename(경로).split(".")[0], 깨짐, len(단어.findall(본문 if False else 태그.sub(" ", 표.sub(" ", 글))))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    파일들 = glob.glob(rf"{루트}\데이터\원문\*\*.xml.gz")
    with Pool(4) as 풀:
        결과 = 풀.map(품질, 파일들, chunksize=50)
    d = pd.DataFrame(결과, columns=["접수번호", "깨진글자비율", "단어수"])
    d["연도폴더"] = [os.path.basename(os.path.dirname(p)) for p in 파일들]
    d["깨진문서"] = (d["깨진글자비율"] >= 0.01) | (d["단어수"] < 300)
    d.to_csv(rf"{루트}\데이터\신호\문서품질.csv", index=False, encoding="utf-8-sig")
    print(d.groupby("연도폴더").agg(문서수=("깨진문서", "size"), 깨진문서=("깨진문서", "sum")).to_string())
