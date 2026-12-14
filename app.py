"""숏폼 시청 행동 분석: 새 형식 보고서(Shortform.html)를 Streamlit으로 옮긴 앱.

보고서처럼 한 쪽에 절 6개(개요 · 데이터 안내 · 모델 비교 · 순위 평가 · 데이터 시연 · 사용자 유형)를 잇고,
위쪽 고정 목차로 절 사이를 오간다. 절 차례는 ui/onepage.py의 SECTIONS, 절 내용은 sections/,
공통 모양은 ui/theme.py.
주소가 둘이다: / 는 보고서, /?view=live 는 실시간 쇼츠 시연(live/page.py).
pages/ 폴더와 st.navigation은 쓰지 않는다.
탭 아이콘은 이 파일 기준 경로로 준다(Streamlit은 문자열 경로를 실행한 폴더에서 찾는다. 다른 폴더에서 띄워도 아이콘이 보이게).
"""
from pathlib import Path

import streamlit as st

from ui import onepage, theme

ICON = str(Path(__file__).resolve().parent / "assets" / "skipcast_icon.png")  # 12/14 팀 로고 SkipCast

st.set_page_config(page_title="SkipCast · 숏폼 시청 행동 분석", page_icon=ICON, layout="wide")


def report() -> None:
    theme.apply_css()
    onepage.header()
    onepage.sections()
    with st.container(horizontal_alignment="center", key="jump_live"):
        st.html('<a href="?view=live" target="_self">확장 시연 바로가기 →</a>', width="content")
    theme.footer()


# /?view=live 이면 실시간 쇼츠 시연. st.navigation의 /live 주소는 새로 뜬 서버의 첫 방문에서
# "Page not found" 창이 떠서(12/14 확인) 주소 대신 쿼리로 고른다
if st.query_params.get("view") == "live":
    from live import page
    page.render()
else:
    report()
