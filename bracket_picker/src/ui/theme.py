from __future__ import annotations

import streamlit as st


def apply_theme() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background:
                radial-gradient(circle at top left, rgba(247, 186, 74, 0.14), transparent 30%),
                radial-gradient(circle at top right, rgba(38, 85, 145, 0.18), transparent 34%),
                linear-gradient(180deg, #07121f 0%, #0b1521 48%, #111827 100%);
            color: #f5f1e8;
        }
        h1, h2, h3 {
            font-family: "Georgia", "Palatino Linotype", serif;
            letter-spacing: -0.02em;
        }
        .stApp, .stMarkdown, .stDataFrame, .stMetric, .stRadio, .stCaption {
            font-family: "Trebuchet MS", "Avenir Next", sans-serif;
        }
        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2rem;
        }
        .codex-hero {
            padding: 1.2rem 1.4rem;
            border: 1px solid rgba(247, 186, 74, 0.2);
            background: linear-gradient(135deg, rgba(20, 39, 61, 0.95), rgba(8, 18, 31, 0.92));
            border-radius: 18px;
            box-shadow: 0 12px 28px rgba(0, 0, 0, 0.2);
            margin-bottom: 1rem;
        }
        .codex-hero h1 {
            margin: 0;
            color: #fff3d8;
        }
        .codex-hero p {
            margin: 0.45rem 0 0 0;
            color: #d7dde7;
            font-size: 1rem;
        }
        .codex-pill {
            display: inline-block;
            padding: 0.28rem 0.65rem;
            border-radius: 999px;
            background: rgba(247, 186, 74, 0.14);
            border: 1px solid rgba(247, 186, 74, 0.26);
            color: #ffe29a;
            font-size: 0.82rem;
            margin-right: 0.4rem;
        }
        div[data-testid="stMetric"] {
            background: rgba(12, 21, 34, 0.78);
            border: 1px solid rgba(92, 116, 142, 0.25);
            border-radius: 16px;
            padding: 0.75rem 0.85rem;
            min-height: 112px;
        }
        div[data-testid="stMetricLabel"] {
            white-space: normal !important;
            overflow-wrap: anywhere !important;
        }
        div[data-testid="stMetricLabel"] p {
            color: #c8d1de;
            font-size: 0.88rem !important;
            line-height: 1.2 !important;
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            margin-bottom: 0.35rem !important;
        }
        div[data-testid="stMetricValue"] {
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            line-height: 1.05 !important;
            font-size: clamp(1.35rem, 2.1vw, 2.35rem) !important;
        }
        div[data-testid="stMetricDelta"] {
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            font-size: 0.9rem !important;
        }
        div.stButton > button {
            border-radius: 999px;
            border: 1px solid rgba(247, 186, 74, 0.4);
            background: linear-gradient(135deg, #e8a23a, #c77224);
            color: #10151e;
            font-weight: 700;
        }
        div[data-testid="stExpander"] {
            border-radius: 16px;
            border: 1px solid rgba(92, 116, 142, 0.25);
            background: rgba(10, 18, 29, 0.68);
        }
        div[data-testid="stExpander"] summary {
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            line-height: 1.25 !important;
        }
        div[data-testid="stExpander"] summary p {
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            font-size: 1rem !important;
        }
        [data-baseweb="tag"] {
            max-width: 100%;
        }
        [data-baseweb="tag"] span,
        [data-baseweb="tag"] div {
            white-space: normal !important;
            overflow-wrap: anywhere !important;
        }
        div[data-baseweb="select"] * {
            white-space: normal !important;
            overflow-wrap: anywhere !important;
        }
        div[data-testid="stHorizontalBlock"] > div {
            min-width: 0;
        }
        .stTabs [data-baseweb="tab"] {
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            line-height: 1.2 !important;
            min-height: 3rem;
        }
        div[data-testid="stRadio"] label p,
        div[data-testid="stCheckbox"] label p,
        div[data-testid="stSelectbox"] label p,
        div[data-testid="stMultiSelect"] label p {
            white-space: normal !important;
            overflow-wrap: anywhere !important;
        }
        .codex-panel {
            border: 1px solid rgba(92, 116, 142, 0.25);
            background: rgba(10, 18, 29, 0.78);
            border-radius: 18px;
            padding: 1rem 1.1rem;
            margin-bottom: 0.9rem;
        }
        .codex-panel h3, .codex-panel h4, .codex-panel p {
            margin-top: 0;
        }
        .codex-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 0.8rem;
            margin: 0.9rem 0;
        }
        .codex-stat {
            border: 1px solid rgba(92, 116, 142, 0.22);
            background: rgba(15, 24, 38, 0.92);
            border-radius: 16px;
            padding: 0.8rem 0.9rem;
        }
        .codex-stat-label {
            color: #aeb8c8;
            font-size: 0.84rem;
            margin-bottom: 0.3rem;
        }
        .codex-stat-value {
            color: #fff3d8;
            font-size: clamp(1.35rem, 2vw, 1.85rem);
            font-weight: 700;
            line-height: 1.1;
            white-space: normal;
            overflow-wrap: anywhere;
        }
        .codex-kicker {
            color: #ffe29a;
            font-size: 0.82rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
        }
        .codex-section-note {
            color: #c8d1de;
            margin: 0.2rem 0 0.9rem 0;
            line-height: 1.4;
        }
        [data-testid="stDataFrame"] div[role="columnheader"],
        [data-testid="stDataFrame"] div[role="gridcell"] {
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            line-height: 1.2 !important;
        }
        img {
            max-width: 100%;
            height: auto;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(title: str, caption: str, pills: list[str] | None = None) -> None:
    pills_markup = "".join(f"<span class='codex-pill'>{pill}</span>" for pill in (pills or []))
    st.markdown(
        f"""
        <div class="codex-hero">
            <div>{pills_markup}</div>
            <h1>{title}</h1>
            <p>{caption}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
