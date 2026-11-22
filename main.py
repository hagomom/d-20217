import os
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    r2_score,
    mean_squared_error,
    mean_absolute_error,
    mean_absolute_percentage_error,
)

# ---------------------------------------------------------
# 1. 페이지 기본 설정
# ---------------------------------------------------------
st.set_page_config(
    page_title="다이아몬드 가격 예측 & 데이터 탐색기",
    page_icon="💎",
    layout="wide",
)

# ---------------------------------------------------------
# 2. 데이터 로드 및 모델 학습 (캐싱 적용)
# ---------------------------------------------------------
def find_file(filename: str):
    """루트 폴더 또는 data/ 하위 폴더에서 CSV 파일을 자동으로 찾습니다."""
    for path in [filename, os.path.join("data", filename)]:
        if os.path.exists(path):
            return path
    return None


@st.cache_data
def load_all_available_datasets():
    datasets = {}
    file_map = {
        "원본 데이터 (diamonds.csv)": "diamonds.csv",
        "전처리 최종 데이터 (diamonds_final_linear_regression.csv)": "diamonds_final_linear_regression.csv",
        "학습 데이터 80% (train.csv)": "train.csv",
        "테스트 데이터 20% (test.csv)": "test.csv",
    }
    for label, fname in file_map.items():
        found = find_file(fname)
        if found is not None:
            datasets[label] = pd.read_csv(found)
    return datasets


@st.cache_resource
def train_and_evaluate(datasets: dict):
    train_key = "학습 데이터 80% (train.csv)"
    test_key = "테스트 데이터 20% (test.csv)"
    final_key = "전처리 최종 데이터 (diamonds_final_linear_regression.csv)"

    if train_key in datasets and test_key in datasets:
        df_train = datasets[train_key]
        df_test = datasets[test_key]
        X_train = df_train.drop(columns=["log_price"])
        y_train = df_train["log_price"]
        X_test = df_test.drop(columns=["log_price"])
        y_test = df_test["log_price"]
    elif final_key in datasets:
        df_final = datasets[final_key]
        X = df_final.drop(columns=["log_price"])
        y = df_final["log_price"]
        price_bins = pd.qcut(y, q=10, labels=False)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.20, random_state=42, stratify=price_bins
        )
    else:
        return None

    model = LinearRegression()
    model.fit(X_train, y_train)

    y_pred_log = model.predict(X_test)
    y_pred_usd = np.exp(y_pred_log)
    y_test_usd = np.exp(y_test)

    metrics = {
        "log_r2": r2_score(y_test, y_pred_log),
        "usd_r2": r2_score(y_test_usd, y_pred_usd),
        "usd_rmse": float(np.sqrt(mean_squared_error(y_test_usd, y_pred_usd))),
        "usd_mae": float(mean_absolute_error(y_test_usd, y_pred_usd)),
        "mape": float(mean_absolute_percentage_error(y_test_usd, y_pred_usd) * 100),
        "train_n": len(X_train),
        "test_n": len(X_test),
    }

    eval_df = pd.DataFrame({
        "actual_log": y_test.values,
        "pred_log": y_pred_log,
        "residual_log": y_test.values - y_pred_log,
        "actual_usd": y_test_usd.values,
        "pred_usd": y_pred_usd,
    })

    coef_df = pd.DataFrame({
        "feature": X_train.columns,
        "coef": model.coef_,
    })

    return model, list(X_train.columns), metrics, eval_df, coef_df


datasets = load_all_available_datasets()
train_result = train_and_evaluate(datasets)

if train_result is None:
    st.error(
        "학습용 데이터 파일을 찾을 수 없습니다. GitHub 저장소에 `train.csv`와 `test.csv` "
        "(또는 `diamonds_final_linear_regression.csv`)를 업로드해 주세요."
    )
    st.stop()

model, feature_cols, metrics, eval_df, coef_df = train_result

