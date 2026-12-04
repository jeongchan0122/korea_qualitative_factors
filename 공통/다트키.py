# DART 키 읽기: 현재 환경변수에 없으면 윈도우 사용자 환경변수(레지스트리)에서 직접 읽는다.
# (VS Code를 다시 켜지 않아도 새로 넣은 키를 쓸 수 있게)
import os


def 키읽기(이름="DART_API_KEY"):
    값 = os.environ.get(이름)
    if 값:
        return 값.strip()
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
        return winreg.QueryValueEx(k, 이름)[0].strip()
