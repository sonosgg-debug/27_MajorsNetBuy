
import sys
# Python 3.12+ 및 Streamlit Cloud 환경에서 pykrx의 pkg_resources 모듈 임포트 에러 방지용 shim
try:
    import pkg_resources
except Exception:
    try:
        import setuptools.command
        import pkg_resources
    except Exception:
        import types
        pkg_mock = types.ModuleType("pkg_resources")
        pkg_mock.resource_filename = lambda *args, **kwargs: ""
        pkg_mock.resource_string = lambda *args, **kwargs: b""
        pkg_mock.Requirement = type("Requirement", (), {"parse": lambda s: s})
        pkg_mock.get_distribution = lambda *args, **kwargs: type("Dist", (), {"version": "1.0.0"})()
        sys.modules["pkg_resources"] = pkg_mock

import os
import streamlit as st

# [가이드 05] Streamlit 명령 최우선 실행 보장 (StreamlitAPIException 및 무한 로딩 방어)
FAVICON_PATH = os.path.join(os.path.dirname(__file__), "favicon.png")

st.set_page_config(
    page_title="한국 증시 메이저 수급 스크리너",
    page_icon=FAVICON_PATH if os.path.exists(FAVICON_PATH) else "🏛️",
    layout="wide",
    initial_sidebar_state="expanded"
)

import io
import pandas as pd
import numpy as np
import datetime
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import importlib

# [가이드 05] Streamlit Cloud 보조 모듈 강제 리로드 및 예외 격리
try:
    import data_loader
    importlib.reload(data_loader)
    from data_loader import (
        setup_krx_auth,
        get_db_status,
        get_kis_token_status,
        fetch_daily_net_purchases_series,
        get_nearest_business_day,
        is_krx_trading_day
    )

    import indicators
    importlib.reload(indicators)

    import screener
    importlib.reload(screener)
    from screener import StockScreener
except Exception as e:
    st.error(f"모듈 로드 중 오류가 발생했습니다: {e}")
    st.stop()

STANDARD_CHART_THEME = {
    'paper_bgcolor': '#1E293B',    # Tailwind Slate-800 (외곽 카드 배경)
    'plot_bgcolor': '#0F172A',     # Tailwind Slate-900 (내부 딥 블랙 플롯)
    'text_main': '#F8FAFC',        # 타이틀/헤더 텍스트 (순백색)
    'text_body': '#E2E8F0',        # 본문 및 축 라벨 (부드러운 화이트)
    'text_muted': '#CBD5E1',       # 축 눈금 수치 텍스트 (Slate-300)
    'grid_color': '#334155',       # 그리드 격자선 (Slate-700)
    'border_color': '#475569',     # 축 기준선 (Slate-600)
    'legend_bg': 'rgba(30, 41, 59, 0.85)',
    'legend_border': '#334155',
    'hover_bg': 'rgba(15, 23, 42, 0.9)',
    'hover_border': '#334155'
}

