import os
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    mean_absolute_error,
    mean_absolute_percentage_error,
    r2_score,
    root_mean_squared_error,
)
from sklearn.model_selection import train_test_split

# ---------------------------------------------------------
# 1. 페이지 기본 설정
# ---------------------------------------------------------
st.set_page_config(
    page_title="다이아몬드 가격 예측 & 데이터 분석 웹앱",
    page_icon="💎",
    layout="wide",
)


# ---------------------------------------------------------
# 2. 경로 탐색 및 데이터 로드
# ---------------------------------------------------------
def find_file(filename: str):
    """저장소 루트 또는 data/ 하위 폴더에서 파일 경로를 자동으로 탐색합니다."""
    for candidate in [filename, os.path.join("data", filename)]:
        if os.path.exists(candidate):
            return candidate
    return None


@st.cache_data
def load_available_datasets():
    datasets = {}
    file_specs = [
        ("원본 데이터 (diamonds.csv)", "diamonds.csv"),
        ("전처리 최종 데이터 (diamonds_final_linear_regression.csv)", "diamonds_final_linear_regression.csv"),
        ("학습 데이터 80% (train.csv)", "train.csv"),
        ("테스트 데이터 20% (test.csv)", "test.csv"),
    ]
    for label, fname in file_specs:
        path = find_file(fname)
        if path is not None:
            datasets[label] = pd.read_csv(path)
    return datasets


@st.cache_resource
def train_and_evaluate(datasets: dict):
    train_key = "학습 데이터 80% (train.csv)"
    test_key = "테스트 데이터 20% (test.csv)"
    final_key = "전처리 최종 데이터 (diamonds_final_linear_regression.csv)"

    if train_key in datasets and test_key in datasets:
        train_df = datasets[train_key]
        test_df = datasets[test_key]
        X_train = train_df.drop(columns=["log_price"])
        y_train = train_df["log_price"]
        X_test = test_df.drop(columns=["log_price"])
        y_test = test_df["log_price"]
        split_source = "GitHub에 업로드된 train.csv(80%) / test.csv(20%) 직접 사용"
    elif final_key in datasets:
        df_final = datasets[final_key]
        X = df_final.drop(columns=["log_price"])
        y = df_final["log_price"]
        price_bins = pd.qcut(y, q=10, labels=False)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.20, random_state=42, stratify=price_bins
        )
        split_source = "diamonds_final_linear_regression.csv에서 8:2 층화 분할 자동 수행"
    else:
        raise FileNotFoundError(
            "학습용 데이터(train.csv & test.csv 또는 diamonds_final_linear_regression.csv)를 찾을 수 없습니다."
        )

    model = LinearRegression()
    model.fit(X_train, y_train)

    y_pred_log = model.predict(X_test)
    y_pred_usd = np.exp(y_pred_log)
    y_test_usd = np.exp(y_test)

    metrics = {
        "log_r2": float(r2_score(y_test, y_pred_log)),
        "usd_r2": float(r2_score(y_test_usd, y_pred_usd)),
        "usd_rmse": float(root_mean_squared_error(y_test_usd, y_pred_usd)),
        "usd_mae": float(mean_absolute_error(y_test_usd, y_pred_usd)),
        "mape": float(mean_absolute_percentage_error(y_test_usd, y_pred_usd) * 100),
        "train_n": len(X_train),
        "test_n": len(X_test),
        "split_source": split_source,
    }

    eval_df = pd.DataFrame(
        {
            "actual_log": y_test.values,
            "pred_log": y_pred_log,
            "actual_usd": y_test_usd.values,
            "pred_usd": y_pred_usd,
        }
    )

    coef_df = pd.DataFrame(
        {
            "변수명": list(X_train.columns),
            "회귀계수(Log)": model.coef_,
        }
    )
    coef_df["가격변화율(%)"] = np.where(
        coef_df["변수명"].isin(["log_carat", "depth", "table"]),
        np.nan,
        (np.exp(coef_df["회귀계수(Log)"]) - 1) * 100,
    )

    return model, list(X_train.columns), metrics, eval_df, coef_df


