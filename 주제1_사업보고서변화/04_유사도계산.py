# 04. 사업보고서 본문을 정리해 같은 종목의 전년 보고서와 유사도를 계산한다.
# 본문 정리: 표(<TABLE>…</TABLE>) 삭제 → 태그 삭제 → 한글·영문 2글자 이상 덩어리를 단어로 (숫자 제외)
# 유사도: 자카드(단어 집합), 코사인(단어 빈도) — Cohen, Malloy & Nguyen (Lazy Prices) 방식
# 결과: 데이터/신호/유사도.csv
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), '공통'))
from 설정 import 루트, 가공데이터, 데이터가이드, 검색원자료
import os, sys, re, gzip, math, html
from collections import Counter
from multiprocessing import Pool
import pandas as pd

원문폴더 = rf"{루트}\데이터\원문"
신호폴더 = rf"{루트}\데이터\신호"

표 = re.compile(r"<TABLE\b.*?</TABLE>", re.S | re.I)
태그 = re.compile(r"<[^>]+>")
단어 = re.compile(r"[가-힣A-Za-z]{2,}")


def 단어세기(경로):
    자료 = gzip.open(경로).read()
    try:
        글 = 자료.decode("utf-8")
    except UnicodeDecodeError:
        글 = 자료.decode("cp949", errors="replace")
    글 = 표.sub(" ", 글)
    글 = html.unescape(태그.sub(" ", 글))
    글 = re.sub(r"&[A-Za-z]+;", " ", 글)  # DART 전용 기호(줄바꿈 &cr; 등)는 unescape로 안 지워짐
    return Counter(w.upper() for w in 단어.findall(글))


def 비교(쌍):
    지금경로, 전경로 = 쌍
    a, b = 단어세기(지금경로), 단어세기(전경로)
    집a, 집b = set(a), set(b)
    합 = len(집a | 집b)
    자카드 = len(집a & 집b) / 합 if 합 else float("nan")
    내적 = sum(a[w] * b[w] for w in 집a & 집b)
    크기 = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
    코사인 = 내적 / 크기 if 크기 else float("nan")
    return 자카드, 코사인, sum(a.values()), sum(b.values()), len(집a)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    os.makedirs(신호폴더, exist_ok=True)
    import glob
    대상 = pd.concat([pd.read_csv(f, dtype=str) for f in
                    glob.glob(rf"{루트}\데이터\목록\다운로드대상*.csv")])
    대상 = 대상.sort_values("접수일").drop_duplicates(["종목코드", "회계연도", "결산월"], keep="first")
    대상["회계연도"] = 대상["회계연도"].astype(int)
    대상["경로"] = [os.path.join(원문폴더, str(y), f"{r}.xml.gz") for y, r in zip(대상["회계연도"], 대상["접수번호"])]
    대상 = 대상[대상["경로"].map(os.path.exists)]

    # 같은 종목, 같은 결산월, 회계연도가 정확히 1년 차이인 쌍
    전 = 대상[["종목코드", "회계연도", "결산월", "접수번호", "경로"]].copy()
    전["회계연도"] += 1
    쌍 = 대상.merge(전, on=["종목코드", "회계연도", "결산월"], suffixes=("", "_전년"))
    print(f"받은 보고서 {len(대상):,}건 → 비교 쌍 {len(쌍):,}건", flush=True)

    with Pool(4) as 풀:
        결과 = 풀.map(비교, list(zip(쌍["경로"], 쌍["경로_전년"])), chunksize=20)

    쌍[["자카드", "코사인", "단어수", "단어수_전년", "고유단어수"]] = pd.DataFrame(결과, index=쌍.index)
    쌍["길이변화_로그"] = (쌍["단어수"].clip(lower=1) / 쌍["단어수_전년"].clip(lower=1)).map(math.log)
    열 = ["종목코드", "회사명", "회계연도", "결산월", "접수일", "접수번호", "접수번호_전년",
         "자카드", "코사인", "단어수", "단어수_전년", "고유단어수", "길이변화_로그"]
    쌍[열].sort_values(["회계연도", "종목코드"]).to_csv(
        os.path.join(신호폴더, "유사도.csv"), index=False, encoding="utf-8-sig")
    print(쌍.groupby("회계연도")[["자카드", "코사인", "단어수"]].median().round(3).to_string())
    print("자카드-코사인 순위상관:", round(쌍["자카드"].corr(쌍["코사인"], method="spearman"), 3))
