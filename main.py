import streamlit as st
import pandas as pd
import plotly.express as px

# 1. 페이지 설정
st.set_page_config(page_title="학생 성취도 분석 대시보드", layout="wide")
st.title("📊 학생 성취도 분석 대시보드")
st.markdown("학생들의 인구통계학적 배경 및 환경 요인이 시험 점수에 미치는 영향을 분석한 결과입니다.")

# 2. 데이터 불러오기 (캐싱하여 속도 향상)
@st.cache_data
def load_data():
    # 데이터 파일명은 상황에 맞게 수정하세요
    return pd.read_csv('StudentsPerformance.csv')

try:
    df = load_data()
    # 분석을 위한 파생 변수 추가 (총점 및 평균 점수)
    df['total score'] = df['math score'] + df['reading score'] + df['writing score']
    df['average score'] = round(df['total score'] / 3, 2)
except FileNotFoundError:
    st.error("데이터 파일을 찾을 수 없습니다. 'StudentsPerformance.csv' 파일이 'main.py'와 같은 폴더에 있는지 확인해주세요.")
    st.stop()

# 3. 사이드바 - 필터링 옵션
st.sidebar.header("🔍 데이터 필터링")
gender_filter = st.sidebar.multiselect(
    "성별 (Gender)", 
    options=df['gender'].unique(), 
    default=df['gender'].unique()
)
lunch_filter = st.sidebar.multiselect(
    "점심 식사 유형 (Lunch)", 
    options=df['lunch'].unique(), 
    default=df['lunch'].unique()
)

# 필터 적용
filtered_df = df[(df['gender'].isin(gender_filter)) & (df['lunch'].isin(lunch_filter))]

# 4. 핵심 요약 지표 (KPI)
st.subheader("💡 핵심 요약 지표")
col1, col2, col3, col4 = st.columns(4)
col1.metric("총 학생 수", f"{len(filtered_df)} 명")
col2.metric("평균 수학 점수", f"{filtered_df['math score'].mean():.1f} 점")
col3.metric("평균 읽기 점수", f"{filtered_df['reading score'].mean():.1f} 점")
col4.metric("평균 쓰기 점수", f"{filtered_df['writing score'].mean():.1f} 점")

st.divider()

# 5. 시각화 섹션
col_chart1, col_chart2 = st.columns(2)

with col_chart1:
    st.subheader("📌 시험 대비 과정 수료 여부에 따른 점수")
    # 그룹화 연산 및 데이터 변환 (Melt)
    prep_scores = filtered_df.groupby('test preparation course')[['math score', 'reading score', 'writing score']].mean().reset_index()
    prep_melt = prep_scores.melt(id_vars='test preparation course', var_name='Subject', value_name='Average Score')
    
    fig1 = px.bar(prep_melt, x='test preparation course', y='Average Score', color='Subject', barmode='group',
                  labels={'test preparation course': '시험 대비 과정', 'Average Score': '평균 점수'},
                  title="수료(completed) vs 미수료(none) 비교")
    st.plotly_chart(fig1, use_container_width=True)

with col_chart2:
    st.subheader("📌 경제적 수준(점심 유형)과 전체 평균 점수 분포")
    fig2 = px.box(filtered_df, x='lunch', y='average score', color='gender', 
                  labels={'lunch': '점심 식사 유형', 'average score': '총 평균 점수'},
                  title="Standard(일반) vs Free/Reduced(할인/무료) 비교")
    st.plotly_chart(fig2, use_container_width=True)

st.divider()

st.subheader("📌 부모님 교육 수준에 따른 수학/읽기 점수 분포")
fig3 = px.scatter(filtered_df, x='math score', y='reading score', color='parental level of education', 
                  hover_data=['gender', 'lunch', 'test preparation course'],
                  labels={'math score': '수학 점수', 'reading score': '읽기 점수', 'parental level of education': '부모님 교육 수준'},
                  title="수학 점수와 읽기 점수의 산점도")
st.plotly_chart(fig3, use_container_width=True)

# 6. 원본 데이터 테이블 확인
with st.expander("원본 데이터 확인 (클릭하여 펼치기)"):
    st.dataframe(filtered_df, use_container_width=True)