datasets = load_available_datasets()
if not datasets:
    st.error("GitHub 저장소에서 CSV 데이터 파일을 찾을 수 없습니다. CSV 파일을 업로드해 주세요.")
    st.stop()

model, feature_cols, metrics, eval_df, coef_df = train_and_evaluate(datasets)

# ---------------------------------------------------------
# 3. 상단 타이틀 및 핵심 성과 지표
# ---------------------------------------------------------
st.title("💎 다이아몬드 데이터 탐색 & 선형 회귀 가격 예측 웹앱")
st.caption(f"데이터 분할 방식: {metrics['split_source']}")

m1, m2, m3, m4 = st.columns(4)
m1.metric("학습 / 테스트 표본 수", f"{metrics['train_n']:,} / {metrics['test_n']:,}행", "8 : 2 층화 분할")
m2.metric("Log 결정계수 (R²)", f"{metrics['log_r2']:.4f}", f"USD 복원 R² {metrics['usd_r2']:.4f}")
m3.metric("실제 달러 RMSE", f"${metrics['usd_rmse']:,.2f}", f"MAE ${metrics['usd_mae']:,.2f}")
m4.metric("평균 오차율 (MAPE)", f"{metrics['mape']:.2f}%", "전 가격대 균일 오차")

st.divider()

# ---------------------------------------------------------
# 4. 4개 메인 탭 구성
# ---------------------------------------------------------
tab_explore, tab_prep, tab_predict, tab_report = st.tabs(
    [
        "📂 데이터셋 구경하기",
        "🛠️ 상세 전처리 과정",
        "💰 실시간 가격 예측기",
        "📊 모델 평가 & 회귀 계수",
    ]
)

# === TAB 1: 데이터셋 구경하기 ===
with tab_explore:
    st.subheader("GitHub에 업로드된 데이터셋 직접 조회 및 필터링")
    selected_label = st.radio(
        "구경할 데이터셋을 선택하세요:",
        options=list(datasets.keys()),
        horizontal=True,
    )
    current_df = datasets[selected_label]

    if "diamonds.csv" in selected_label:
        st.info("원본 데이터의 캐럿(Carat) 및 4C 등급 조건을 조합해 실제 다이아몬드 시세를 조회해 보세요.")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            carat_range = st.slider(
                "캐럿(Carat) 범위",
                float(current_df["carat"].min()),
                float(current_df["carat"].max()),
                (0.2, 2.5),
                step=0.05,
            )
        with c2:
            cut_opts = ["Fair", "Good", "Very Good", "Premium", "Ideal"]
            sel_cut = st.multiselect("컷 (Cut)", cut_opts, default=cut_opts)
        with c3:
            color_opts = ["D", "E", "F", "G", "H", "I", "J"]
            sel_color = st.multiselect("색상 (Color: D최상~J최하)", color_opts, default=color_opts)
        with c4:
            clarity_opts = ["IF", "VVS1", "VVS2", "VS1", "VS2", "SI1", "SI2", "I1"]
            sel_clarity = st.multiselect("투명도 (Clarity: IF최상~I1최하)", clarity_opts, default=clarity_opts)

        view_df = current_df[
            (current_df["carat"].between(carat_range[0], carat_range[1]))
            & (current_df["cut"].isin(sel_cut))
            & (current_df["color"].isin(sel_color))
            & (current_df["clarity"].isin(sel_clarity))
        ]
        st.write(f"🔎 필터링 결과: **{len(view_df):,}건** / 전체 {len(current_df):,}건")
    else:
        st.success(
            "중복·이상치 제거, 순서형 범주 원-핫 인코딩(`drop_first=True`), 다중공선성 변수(`x, y, z`) 제거 및 "
            "`log_carat`·`log_price` 자연로그 변환이 완료된 모델링 데이터셋입니다."
        )
        max_rows = st.slider("표시할 최대 행 수", min_value=20, max_value=1000, value=100, step=20)
        view_df = current_df.head(max_rows)
        st.write(f"📋 전체 **{len(current_df):,}행 × {current_df.shape[1]}열** 중 상위 {len(view_df):,}행 표시")

    st.dataframe(view_df.head(500), use_container_width=True, height=380)

    with st.expander("📊 선택한 데이터셋의 기초 통계량 (describe) 보기"):
        st.dataframe(current_df.describe().round(4), use_container_width=True)

    csv_download = view_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="📥 현재 조회 중인 데이터 CSV 다운로드",
        data=csv_download,
        file_name="selected_diamonds_data.csv",
        mime="text/csv",
    )