st.markdown("""
<style>
    /* 전체 배경 및 폰트 */
    .stApp {
        background-color: #0f172a;
        color: #f8fafc;
        font-family: 'Pretendard', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    }

    /* Streamlit 고정 상단 헤더 배경 투명화 */
    header[data-testid="stHeader"] {
        background: transparent !important;
    }

    /* 메인 컨테이너 패딩 조절 */
    .main .block-container,
    [data-testid="stMainBlockContainer"],
    .block-container {
        padding-top: 2.0rem !important;
        padding-bottom: 3.5rem !important;
    }

    /* 사이드바 스타일링 */
    section[data-testid="stSidebar"], [data-testid="stSidebar"] {
        background-color: #1e293b !important;
        border-right: 1px solid #334155 !important;
    }
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3 {
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
    }

    /* 헤더 및 타이틀 색상 (#8AB4F8) */
    h1, .app-main-title {
        color: #8AB4F8 !important;
        font-size: 2.0rem !important;
        font-weight: 800 !important;
        letter-spacing: -0.5px;
    }

    h2, h3, h4 {
        color: #f8fafc !important;
        font-weight: 700 !important;
    }

    /* Primary button style */
    .stButton button[kind="primary"],
    .stButton > button[kind="primary"],
    section[data-testid="stSidebar"] button[kind="primary"] {
        background-color: #2563eb !important;
        color: #ffffff !important;
        border: none !important;
        font-weight: 600 !important;
        border-radius: 6px !important;
        transition: all 0.2s ease !important;
    }
    .stButton button[kind="primary"]:hover,
    .stButton > button[kind="primary"]:hover,
    section[data-testid="stSidebar"] button[kind="primary"]:hover {
        background-color: #1d4ed8 !important;
        box-shadow: 0 0 10px rgba(37, 99, 235, 0.4) !important;
    }

    /* 다운로드 버튼 공통 통일 스타일 */
    div[data-testid="stDownloadButton"] > button,
    .stDownloadButton > button {
        background-color: #334155 !important;
        color: #f8fafc !important;
        border: 1px solid #475569 !important;
        border-radius: 6px !important;
        font-size: 0.875rem !important;
        font-weight: 500 !important;
        height: 38px !important;
        min-height: 38px !important;
        max-height: 38px !important;
        line-height: 36px !important;
        padding: 0 16px !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        text-align: center !important;
        transition: all 0.2s ease-in-out !important;
        box-sizing: border-box !important;
    }
    div[data-testid="stDownloadButton"] > button:hover,
    .stDownloadButton > button:hover {
        background-color: #475569 !important;
        border-color: #38bdf8 !important;
        color: #ffffff !important;
        box-shadow: 0 0 10px rgba(56, 189, 248, 0.25) !important;
    }
    div[data-testid="stDownloadButton"] > button:active,
    .stDownloadButton > button:active {
        background-color: #1e293b !important;
        border-color: #0284c7 !important;
    }
    div[data-testid="stDownloadButton"] > button p,
    div[data-testid="stDownloadButton"] > button span,
    .stDownloadButton > button p,
    .stDownloadButton > button span {
        font-size: 0.875rem !important;
        font-weight: 500 !important;
        color: inherit !important;
        line-height: inherit !important;
        margin: 0 !important;
        padding: 0 !important;
    }
    .section-title {
        font-size: 1.20rem;
        font-weight: 700;
        color: #8AB4F8;
        margin-top: 20px;
        margin-bottom: 10px;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .sub-section-title {
        font-size: 1.00rem;
        font-weight: 600;
        color: #E2E8F0;
        margin-top: 14px;
        margin-bottom: 6px;
        display: flex;
        align-items: center;
        gap: 6px;
    }
    /* 주 분석 수급 주체 표시 뱃지 */
    .investor-badge {
        display: inline-flex;
        align-items: center;
        font-size: 0.84rem;
        font-weight: 600;
        color: #38bdf8;
        background-color: rgba(56, 189, 248, 0.12);
        border: 1px solid rgba(56, 189, 248, 0.35);
        padding: 0.2rem 0.65rem;
        border-radius: 20px;
        vertical-align: middle;
    }
    /* 엑셀 다운로드 버튼 우측 정렬 */
    .stDownloadButton {
        display: flex;
        justify-content: flex-end;
    }

    /* =========================================================
       사이드바 접기(<<) 및 펼치기(>>) 버튼 항상 표시 및 시인성/대비 강화
       ========================================================= */
    /* 1. 사이드바가 열려 있을 때 접기 버튼 (<<) 상시 표시 */
    [data-testid="stSidebarCollapseButton"] {
        visibility: visible !important;
        opacity: 1 !important;
        display: inline-flex !important;
    }
    
    [data-testid="stSidebarCollapseButton"] button {
        visibility: visible !important;
        opacity: 1 !important;
        background-color: #1e293b !important;       /* 진한 네이비 배경 */
        border: 1.5px solid #38bdf8 !important;     /* 선명한 스카이블루 테두리로 상자 명확화 */
        border-radius: 8px !important;
        width: 38px !important;
        height: 38px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.4), 0 0 6px rgba(56, 189, 248, 0.2) !important;
        transition: all 0.2s ease !important;
    }
    
    /* 상자 내부의 << 아이콘(Material Icon span/svg/문자)을 순백색으로 강제하여 상자와 극명한 대비 구현 */
    [data-testid="stSidebarCollapseButton"] button *,
    [data-testid="stSidebarCollapseButton"] span,
    [data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"],
    [data-testid="stSidebarCollapseButton"] svg {
        color: #ffffff !important;
        fill: #ffffff !important;
        opacity: 1 !important;
        visibility: visible !important;
        font-size: 1.35rem !important;
        font-weight: 700 !important;
    }
    
    /* 호버(PC) 및 터치 시 반전 효과 */
    [data-testid="stSidebarCollapseButton"] button:hover {
        background-color: #38bdf8 !important;
        border-color: #38bdf8 !important;
    }
    [data-testid="stSidebarCollapseButton"] button:hover * {
        color: #0f172a !important;
        fill: #0f172a !important;
    }

    /* 2. 사이드바 헤더 영역 패딩 및 정렬 보정 */
    [data-testid="stSidebarHeader"] {
        padding-top: 0.5rem !important;
        padding-bottom: 0.5rem !important;
    }

    /* 3. 사이드바가 닫혔을 때 다시 여는 버튼 (>>) 시인성 강화 */
    [data-testid="stSidebarCollapsedControl"] {
        visibility: visible !important;
        opacity: 1 !important;
    }
    
    [data-testid="stSidebarCollapsedControl"] button {
        background-color: #1e293b !important;
        border: 1.5px solid #38bdf8 !important;
        border-radius: 8px !important;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.4), 0 0 6px rgba(56, 189, 248, 0.2) !important;
    }
    
    [data-testid="stSidebarCollapsedControl"] button *,
    [data-testid="stSidebarCollapsedControl"] span,
    [data-testid="stSidebarCollapsedControl"] [data-testid="stIconMaterial"],
    [data-testid="stSidebarCollapsedControl"] svg {
        color: #38bdf8 !important;
        fill: #38bdf8 !important;
        opacity: 1 !important;
        visibility: visible !important;
        font-size: 1.35rem !important;
    }
</style>
""", unsafe_allow_html=True)

# 메인 타이틀 영역 (Multi-Indicator Ensemble 표준 일체화)
st.markdown(
    "<h1 style='text-align: center; font-size: 2.0rem; font-weight: 800; line-height: 1.35; margin: 0 0 8px 0; color: #8AB4F8 !important;'>"
    "한국 증시 외국인/기관 수급 스크리너"
    "</h1>",
    unsafe_allow_html=True
)

