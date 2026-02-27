import streamlit as st
import pandas as pd
import sqlite3
import os
import plotly.express as px
import plotly.graph_objects as go
import re

# 페이지 설정
st.set_page_config(page_title="서울 Airbnb 심층 EDA 대시보드", layout="wide", initial_sidebar_state="expanded")

# 커스텀 CSS로 프리미엄 디자인 적용
st.markdown("""
    <style>
    .main {
        background-color: #f8f9fa;
    }
    .stMetric {
        background-color: #ffffff;
        padding: 20px;
        border-radius: 10px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.05);
    }
    h1, h2, h3 {
        color: #FF5A5F;
    }
    </style>
    """, unsafe_allow_html=True)

@st.cache_data
def load_and_preprocess_data():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    db_path = os.path.join(base_dir, 'airbnb_scraping_seoul.db')
    
    if not os.path.exists(db_path):
        return pd.DataFrame()
        
    conn = sqlite3.connect(db_path)
    df = pd.read_sql("SELECT * FROM stays", conn)
    conn.close()
    
    # 1. 가격 전처리 (₩ 제거 및 숫자 변환)
    def clean_price(price_str):
        if pd.isna(price_str): return 0
        digits = re.sub(r'[^0-9]', '', str(price_str))
        return int(digits) if digits else 0
    df['price_numeric'] = df['price'].apply(clean_price)
    
    # 2. 평점 전처리
    def clean_rating(rating_str):
        if pd.isna(rating_str) or not rating_str: return 0.0
        match = re.search(r'([0-9.]+)', str(rating_str))
        return float(match.group(1)) if match else 0.0
    df['rating_numeric'] = df['avg_rating'].apply(clean_rating)
    
    # 3. 리뷰 수 추출
    def extract_reviews(rating_str):
        if pd.isna(rating_str) or not rating_str: return 0
        match = re.search(r'\((\d+)\)', str(rating_str))
        return int(match.group(1)) if match else 0
    df['review_count'] = df['avg_rating'].apply(extract_reviews)
    
    # 4. 지역 키워드 추출 (간이)
    seoul_gu = ['강남', '강동', '강북', '강서', '관악', '광진', '구로', '금천', '노원', '도봉', '동대문', '동작', '마포', '서대문', '서초', '성동', '성북', '송파', '양천', '영등포', '용산', '은평', '종로', '중구', '중랑', '이태원', '명동', '홍대', '잠실', '신촌']
    def get_region(text):
        if not text: return "기타"
        for gu in seoul_gu:
            if gu in text: return gu
        return "기타"
    df['region'] = df['subtitle'].apply(get_region)
    
    # 5. 숙소 필터링 (가격 0원 제외)
    df = df[df['price_numeric'] > 0]
    
    return df

df = load_and_preprocess_data()

# 사이드바 설정
st.sidebar.image("https://upload.wikimedia.org/wikipedia/commons/thumb/6/69/Airbnb_Logo_B%C3%A9lo.svg/2560px-Airbnb_Logo_B%C3%A9lo.svg.png", width=150)
st.sidebar.title("EDA 필터박스")

if not df.empty:
    # 필터
    selected_regions = st.sidebar.multiselect("분석 지역 선택", options=sorted(df['region'].unique()), default=df['region'].unique())
    price_range = st.sidebar.slider("가격대 선택 (₩)", int(df['price_numeric'].min()), int(df['price_numeric'].max()), (int(df['price_numeric'].min()), int(df['price_numeric'].max())))
    
    filtered_df = df[
        (df['region'].isin(selected_regions)) &
        (df['price_numeric'] >= price_range[0]) &
        (df['price_numeric'] <= price_range[1])
    ]

    # 대시보드 레이아웃
    st.title("📊 서울 Airbnb 상세 탐색적 데이터 분석 (EDA)")
    st.markdown(f"**수집된 총 {len(df)}건의 데이터 중 {len(filtered_df)}건을 분석 중입니다.**")
    
    # Key Metrics
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric("평균 1박 요금", f"₩{int(filtered_df['price_numeric'].mean()):,}")
    with m2:
        st.metric("가장 비싼 숙소", f"₩{filtered_df['price_numeric'].max():,}")
    with m3:
        st.metric("평균 평점", f"{filtered_df['rating_numeric'].mean():.2f}")
    with m4:
        st.metric("가장 많은 리뷰", f"{filtered_df['review_count'].max()}개")

    st.divider()

    # 가격 분석 섹션
    st.header("1. 가격(Price) 분석")
    c1, c2 = st.columns([1, 1])
    with c1:
        fig_hist = px.histogram(filtered_df, x="price_numeric", nbins=50, title="가격 분포 히스토그램",
                               labels={'price_numeric': '가격 (₩)'}, color_discrete_sequence=['#FF5A5F'], marginal="box")
        st.plotly_chart(fig_hist, use_container_width=True)
    with c2:
        fig_region_price = px.box(filtered_df, x="region", y="price_numeric", title="지역별 가격 분포 (Box Plot)",
                                 labels={'price_numeric': '가격 (₩)', 'region': '지역'}, color="region")
        st.plotly_chart(fig_region_price, use_container_width=True)

    st.divider()

    # 상관관계 분석 섹션
    st.header("2. 평점(Rating) 및 리뷰(Review) 상관관계")
    c3, c4 = st.columns([1, 1])
    with c3:
        fig_scatter = px.scatter(filtered_df, x="price_numeric", y="rating_numeric", size="review_count", color="region",
                                 hover_name="subtitle", title="가격 vs 평점 (원 크기: 리뷰 수)",
                                 labels={'price_numeric': '가격 (₩)', 'rating_numeric': '평점'})
        st.plotly_chart(fig_scatter, use_container_width=True)
    with c4:
        # 리뷰 수 분포
        fig_reviews = px.violin(filtered_df, y="review_count", box=True, points="all", title="수집된 숙소 리뷰 수 분포",
                               labels={'review_count': '리뷰 수'}, color_discrete_sequence=['#00A699'])
        st.plotly_chart(fig_reviews, use_container_width=True)

    st.divider()

    # 지역별 통계 리포트
    st.header("3. 지역별 통계 요약")
    region_stats = filtered_df.groupby('region').agg({
        'price_numeric': ['count', 'mean', 'median', 'max'],
        'rating_numeric': 'mean',
        'review_count': 'sum'
    }).reset_index()
    region_stats.columns = ['지역', '숙소 수', '평균 가격', '중간 가격', '최고 가격', '평균 평점', '총 리뷰 수']
    st.dataframe(region_stats.sort_values(by='숙소 수', ascending=False), use_container_width=True)

    # 데이터 익스플로러
    st.header("4. 데이터 익스플로러")
    st.markdown("전체 데이터를 확인하고 파일로 다운로드할 수 있습니다.")
    st.dataframe(filtered_df[['title', 'subtitle', 'avg_rating', 'price', 'region', 'price_numeric', 'rating_numeric', 'review_count']], use_container_width=True)
    
    csv = filtered_df.to_csv(index=False).encode('utf-8-sig')
    st.download_button("결과 데이터를 CSV로 다운로드", csv, "airbnb_eda_result.csv", "text/csv", key='download-csv')

else:
    st.error("데이터를 불러올 수 없거나 필터 조건에 맞는 데이터가 없습니다.")

st.markdown("---")
st.caption("Seoul Airbnb Data EDA Dashboard | Build with Streamlit & Plotly")