# === TAB 2: 상세 전처리 과정 ===
with tab_prep:
    st.subheader("선형 회귀 최적화를 위한 6단계 데이터 전처리 파이프라인")
    st.markdown(
        "원본 `diamonds.csv`(**53,940행 × 10열**)를 다중 선형 회귀(OLS) 가정에 부합하도록 정제·변환하여 "
        "최종 모델링 데이터(**53,772행 × 21열**) 및 **8:2 층화 분할(`train.csv` / `test.csv`)**을 구축한 상세 기록입니다."
    )

    prep_steps_df = pd.DataFrame(
        [
            {
                "단계": "0단계 (원본)",
                "작업 내용": "원본 데이터 로드 (diamonds.csv)",
                "처리 기준 및 방법": "결측치(NaN) 없음 확인 후 수치형 7열·범주형 3열 구조 점검",
                "제거/변화": "-",
                "데이터 크기": "53,940행 × 10열",
            },
            {
                "단계": "1단계 (정제)",
                "작업 내용": "완전 중복 행 제거",
                "처리 기준 및 방법": "모든 열 값이 100% 동일한 중복 관측치 제거 (keep='first')",
                "제거/변화": "-146행 제거",
                "데이터 크기": "53,794행 × 10열",
            },
            {
                "단계": "2단계 (정제)",
                "작업 내용": "물리적 치수 0값 오류 제거",
                "처리 기준 및 방법": "가로(x), 세로(y), 깊이(z) 중 하나라도 0 mm인 측정 누락 데이터 제외",
                "제거/변화": "-19행 제거",
                "데이터 크기": "53,775행 × 10열",
            },
            {
                "단계": "3단계 (정제)",
                "작업 내용": "극단적 치수 입력 이상치 제거",
                "처리 기준 및 방법": "소수점 오기로 판단되는 비정상 치수(y > 20mm 또는 z > 20mm) 제외",
                "제거/변화": "-3행 제거",
                "데이터 크기": "53,772행 × 10열",
            },
            {
                "단계": "4단계 (인코딩)",
                "작업 내용": "순서형 4C 등급 원-핫 인코딩",
                "처리 기준 및 방법": "최하 등급(Cut=Fair, Color=J, Clarity=I1)을 기준(Baseline)으로 drop_first=True 적용",
                "제거/변화": "+14열 확장 (3열→17열)",
                "데이터 크기": "53,772행 × 24열",
            },
            {
                "단계": "5단계 (변수변환)",
                "작업 내용": "다중공선성 변수 제거 & 자연로그 변환",
                "처리 기준 및 방법": "carat과 상관계수 0.97 이상인 치수(x, y, z) 제거, carat·price에 ln(x) 적용",
                "제거/변화": "-3열 제거 (x, y, z)",
                "데이터 크기": "53,772행 × 21열",
            },
            {
                "단계": "6단계 (데이터분할)",
                "작업 내용": "가격 분위수 기반 8:2 층화 분할",
                "처리 기준 및 방법": "log_price 10분위수(qcut=10) 기준 저가~고가 동일 비율 분할 (random_state=42)",
                "제거/변화": "Train 80% / Test 20%",
                "데이터 크기": "43,017행 / 10,755행",
            },
        ]
    )
    st.dataframe(prep_steps_df, use_container_width=True, hide_index=True)

    st.divider()

    col_p1, col_p2 = st.columns(2)
    with col_p1:
        st.markdown("#### 🔍 2~3단계에서 제거된 주요 이상치 상세 내역 (총 22건)")
        outlier_detail_df = pd.DataFrame(
            [
                {"구분": "치수 0값 (19건)", "스펙 요약": "z=0 (12건), x=y=z=0 (7건)", "제거 사유": "실물 다이아몬드의 두께/길이가 0 mm일 수 없는 측정 누락 오류"},
                {"구분": "극단 이상치 #1", "스펙 요약": "2.00ct · Premium · H · SI2 ($12,210)", "제거 사유": "세로 폭(y)이 58.90 mm로 기록됨 (정상 폭 약 8.09 mm)"},
                {"구분": "극단 이상치 #2", "스펙 요약": "0.51ct · Very Good · E · VS1 ($1,970)", "제거 사유": "깊이(z)가 31.80 mm로 기록됨 (정상 깊이 약 3.18 mm, 소수점 오기)"},
                {"구분": "극단 이상치 #3", "스펙 요약": "0.51ct · Ideal · E · VS1 ($2,075)", "제거 사유": "세로 폭(y)이 31.80 mm로 기록됨 (정상 폭 약 5.15 mm)"},
            ]
        )
        st.dataframe(outlier_detail_df, use_container_width=True, hide_index=True)

    with col_p2:
        st.markdown("#### 🏷️ 4단계 범주형 원-핫 인코딩 기준 등급(Baseline) 설계")
        encoding_detail_df = pd.DataFrame(
            [
                {
                    "변수명": "cut (컷 등급 · 5단계)",
                    "등급 서열 (낮음 → 높음)": "Fair → Good → Very Good → Premium → Ideal",
                    "기준 등급 (0으로 고정)": "Fair",
                    "생성된 더미 열 (4개)": "cut_Good, cut_Very Good, cut_Premium, cut_Ideal",
                },
                {
                    "변수명": "color (색상 · 7단계)",
                    "등급 서열 (낮음 → 높음)": "J → I → H → G → F → E → D",
                    "기준 등급 (0으로 고정)": "J",
                    "생성된 더미 열 (6개)": "color_I, color_H, color_G, color_F, color_E, color_D",
                },
                {
                    "변수명": "clarity (투명도 · 8단계)",
                    "등급 서열 (낮음 → 높음)": "I1 → SI2 → SI1 → VS2 → VS1 → VVS2 → VVS1 → IF",
                    "기준 등급 (0으로 고정)": "I1",
                    "생성된 더미 열 (7개)": "clarity_SI2 ~ clarity_IF (7개 열)",
                },
            ]
        )
        st.dataframe(encoding_detail_df, use_container_width=True, hide_index=True)

    if "원본 데이터 (diamonds.csv)" in datasets:
        st.divider()
        st.markdown("#### 📈 5단계 자연로그(`ln`) 변환 전·후 관계 직선화 효과 비교")
        raw_sample = datasets["원본 데이터 (diamonds.csv)"].sample(n=1000, random_state=42)
        c_log1, c_log2 = st.columns(2)
        with c_log1:
            fig_before = px.scatter(
                raw_sample,
                x="carat",
                y="price",
                opacity=0.45,
                labels={"carat": "원본 무게 (Carat)", "price": "원본 가격 (USD $)"},
                title="변환 전: Carat vs Price (비선형 곡선 및 분산 확대)",
            )
            st.plotly_chart(fig_before, use_container_width=True)
        with c_log2:
            log_sample = pd.DataFrame(
                {
                    "log_carat": np.log(raw_sample["carat"]),
                    "log_price": np.log(raw_sample["price"]),
                }
            )
            fig_after = px.scatter(
                log_sample,
                x="log_carat",
                y="log_price",
                opacity=0.45,
                color_discrete_sequence=["#2e7d32"],
                labels={"log_carat": "자연로그 무게 ln(Carat)", "log_price": "자연로그 가격 ln(Price)"},
                title="변환 후: log_carat vs log_price (선형 직선화 완료)",
            )
            st.plotly_chart(fig_after, use_container_width=True)