st.markdown(
    "<div style='text-align: center; font-size: 0.95rem; color: #cbd5e1; margin-bottom: 20px; line-height: 1.5;'>"
    "최근 N일 동안의 외국인 및 기관 순매수 데이터 분석, 수급 집중 유망 종목 발굴 프로그램"
    "</div>",
    unsafe_allow_html=True
)

st.markdown("<hr style='border: 0; height: 1px; background-color: #334155; margin: 18px 0 22px 0;'>", unsafe_allow_html=True)

# 세션 상태 초기화 (결과 캐싱용)
if "screened_df" not in st.session_state:
    st.session_state.screened_df = None

# ================= SIDEBAR =================
with st.sidebar:
    st.markdown(
        """
        <div style='padding: 2px 0 12px 0;'>
            <div style='font-size: 1.25rem; font-weight: 700; color: #f8fafc; letter-spacing: -0.01em; display: flex; align-items: center; gap: 8px;'>
                <span>⚙️</span> 스크리닝 조건 설정
            </div>
            <div style='font-size: 0.82rem; color: #94a3b8; margin-top: 4px; line-height: 1.4;'>
                서버 캐시 DB 및 KIS 공용 토큰 기반 외국인/기관 수급 분석 조건을 설정합니다.
            </div>
        </div>
        <hr style='border: 0; height: 1px; background-color: #334155; margin: 10px 0 14px 0;'>
        """,
        unsafe_allow_html=True
    )

    # 중앙 SQLite DB 및 KIS 공용 토큰 연동 상태 뱃지
    db_status = get_db_status()
    kis_status = get_kis_token_status()
    
    raw_date = str(db_status.get('latest_date') or db_status.get('date') or '')
    if len(raw_date) == 8 and raw_date.isdigit():
        db_date_fmt = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:]}"
    else:
        db_date_fmt = raw_date
        
    db_badge_color = "#10b981" if db_status.get('connected') else "#64748b"
    db_badge_text = "🟢 서버 캐시 DB 연동" if db_status.get('connected') else "⚪ 로컬 캐시 모드"
    db_date_str = f"| {db_date_fmt}" if db_status.get('connected') and db_date_fmt else ""
    
    kis_badge_html = "<div style='font-size: 0.76rem; color: #38bdf8; margin-top: 2px;'>🔑 KIS 공용 토큰 연동 활성</div>" if kis_status.get('available') else ""

    st.markdown(
        f"""
        <div style='background-color: #0f172a; border: 1px solid #334155; border-radius: 6px; padding: 8px 10px; margin-bottom: 14px;'>
            <div style='font-size: 0.78rem; font-weight: 600; color: {db_badge_color}; display: flex; align-items: center; justify-content: space-between;'>
                <span>{db_badge_text}</span>
                <span style='color: #94a3b8; font-size: 0.72rem;'>{db_date_str}</span>
            </div>
            {kis_badge_html}
        </div>
        """,
        unsafe_allow_html=True
    )

    st.markdown("<div style='font-size: 0.95rem; font-weight: 700; color: #e2e8f0; margin-bottom: 6px;'>⚙️ 스크리닝 필터 설정</div>", unsafe_allow_html=True)

    # 시장 구분
    market_choice = st.radio(
        "🏛️ 시장 선택",
        ["코스피 (KOSPI)", "코스닥 (KOSDAQ)", "전체 (ALL)"],
        index=0,
        horizontal=True
    )
    market_map = {
        "코스피 (KOSPI)": "KOSPI",
        "코스닥 (KOSDAQ)": "KOSDAQ",
        "전체 (ALL)": "ALL",
        "KOSPI": "KOSPI",
        "KOSDAQ": "KOSDAQ",
        "ALL": "ALL"
    }
    market = market_map.get(market_choice, "KOSPI")

    # 대상 범위 (Scope)
    st.markdown("<div style='font-size: 0.95rem; font-weight: 700; color: #e2e8f0; margin-bottom: 6px;'>🎯 대상 범위 (Scope)</div>", unsafe_allow_html=True)
    SCOPES = [
        "시총 상위 200 (쾌속 모드)",
        "시총 상위 500 (확장 모드)",
        "코스피 200 / 코스닥 150",
        "시장 전체 종목 (전체 모드)"
    ]
    sel_scope = st.selectbox(
        "대상 범위",
        SCOPES,
        index=0,
        label_visibility="collapsed"
    )

    # 시가총액/거래대금 기본 필터
    MIN_MARKET_CAP_OPTIONS = [0, 300, 500, 1000, 2000, 3000, 5000, 10000]
    st.markdown("<div style='font-size: 0.95rem; font-weight: 700; color: #e2e8f0; margin-bottom: 6px;'>💰 최소 시가총액 (억 원)</div>", unsafe_allow_html=True)
    min_mkt_cap = st.select_slider(
        "최소 시가총액",
        options=MIN_MARKET_CAP_OPTIONS,
        value=5000,
        format_func=lambda x: f"{x:,}억 원" if x > 0 else "제한 없음 (전체)",
        label_visibility="collapsed"
    )

    MIN_TURNOVER_5D_OPTIONS = [0, 10, 20, 30, 50, 100, 200, 300, 500, 1000]
    st.markdown("<div style='font-size: 0.95rem; font-weight: 700; color: #e2e8f0; margin-bottom: 6px;'>📊 최소 5일 평균 거래대금 (억 원)</div>", unsafe_allow_html=True)
    min_turnover = st.select_slider(
        "최소 5일 평균 거래대금",
        options=MIN_TURNOVER_5D_OPTIONS,
        value=100,
        format_func=lambda x: f"{x:,}억 원" if x > 0 else "제한 없음 (전체)",
        label_visibility="collapsed"
    )

    # 수급 상세 조건 세션 상태 초기화 (기본값: 추천 A - 외국인 단기 스윙형)
    INVESTOR_OPTIONS = ["연기금", "투신", "사모", "금융투자", "기관합계", "투신+사모+연기금", "외국인", "외국인+연기금", "외국인+투신+연기금"]
    PRESETS = {
        "foreign_short": {
            "label": "⚡ 외국인 단기 (기본)",
            "help": "3년 백테스트 검증(추천 A): 외인 N=5, ABIM≥0.5%, Z≥1.5, M=20 (+20일 초과 +1.17%, t=2.40)",
            "investor": "외국인", "accum_days": 5, "abim": 0.50, "zscore": 1.5, "lookback": 20, "dual": False,
        },
        "foreign_mid": {
            "label": "📈 외국인 중기 추세",
            "help": "3년 백테스트 검증(추천 B): 외인 N=20, ABIM≥1.0%, Z≥1.0, M=40 (+20일 초과 +1.60%, t=3.02)",
            "investor": "외국인", "accum_days": 20, "abim": 1.00, "zscore": 1.0, "lookback": 40, "dual": False,
        },
        "samo_mid": {
            "label": "🎯 사모 집중매집",
            "help": "3년 백테스트 검증(추천 D): 사모 N=20, ABIM≥0.5%, Z≥1.0, M=40 (+20일 초과 +2.78%, t=4.50)",
            "investor": "사모", "accum_days": 20, "abim": 0.50, "zscore": 1.0, "lookback": 40, "dual": False,
        },
    }

    st.session_state.setdefault("sb_target_investor", "외국인")
    st.session_state.setdefault("sb_accum_days", 5)
    st.session_state.setdefault("sb_min_accum_intensity", 0.50)
    st.session_state.setdefault("sb_min_zscore", 1.5)
    st.session_state.setdefault("sb_zscore_lookback", 20)
    st.session_state.setdefault("sb_require_dual", False)

    def _apply_preset(preset_key: str):
        p = PRESETS[preset_key]
        st.session_state["sb_target_investor"] = p["investor"]
        st.session_state["sb_accum_days"] = p["accum_days"]
        st.session_state["sb_min_accum_intensity"] = p["abim"]
        st.session_state["sb_min_zscore"] = p["zscore"]
        st.session_state["sb_zscore_lookback"] = p["lookback"]
        st.session_state["sb_require_dual"] = p["dual"]

    # 수급 주체 및 세부 필터
    st.markdown("<div style='font-size: 0.95rem; font-weight: 700; color: #e2e8f0; margin-bottom: 6px;'>🎯 수급 상세 조건</div>", unsafe_allow_html=True)

    # 원클릭 검증 프리셋 버튼
    st.markdown("<div style='font-size: 0.78rem; color: #94a3b8; margin-bottom: 6px;'>✨ 백테스트 검증 원클릭 프리셋</div>", unsafe_allow_html=True)
    for p_key, p_cfg in PRESETS.items():
        is_active = (
            st.session_state["sb_target_investor"] == p_cfg["investor"]
            and st.session_state["sb_accum_days"] == p_cfg["accum_days"]
            and abs(st.session_state["sb_min_accum_intensity"] - p_cfg["abim"]) < 1e-6
            and abs(st.session_state["sb_min_zscore"] - p_cfg["zscore"]) < 1e-6
            and st.session_state["sb_zscore_lookback"] == p_cfg["lookback"]
            and st.session_state["sb_require_dual"] == p_cfg["dual"]
        )
        st.button(
            p_cfg["label"],
            key=f"btn_preset_{p_key}",
            on_click=_apply_preset,
            args=(p_key,),
            help=p_cfg["help"],
            type="primary" if is_active else "secondary",
            use_container_width=True,
        )

    target_investor = st.selectbox(
        "주 분석 수급 주체",
        INVESTOR_OPTIONS,
        key="sb_target_investor",
    )

    accum_days = st.slider("누적 수급 계산 기간 N (일)", min_value=1, max_value=60, key="sb_accum_days")
    min_accum_intensity = st.slider("시총 대비 누적 매집 비율 (%)", min_value=0.05, max_value=5.0, step=0.05, key="sb_min_accum_intensity")

    # Z-Score 조건
    min_zscore = st.slider("당일 수급 Z-Score 최소치", min_value=-1.0, max_value=5.0, step=0.1, key="sb_min_zscore")
    zscore_lookback = st.slider("Z-Score 산출 룩백 기간 M (일)", min_value=5, max_value=60, key="sb_zscore_lookback")

    # 양매수 필수 여부
    require_dual = st.checkbox("당일 외인+기관 양매수 필수", key="sb_require_dual")

