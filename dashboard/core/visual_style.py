
"""
SteamScope — Shared Visual Design

Applies a consistent dark analytical interface and
default Plotly styling across dashboard pages.

No dataset or statistical calculations are modified.
"""

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st


COLORS = {
    "background": "#0E1623",
    "surface": "#162333",
    "surface_alt": "#1B2B3D",
    "border": "#2C4155",
    "text": "#E8F1F8",
    "muted": "#9DAFBE",
    "blue": "#58A6D9",
    "teal": "#25B8A5",
    "orange": "#E58C62",
    "gold": "#E5B65C",
}


def register_plotly_theme():
    """
    Register a restrained dark Plotly template.

    Existing explicit chart colors and styles
    remain free to override these defaults.
    """

    template = go.layout.Template(
        layout=go.Layout(
            font=dict(
                family="Arial, sans-serif",
                size=13,
                color=COLORS["text"],
            ),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            colorway=[
                COLORS["blue"],
                COLORS["teal"],
                COLORS["orange"],
                COLORS["gold"],
                "#A78BFA",
                "#E879A8",
            ],
            title=dict(
                font=dict(size=17),
                x=0.02,
                xanchor="left",
            ),
            xaxis=dict(
                showgrid=True,
                gridcolor="rgba(156,175,190,0.12)",
                zeroline=False,
                linecolor=COLORS["border"],
                automargin=True,
            ),
            yaxis=dict(
                showgrid=True,
                gridcolor="rgba(156,175,190,0.12)",
                zeroline=False,
                linecolor=COLORS["border"],
                automargin=True,
            ),
            hoverlabel=dict(
                bgcolor=COLORS["surface_alt"],
                bordercolor=COLORS["border"],
                font=dict(color=COLORS["text"]),
            ),
            legend=dict(
                bgcolor="rgba(0,0,0,0)",
            ),
        )
    )

    pio.templates["steamscope"] = template
    pio.templates.default = "steamscope"


def apply_steamscope_theme():
    """Apply shared application and Plotly styling."""

    register_plotly_theme()

    st.markdown(
        """
        <style>

        /* Main dashboard content */

        [data-testid="stAppViewContainer"]
        .block-container {
            max-width: 1540px;
            padding-top: 1.75rem;
            padding-bottom: 3rem;
        }

        /* Page titles */

        h1 {
            font-weight: 750;
            letter-spacing: -0.035em;
            line-height: 1.15;
        }

        h2 {
            font-weight: 680;
            letter-spacing: -0.02em;
            margin-top: 1.5rem;
        }

        h3 {
            font-weight: 620;
            letter-spacing: -0.01em;
        }

        /* Research KPI cards */

        div[data-testid="stMetric"] {
            background: linear-gradient(
                145deg,
                #192B3C,
                #122030
            );
            border: 1px solid #2C4155;
            border-radius: 14px;
            padding: 16px 18px;
            min-height: 116px;
        }

        div[data-testid="stMetricLabel"] {
            color: #AFC0CE;
        }

        div[data-testid="stMetricValue"] {
            color: #F1F7FC;
            letter-spacing: -0.025em;
        }

        /* Sidebar separator */

        [data-testid="stSidebar"] {
            border-right: 1px solid #2C4155;
        }

        /* Dataframe container */

        [data-testid="stDataFrame"] {
            border: 1px solid #2C4155;
            border-radius: 10px;
            overflow: hidden;
        }

        /* Dividers */

        hr {
            border-color: rgba(156,175,190,0.17);
        }

        /* Links */

        a {
            text-underline-offset: 3px;
        }

        /* Narrow-screen adjustments */

        @media (max-width: 800px) {
            [data-testid="stAppViewContainer"]
            .block-container {
                padding-top: 1rem;
            }

            div[data-testid="stMetric"] {
                min-height: 96px;
                padding: 12px;
            }
        }

        </style>
        """,
        unsafe_allow_html=True,
    )