# ---------------------------------------------------------
# 3. 상단 헤더 및 핵심 성과 요약
# ---------------------------------------------------------
st.title("💎 다이아몬드 데이터 탐색 & 선형 회귀 가격 예측 웹앱")
st.markdown(
    "GitHub 저장소에 업로드된 **다이아몬드 데이터셋**을 직접 조회·필터링하고, "
    "**8:2 층화 분할(Stratified Split) 선형 회귀 모델**의 분석 결과와 실시간 가격 예측을 체험할 수 있습니다."
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("학습 / 테스트 표본 수", f"{metrics['train_n']:,} / {metrics['test_n']:,}건", "8:2 가격 분위수 층화 분할")
c2.metric("Log 공간 설명력 (R²)", f"{metrics['log_r2']:.4f}", f"달러 복원 R² {metrics['usd_r2']:.4f}")
c3.metric("평균 절대 오차 (MAE)", f"${metrics['usd_mae']:,.2f}", f"RMSE ${metrics['usd_rmse']:,.2f}")
c4.metric("평균 오차율 (MAPE)", f"{metrics['mape']:.2f}%", "전 가격대 균일 오차율")

st.divider()

# ---------------------------------------------------------
# 4. 3개 메인 탭 구성 (데이터 구경 / 실시간 예측 / 분석 리포트)
# ---------------------------------------------------------
tab_explore, tab_predict, tab_report = st.tabs([
    "📂 데이터셋 구경하기 (Explorer)",
    "💰 실시간 다이아몬드 가격 예측",
    "📊 모델 성능 & 회귀 계수 분석",
])

# === TAB 1: 데이터셋 구경하기 ===
with tab_explore:
    st.subheader("1. GitHub 저장소 내 데이터셋 조회 및 필터링")
    selected_label = st.radio(
        "구경할 데이터 파일을 선택하세요:",
        options=list(datasets.keys()),
        horizontal=True,
    )
    current_df = datasets[selected_label]

    if selected_label.startswith("원본 데이터"):
        st.info("💡 **원본 데이터 (`diamonds.csv`)**: 캐럿, 4C 등급, 물리적 치수(`x, y, z`), 실제 시장 가격(`price`)이 담긴 초기 데이터입니다.")
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            carat_range = st.slider(
                "캐럿(Carat) 범위",
                float(current_df["carat"].min()),
                float(current_df["carat"].max()),
                (0.2, 2.5),
                step=0.05,
            )
        with f2:
            sel_cut = st.multiselect(
                "컷 등급 (Cut)",
                options=["Fair", "Good", "Very Good", "Premium", "Ideal"],
                default=["Fair", "Good", "Very Good", "Premium", "Ideal"],
            )
        with f3:
            sel_color = st.multiselect(
                "색상 등급 (Color: D최상 ~ J최하)",
                options=["D", "E", "F", "G", "H", "I", "J"],
                default=["D", "E", "F", "G", "H", "I", "J"],
            )
        with f4:
            sel_clarity = st.multiselect(
                "투명도 (Clarity: IF최상 ~ I1최하)",
                options=["IF", "VVS1", "VVS2", "VS1", "VS2", "SI1", "SI2", "I1"],
                default=["IF", "VVS1", "VVS2", "VS1", "VS2", "SI1", "SI2", "I1"],
            )

        view_df = current_df[
            (current_df["carat"].between(carat_range[0], carat_range[1]))
            & (current_df["cut"].isin(sel_cut))
            & (current_df["color"].isin(sel_color))
            & (current_df["clarity"].isin(sel_clarity))
        ]
        st.write(f"🔎 필터링 결과: **{len(view_df):,}행** (전체 {len(current_df):,}행 중 {len(view_df)/len(current_df)*100:.1f}%)")
    else:
        st.success(
            "✅ **전처리 완료 데이터**: 이상치·중복 168행 제거, 원-핫 인코딩(`drop_first=True`), "
            "다중공선성 변수(`x, y, z`) 제거, 자연로그 변환(`log_carat`, `log_price`)이 적용된 상태입니다."
        )
        n_rows = st.slider("표시할 최대 행 수", min_value=10, max_value=1000, value=100, step=10)
        view_df = current_df.head(n_rows)
        st.write(f"🔎 전체 **{len(current_df):,}행 × {current_df.shape[1]}열** 중 상위 {len(view_df):,}행을 표시합니다.")

    st.dataframe(view_df.head(500), use_container_width=True, height=380)

    with st.expander("📊 기초 통계량 요약 (describe) 보기"):
        st.dataframe(view_df.describe().round(4), use_container_width=True)

    st.download_button(
        label="📥 현재 조회 중인 데이터 CSV 다운로드",
        data=view_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="diamonds_exported.csv",
        mime="text/csv",
    )

# === TAB 2: 실시간 가격 예측기 ===
with tab_predict:
    st.subheader("2. 다이아몬드 스펙 입력 및 적정 가격 예측")
    col_in, col_out = st.columns([1.1, 1])

    with col_in:
        in_carat = st.number_input("무게 (Carat)", min_value=0.20, max_value=5.00, value=1.00, step=0.05)
        in_cut = st.select_slider(
            "컷 등급 (Cut: Fair → Ideal)",
            options=["Fair", "Good", "Very Good", "Premium", "Ideal"],
            value="Ideal",
        )
        in_color = st.select_slider(
            "색상 등급 (Color: J → D)",
            options=["J", "I", "H", "G", "F", "E", "D"],
            value="G",
        )
        in_clarity = st.select_slider(
            "투명도 등급 (Clarity: I1 → IF)",
            options=["I1", "SI2", "SI1", "VS2", "VS1", "VVS2", "VVS1", "IF"],
            value="VS2",
        )
        sub1, sub2 = st.columns(2)
        with sub1:
            in_depth = st.number_input("깊이 비율 (Depth %)", min_value=43.0, max_value=79.0, value=61.8, step=0.1)
        with sub2:
            in_table = st.number_input("상단 너비 비율 (Table %)", min_value=43.0, max_value=95.0, value=57.0, step=0.5)
        fx_rate = st.number_input("적용 환율 (원 / 1 USD)", min_value=1000, max_value=2000, value=1400, step=10)

    input_row = {col: 0.0 for col in feature_cols}
    input_row["log_carat"] = np.log(in_carat)
    input_row["depth"] = in_depth
    input_row["table"] = in_table
    for dummy_col in [f"cut_{in_cut}", f"color_{in_color}", f"clarity_{in_clarity}"]:
        if dummy_col in input_row:
            input_row[dummy_col] = 1.0

    X_input = pd.DataFrame([input_row])[feature_cols]
    pred_usd = float(np.exp(model.predict(X_input)[0]))
    pred_krw = pred_usd * fx_rate

    base_row = {col: 0.0 for col in feature_cols}
    base_row["log_carat"] = np.log(in_carat)
    base_row["depth"] = in_depth
    base_row["table"] = in_table
    base_usd = float(np.exp(model.predict(pd.DataFrame([base_row])[feature_cols])[0]))
    multiplier = pred_usd / base_usd

    with col_out:
        st.markdown("### 🎯 모델 예측 결과")
        st.metric(
            label=f"예측 시장 가격 ({in_carat:.2f}ct · {in_cut} · {in_color} · {in_clarity})",
            value=f"${pred_usd:,.2f}",
            delta=f"약 {pred_krw:,.0f} 원 (환율 {fx_rate:,}원 기준)",
        )
        st.info(
            f"📌 **등급 프리미엄 분석:**\n"
            f"- 동일 무게({in_carat:.2f}ct) 최하 등급(`Fair · J · I1`) 기준 가격: **${base_usd:,.2f}**\n"
            f"- 선택 등급(`{in_cut} · {in_color} · {in_clarity}`) 적용 시 가치가 **{multiplier:.2f}배 (+{(multiplier-1)*100:.1f}%)** 상승합니다.\n"
            f"- 모델 평균 오차율(±10.4%) 감안 적정 시세 범위: **${pred_usd*0.896:,.0f} ~ ${pred_usd*1.104:,.0f}**"
        )

# === TAB 3: 모델 성능 & 회귀 계수 분석 리포트 ===
with tab_report:
    st.subheader("3. 테스트셋 예측 정확도 및 등급별 가격 상승 기여도")
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        sample_eval = eval_df.sample(n=min(1500, len(eval_df)), random_state=42)
        fig_scatter = px.scatter(
            sample_eval,
            x="actual_log",
            y="pred_log",
            opacity=0.45,
            labels={"actual_log": "실제 Log(Price)", "pred_log": "예측 Log(Price)"},
            title=f"실제값 vs 예측값 비교 (Test Log R² = {metrics['log_r2']:.4f})",
        )
        min_val = float(min(sample_eval["actual_log"].min(), sample_eval["pred_log"].min()))
        max_val = float(max(sample_eval["actual_log"].max(), sample_eval["pred_log"].max()))
        fig_scatter.add_trace(
            go.Scatter(
                x=[min_val, max_val],
                y=[min_val, max_val],
                mode="lines",
                name="이상적 예측선 (y = x)",
                line=dict(color="red", dash="dash"),
            )
        )
        st.plotly_chart(fig_scatter, use_container_width=True)

    with chart_col2:
        qual_df = coef_df[coef_df["feature"].str.startswith(("cut_", "color_", "clarity_"))].copy()
        qual_df["lift_pct"] = (np.exp(qual_df["coef"]) - 1) * 100
        qual_df["category"] = qual_df["feature"].apply(
            lambda x: "컷 (vs Fair)" if x.startswith("cut_")
            else ("색상 (vs J)" if x.startswith("color_") else "투명도 (vs I1)")
        )
        fig_bar = px.bar(
            qual_df,
            x="lift_pct",
            y="feature",
            color="category",
            orientation="h",
            text=qual_df["lift_pct"].map(lambda v: f"+{v:.1f}%"),
            labels={"lift_pct": "기준 등급 대비 가격 상승률 (%)", "feature": "등급 변수", "category": "평가 항목"},
            title="품질 등급별 실제 가격 상승 효과 (%)",
        )
        fig_bar.update_traces(textposition="outside")
        fig_bar.update_layout(yaxis={"categoryorder": "total ascending"}, height=520)
        st.plotly_chart(fig_bar, use_container_width=True)

    with st.expander("📋 전체 20개 변수 회귀 계수 상세 표 보기"):
        display_coef = coef_df.copy()
        display_coef["가격 변화율 (%)"] = np.where(
            display_coef["feature"] == "log_carat",
            np.nan,
            (np.exp(display_coef["coef"]) - 1) * 100,
        )
        st.dataframe(display_coef.round(4), use_container_width=True)