# ================= MAIN PAGE =================
col_date, col_btn = st.columns([3, 1])

with col_date:
    # 조회 날짜 선택 (기본값: 가장 최근 마감 완료된 실제 거래일)
    default_bday_str = get_nearest_business_day()
    default_date = datetime.datetime.strptime(default_bday_str, "%Y%m%d").date()
    selected_date = st.date_input("스크리닝 기준일", default_date)
    target_date_str = selected_date.strftime("%Y%m%d")

    # 선택된 날짜가 거래소 휴장일인지 검사 및 안내
    actual_target_bday = get_nearest_business_day(target_date_str)
    if not is_krx_trading_day(target_date_str):
        act_date_fmt = datetime.datetime.strptime(actual_target_bday, "%Y%m%d").strftime("%Y-%m-%d")
        st.info(f"💡 선택하신 기준일({selected_date.strftime('%Y-%m-%d')})은 증시 휴장일(공휴일/주말)입니다. 가장 최근 거래일인 **{act_date_fmt}** 데이터로 자동 보정하여 분석합니다.")

with col_btn:
    st.markdown("<br>", unsafe_allow_html=True)
    run_button = st.button("🔍 스크리닝 시작", type="primary", use_container_width=True)

if run_button:
    with st.spinner("캐시 데이터를 로드하고 수급 지표를 분석 중입니다..."):
        try:
            # 휴장일일 경우 직전 실제 거래일로 안전하게 적용
            target_bday = actual_target_bday
            screener = StockScreener(target_date=target_bday, market=market)
            df_result = screener.screen(
                scope=sel_scope,
                min_market_cap_krw=min_mkt_cap * 100000000,
                min_turnover_5d_krw=min_turnover * 100000000,
                accum_days=accum_days,
                target_investor=target_investor,
                min_accum_intensity=min_accum_intensity,
                min_zscore=min_zscore,
                zscore_lookback_days=zscore_lookback,
                require_dual_buy=require_dual
            )
            st.session_state.screened_df = df_result
            st.session_state.screened_investor = target_investor
            st.session_state.screened_market = market
            st.session_state.screened_scope = sel_scope
            st.session_state.screened_date = datetime.datetime.strptime(target_bday, "%Y%m%d").date()
            st.session_state.is_mkt_cap_empty = screener.df_mkt_cap.empty
            st.session_state.was_holiday_adjusted = (actual_target_bday != target_date_str)
            st.session_state.original_date_str = selected_date.strftime("%Y-%m-%d")
        except Exception as e:
            st.error(f"스크리닝 실행 중 에러가 발생했습니다: {e}")