# === TAB 3: 실시간 가격 예측기 ===
with tab_predict:
    st.subheader("다이아몬드 스펙 입력 및 적정 시세 예측")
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
    if f"cut_{in_cut}" in input_row:
        input_row[f"cut_{in_cut}"] = 1.0
    if f"color_{in_color}" in input_row:
        input_row[f"color_{in_color}"] = 1.0
    if f"clarity_{in_clarity}" in input_row:
        input_row[f"clarity_{in_clarity}"] = 1.0

    X_input = pd.DataFrame([input_row])[feature_cols]
    pred_log = float(model.predict(X_input)[0])
    pred_usd = float(np.exp(pred_log))
    pred_krw = pred_usd * fx_rate

    base_row = {col: 0.0 for col in feature_cols}
    base_row["log_carat"] = np.log(in_carat)
    base_row["depth"] = in_depth
    base_row["table"] = in_table
    base_usd = float(np.exp(model.predict(pd.DataFrame([base_row])[feature_cols])[0]))
    lift_ratio = pred_usd / base_usd

    with col_out:
        st.markdown("### 🎯 예측 결과 리포트")
        st.metric(
            label=f"예측 시장 가격 ({in_carat:.2f}ct · {in_cut} · {in_color} · {in_clarity})",
            value=f"${pred_usd:,.2f}",
            delta=f"약 {pred_krw:,.0f} 원 (환율 {fx_rate:,}원 기준)",
        )
        st.info(
            f"**등급 프리미엄 분석**\n\n"
            f"- 동일 무게(`{in_carat:.2f}ct`) 최하 등급(`Fair · J · I1`) 기준가: **${base_usd:,.2f}**\n"
            f"- 선택 등급(`{in_cut} · {in_color} · {in_clarity}`) 적용 시 가치 상승: **{lift_ratio:.2f}배 (+{(lift_ratio - 1) * 100:.1f}%)**\n"
            f"- 평균 오차율(±{metrics['mape']:.1f}%) 감안 적정 시세 범위: **${pred_usd * (1 - metrics['mape']/100):,.0f} ~ ${pred_usd * (1 + metrics['mape']/100):,.0f}**"
        )