# 스크리닝 결과 표시
if st.session_state.screened_df is not None:
    df_res = st.session_state.screened_df.copy()
    if "시장" in df_res.columns:
        df_res["시장"] = df_res["시장"].replace({"코스피": "KOSPI", "코스닥": "KOSDAQ"})
    if "종가" in df_res.columns and "현재가" not in df_res.columns:
        df_res = df_res.rename(columns={"종가": "현재가"})
    if "시가총액(억)" in df_res.columns and "현재가" in df_res.columns:
        cols = list(df_res.columns)
        idx_marcap = cols.index("시가총액(억)")
        idx_price = cols.index("현재가")
        if idx_price < idx_marcap:
            cols[idx_price], cols[idx_marcap] = cols[idx_marcap], cols[idx_price]
            df_res = df_res[cols]
    current_investor = st.session_state.get("screened_investor", target_investor)
    current_market = st.session_state.get("screened_market", market)
    current_scope = st.session_state.get("screened_scope", sel_scope)
    current_date = st.session_state.get("screened_date", selected_date)
    is_mkt_cap_empty = st.session_state.get("is_mkt_cap_empty", False)
    was_holiday_adjusted = st.session_state.get("was_holiday_adjusted", False)
    original_date_str = st.session_state.get("original_date_str", "")
    
    if was_holiday_adjusted:
        st.info(f"💡 선택하셨던 일자({original_date_str})는 거래소 휴장일이므로, 가장 최근 정상 거래일인 **{current_date.strftime('%Y-%m-%d')}** 기준으로 스크리닝을 진행했습니다.")
        
    if df_res.empty:
        st.markdown(
            f'<div class="section-title" style="display: flex; align-items: center; flex-wrap: wrap; gap: 8px;">'
            f'<span>📋 스크리닝 결과 (총 0개 종목)</span>'
            f'<span class="investor-badge">🎯 주 분석 수급 주체: {current_investor}</span>'
            f'</div>', 
            unsafe_allow_html=True
        )
        if is_mkt_cap_empty:
            st.warning("⚠️ 해당 기준일의 시장 데이터(시가총액/주가)를 가져오지 못했습니다. 사이드바에서 KRX 로그인 상태를 다시 확인하시거나 다른 거래일을 선택해 보세요.")
        else:
            st.info(f"선택하신 주 분석 수급 주체({current_investor}) 조건에 부합하는 종목이 없습니다. 필터 임계치를 조절해 보세요.")
    else:
        # Excel 다운로드 기능 (사전 생성)
        market_suffixes = {
            # 현재 사이드바 UI 선택값 및 내부 매핑값
            "KOSPI": "KS",
            "KOSDAQ": "KQ",
            "ALL": "ALL",
            # 레거시 및 호환용 명칭
            "코스피 (KOSPI)": "KS",
            "코스닥 (KOSDAQ)": "KQ",
            "전체 (ALL)": "ALL",
            "전체 시장 (KOSPI + KOSDAQ)": "KS&KQ"
        }
        raw_market = str(current_market).strip() if current_market else ""
        market_suffix = market_suffixes.get(raw_market)
        if not market_suffix:
            key_upper = raw_market.upper()
            if "KOSPI" in key_upper or "코스피" in raw_market:
                market_suffix = "KS"
            elif "KOSDAQ" in key_upper or "코스닥" in raw_market:
                market_suffix = "KQ"
            else:
                market_suffix = "ALL"
        
        formatted_date = current_date.strftime("%Y-%m-%d")
        excel_filename = f"MajorsNetBuy-{market_suffix}-{formatted_date}.xlsx"
        
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            df_res.to_excel(writer, sheet_name='ScreenerResult', index=True)
            
            worksheet = writer.sheets['ScreenerResult']
            max_row = worksheet.max_row
            max_col = worksheet.max_column
            
            # A1 헤더가 비어있으면 '티커' 명시
            if not worksheet.cell(row=1, column=1).value:
                worksheet.cell(row=1, column=1).value = "티커"

            # 1. 1행 (헤더) 자동 필터 적용 (오름차순/내림차순 토글)
            from openpyxl.utils import get_column_letter
            worksheet.auto_filter.ref = f"A1:{get_column_letter(max_col)}{max_row}"
            
            # 2. 1행 (헤더) 바탕색 및 폰트 설정
            from openpyxl.styles import PatternFill, Font, Alignment
            header_fill = PatternFill(start_color="DCE6F1", end_color="DCE6F1", fill_type="solid")  # 연한 파란색
            header_font = Font(name="Malgun Gothic", bold=True, size=11)
            
            for col_idx in range(1, max_col + 1):
                cell = worksheet.cell(row=1, column=col_idx)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
                
            headers = [str(worksheet.cell(row=1, column=c).value or '').strip() for c in range(1, max_col + 1)]
            
            # 3. 데이터 셀 서식 지정 (A열 6자리 텍스트 유지 & 헤더별 포맷 설정)
            for row_idx in range(2, max_row + 1):
                # A열 (티커) 6자리 텍스트 서식 및 가운데 정렬
                code_cell = worksheet.cell(row=row_idx, column=1)
                code_val = str(code_cell.value or '').strip()
                if code_val.isdigit():
                    code_cell.value = code_val.zfill(6)
                code_cell.number_format = "@"
                code_cell.alignment = Alignment(horizontal="center", vertical="center")

                for col_idx in range(2, max_col + 1):
                    cell = worksheet.cell(row=row_idx, column=col_idx)
                    h_name = headers[col_idx - 1]

                    if h_name in ["시장", "양매수여부"]:
                        cell.alignment = Alignment(horizontal="center", vertical="center")
                    elif h_name in ["종목명"]:
                        cell.alignment = Alignment(horizontal="left", vertical="center")
                    elif h_name == "현재가":
                        cell.alignment = Alignment(horizontal="right", vertical="center")
                        cell.number_format = "#,##0"
                    elif h_name in ["시가총액(억)", "5일평균거래대금(억)"]:
                        cell.alignment = Alignment(horizontal="right", vertical="center")
                        cell.number_format = "#,##0.0"
                    elif any(s in h_name for s in ["대금", "순매수", "강도", "지배력", "ZScore"]):
                        cell.alignment = Alignment(horizontal="right", vertical="center")
                        cell.number_format = "#,##0.00"
                    else:
                        cell.alignment = Alignment(horizontal="right", vertical="center")

            # 4. 열 너비 자동 조절 (동적 기준)
            for col in worksheet.columns:
                max_len = 0
                col_letter = get_column_letter(col[0].column)
                for cell in col:
                    val_str = str(cell.value or '')
                    # 한글 등 멀티바이트 문자는 길이를 2로 가중치 부여
                    byte_len = sum([2 if ord(c) > 127 else 1 for c in val_str])
                    if byte_len > max_len:
                        max_len = byte_len
                worksheet.column_dimensions[col_letter].width = max(max_len + 3, 12)
                
        excel_data = excel_buffer.getvalue()
        
        # 타이틀과 엑셀 다운로드 버튼을 같은 라인에 배치 (다운로드 버튼은 오른쪽 끝에 정렬)
        col_title, col_btn = st.columns([8, 2], vertical_alignment="bottom")
        with col_title:
            st.markdown(
                f'<div class="section-title" style="display: flex; align-items: center; flex-wrap: wrap; gap: 8px;">'
                f'<span>📋 스크리닝 결과 (총 {len(df_res)}개 종목)</span>'
                f'<span class="investor-badge">🎯 주 분석 수급 주체: {current_investor}</span>'
                f'</div>', 
                unsafe_allow_html=True
            )
            st.caption(f"💡 기준일: **{formatted_date}** | 범위: **{current_scope}** | 시장: **{market_suffix}** | 주 분석 수급 주체: **{current_investor}**")
        with col_btn:
            st.download_button(
                label="📥 엑셀 파일 다운로드",
                data=excel_data,
                file_name=excel_filename,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
        
        # 데이터프레임 렌더링
        st.dataframe(df_res, use_container_width=True)
        
        st.markdown("---")
        st.markdown('<div class="section-title"><span>📈</span> 개별 종목 수급 상세 분석 (Plotly 시각화)</div>', unsafe_allow_html=True)
        
        # 종목 선택
        tickers_list = [f"{ticker} | {row['종목명']}" for ticker, row in df_res.iterrows()]
        selected_ticker_str = st.selectbox("수급 흐름을 분석할 종목을 선택하세요", tickers_list)
        
        if selected_ticker_str:
            selected_ticker = selected_ticker_str.split(" | ")[0]
            selected_name = selected_ticker_str.split(" | ")[1]
            
            with st.spinner(f"{selected_name}의 상세 수급 시계열 로딩 중..."):
                # 최근 60 영업일간의 일일 데이터 수집
                # 넉넉하게 90일 전부터 데이터 조회하여 평일(영업일) 기준 60일 분량 슬라이싱
                start_dt = (datetime.datetime.strptime(target_date_str, "%Y%m%d") - datetime.timedelta(days=90)).strftime("%Y%m%d")
                df_series = fetch_daily_net_purchases_series(start_dt, target_date_str, selected_ticker)
                
                if df_series.empty:
                    st.warning("상세 시계열 데이터를 가져오지 못했습니다.")
                else:
                    # 필요한 컬럼만 추출하여 정렬
                    # pykrx의 get_market_trading_value_by_date(detail=True) 반환 컬럼:
                    # ['금융투자', '보험', '투신', '사모', '은행', '기타금융', '연기금', '기관합계', '외국인', '개인', '기타법인', '기타외국인', '전체']
                    # 인덱스는 날짜
                    df_series = df_series.sort_index()
                    
                    # 주가 정보 매핑을 위해 ohlcv 데이터 조회
                    try:
                        from pykrx import stock
                        df_ohlcv = stock.get_market_ohlcv_by_date(start_dt, target_date_str, selected_ticker)
                        df_ohlcv = df_ohlcv.sort_index()
                    except Exception as e:
                        df_ohlcv = pd.DataFrame()
                        st.write(f"주가 데이터 조회 실패: {e}")
                    
                    # 2단 서브플롯 차트 생성 (상단: 주가 및 5대 주체 누적 수급선, 하단: 선택 주체 일별 순매수 양봉/음봉 막대)
                    fig = make_subplots(
                        rows=2, cols=1,
                        shared_xaxes=True,
                        vertical_spacing=0.08,
                        row_heights=[0.62, 0.38],
                        specs=[[{"secondary_y": True}], [{"secondary_y": False}]]
                    )
                    
                    # 1. 주가 일봉 캔들스틱 (상단 좌측 Y축)
                    if not df_ohlcv.empty:
                        fig.add_trace(
                            go.Candlestick(
                                x=df_ohlcv.index,
                                open=df_ohlcv["시가"],
                                high=df_ohlcv["고가"],
                                low=df_ohlcv["저가"],
                                close=df_ohlcv["종가"],
                                name="주가 (일봉)",
                                increasing_line_color="#EF4444",
                                increasing_fillcolor="#EF4444",
                                decreasing_line_color="#3B82F6",
                                decreasing_fillcolor="#3B82F6",
                            ),
                            row=1, col=1,
                            secondary_y=False
                        )
                    
                    # 2. 투자자별 누적 순매수 대금 (상단 우측 Y축, 억 원 단위 변환)
                    investors_to_plot = ["외국인", "연기금", "투신", "사모", "기관합계"]
                    line_colors = {
                        "외국인": "#EF4444",
                        "연기금": "#3B82F6",
                        "투신": "#10B981",
                        "사모": "#F59E0B",
                        "기관합계": "#A855F7"
                    }
                    
                    for inv in investors_to_plot:
                        if inv in df_series.columns:
                            cum_sum = (df_series[inv].cumsum() / 100000000).round(2)
                            fig.add_trace(
                                go.Scatter(
                                    x=df_series.index,
                                    y=cum_sum,
                                    name=f"{inv} 누적(억)",
                                    line=dict(color=line_colors.get(inv, "#94A3B8"), width=1.6),
                                    hovertemplate='%{x}<br>' + f'{inv} 누적: ' + '%{y:,.2f}억 원<extra></extra>'
                                ),
                                row=1, col=1,
                                secondary_y=True
                            )

                    # 3. 선택된 주 분석 수급 주체의 일별 순매수 막대그래프 (하단, 양수: 빨강, 음수: 파랑)
                    if "+" in current_investor:
                        sub_invs = [s.strip() for s in current_investor.split("+")]
                        target_series = df_series[[inv for inv in sub_invs if inv in df_series.columns]].sum(axis=1)
                    else:
                        target_series = df_series[current_investor] if current_investor in df_series.columns else pd.Series(0, index=df_series.index)
                    
                    daily_val_100m = (target_series / 100000000).round(2)
                    bar_colors = np.where(daily_val_100m >= 0, '#EF4444', '#3B82F6')
                    
                    fig.add_trace(
                        go.Bar(
                            x=daily_val_100m.index,
                            y=daily_val_100m,
                            name=f"{current_investor} 일별 순매수",
                            marker_color=bar_colors,
                            opacity=0.85,
                            hovertemplate='%{x}<br>' + f'{current_investor} 순매수: ' + '%{y:,.2f}억 원<extra></extra>'
                        ),
                        row=2, col=1
                    )
                    
                    # 최근 연속 순매수/순매도 일수 계산
                    streak_count = 0
                    streak_badge = ""
                    if not daily_val_100m.empty:
                        vals = daily_val_100m.values
                        last_val = vals[-1]
                        is_pos = (last_val > 0)
                        for v in reversed(vals):
                            if (v > 0) == is_pos and v != 0:
                                streak_count += 1
                            else:
                                break
                        if is_pos:
                            streak_badge = f"<span style='background-color: rgba(239, 68, 68, 0.2); color: #FCA5A5; border: 1px solid #EF4444; padding: 4px 10px; border-radius: 6px; font-weight: 600; font-size: 0.85rem;'>🔥 {current_investor} 최근 {streak_count}일 연속 순매수 중</span>"
                        else:
                            streak_badge = f"<span style='background-color: rgba(59, 130, 246, 0.2); color: #93C5FD; border: 1px solid #3B82F6; padding: 4px 10px; border-radius: 6px; font-weight: 600; font-size: 0.85rem;'>❄️ {current_investor} 최근 {streak_count}일 연속 순매도</span>"

                    # 차트 레이아웃 조정 (고대비 Tailwind Slate 표준 테마)
                    # 제목은 차트 외부 상단 헤더로 분리하여 범례와의 겹침을 원천 방지
                    fig.update_layout(
                        template="plotly_dark",
                        paper_bgcolor=STANDARD_CHART_THEME['paper_bgcolor'],
                        plot_bgcolor=STANDARD_CHART_THEME['plot_bgcolor'],
                        margin=dict(l=20, r=20, t=40, b=20),
                        xaxis=dict(
                            gridcolor="#334155",
                            linecolor="#475569",
                            tickfont=dict(color="#cbd5e1"),
                            rangeslider=dict(visible=False)
                        ),
                        xaxis2=dict(
                            title="날짜",
                            gridcolor="#334155",
                            linecolor="#475569",
                            tickfont=dict(color="#cbd5e1"),
                            rangeslider=dict(visible=False)
                        ),
                        xaxis_rangeslider_visible=False,
                        legend=dict(
                            orientation="h",
                            x=0.5,
                            xanchor="center",
                            y=1.02,
                            yanchor="bottom",
                            bgcolor="rgba(30, 41, 59, 0.85)",
                            bordercolor="#334155",
                            borderwidth=1,
                            font=dict(color="#F8FAFC", size=11)
                        ),
                        hovermode="x unified",
                        height=750
                    )
                    
                    fig.update_yaxes(title_text="주가 (원)", row=1, col=1, secondary_y=False, gridcolor="#334155", linecolor="#475569", tickfont=dict(color="#cbd5e1"))
                    fig.update_yaxes(title_text="누적 순매수 (억 원)", row=1, col=1, secondary_y=True, showgrid=False, linecolor="#475569", tickfont=dict(color="#cbd5e1"))
                    fig.update_yaxes(title_text="일별 순매수 (억 원)", row=2, col=1, gridcolor="#334155", linecolor="#475569", tickfont=dict(color="#cbd5e1"), zeroline=True, zerolinecolor="#64748b", zerolinewidth=1.2)
                    
                    # 주말 및 공휴일 공백 제거 (rangebreaks)
                    chart_index = df_ohlcv.index if not df_ohlcv.empty else df_series.index
                    if len(chart_index) > 1:
                        dt_all = pd.date_range(start=chart_index[0], end=chart_index[-1], freq='B')
                        existing_dates = set(pd.to_datetime(chart_index).normalize())
                        holidays = [d.strftime('%Y-%m-%d') for d in dt_all if d.normalize() not in existing_dates]
                        rbreaks = [dict(bounds=["sat", "mon"])]
                        if holidays:
                            rbreaks.append(dict(values=holidays))
                        fig.update_xaxes(rangebreaks=rbreaks)
                    
                    # 차트 상단 헤더: 종목명 및 수급 분석 타이틀과 연속 매수 뱃지를 분리 배치 (겹침 방지)
                    chart_header_html = (
                        f"<div style='display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; margin: 12px 0 6px 0;'>"
                        f"<div style='font-size: 1.05rem; font-weight: 700; color: #F8FAFC;'>"
                        f"<span>📊</span> {selected_name} ({selected_ticker}) 주가 (일봉 캔들) · 누적 수급 및 {current_investor} 일별 순매수"
                        f"</div>"
                        f"{streak_badge}"
                        f"</div>"
                    )
                    st.markdown(chart_header_html, unsafe_allow_html=True)
                    st.plotly_chart(fig, use_container_width=True)
                    
                    # 당일의 수급 주체별 상세 표 제공
                    st.markdown('<div class="sub-section-title"><span>📊</span> 수급 주체별 당일 순매수 상세</div>', unsafe_allow_html=True)
                    today_data = df_series.iloc[-1]
                    df_today_inv = pd.DataFrame(today_data).rename(columns={today_data.name: "순매수대금(원)"})
                    df_today_inv["순매수대금(억)"] = (df_today_inv["순매수대금(원)"] / 100000000).round(2)
                    st.dataframe(df_today_inv[["순매수대금(억)"]].T, use_container_width=True)

st.markdown("<hr style='border: 0; height: 1px; background-color: #334155; margin: 30px 0 10px 0;'>", unsafe_allow_html=True)
st.markdown(
    "<div style='text-align: center; color: #64748b; font-size: 0.8rem; margin-top: 8px; margin-bottom: 24px; line-height: 1.6;'>"
    "⚠️ 본 서비스에서 제공하는 모든 정보는 투자 참고용이며, 투자의 최종 결정과 책임은 투자자 본인에게 있습니다."
    "</div>",
    unsafe_allow_html=True
)