# === TAB 4: 모델 평가 & 회귀 계수 (잔차 시각화 제외) ===
with tab_report:
    st.subheader("테스트셋 예측 정확도 및 등급별 가격 상승 기여도")
    c_left, c_right = st.columns(2)

    with c_left:
        sample_eval = eval_df.sample(n=min(1500, len(eval_df)), random_state=42)
        fig_scatter = px.scatter(
            sample_eval,
            x="actual_log",
            y="pred_log",
            opacity=0.45,
            labels={"actual_log": "실제 Log(Price)", "pred_log": "예측 Log(Price)"},
            title=f"테스트셋 실제가 vs 예측가 (Log 공간 R² = {metrics['log_r2']:.4f})",
        )
        fig_scatter.add_trace(
            go.Scatter(
                x=[5.5, 10.2],
                y=[5.5, 10.2],
                mode="lines",
                name="이상적 예측선 (y = x)",
                line=dict(color="crimson", dash="dash"),
            )
        )
        st.plotly_chart(fig_scatter, use_container_width=True)

    with c_right:
        cat_coef = coef_df.dropna(subset=["가격변화율(%)"]).copy()
        cat_coef["구분"] = cat_coef["변수명"].apply(
            lambda x: "Cut (기준: Fair)"
            if x.startswith("cut_")
            else ("Color (기준: J)" if x.startswith("color_") else "Clarity (기준: I1)")
        )
        fig_bar = px.bar(
            cat_coef,
            x="가격변화율(%)",
            y="변수명",
            color="구분",
            orientation="h",
            text=cat_coef["가격변화율(%)"].apply(lambda v: f"+{v:.1f}%"),
            title="최하 등급 대비 품질 등급별 가격 상승률 (%)",
        )
        fig_bar.update_layout(yaxis=dict(autorange="reversed"), xaxis_range=[0, 235])
        st.plotly_chart(fig_bar, use_container_width=True)

    with st.expander("📋 전체 회귀 계수 및 탄력성 상세 테이블 보기"):
        st.dataframe(coef_df.round(4), use_container_width=True)
