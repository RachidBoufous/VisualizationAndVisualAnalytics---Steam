
"""
SteamScope — Shared UI Components

Consistent research headings, data-source labels,
and CSV export controls.
"""

import pandas as pd
import streamlit as st


def page_intro(title, question, source, scope):
    """Render a consistent analytical page heading."""

    st.title(title)
    st.markdown(f"**Research question:** {question}")

    left, right = st.columns([3, 2])

    with left:
        st.caption(f"Data source: {source}")

    with right:
        st.caption(f"Analysis scope: {scope}")

    st.divider()


def section_intro(title, description=None):
    """Render a named analytical section."""

    st.subheader(title)

    if description:
        st.markdown(description)


def download_table(data, filename, key):
    """Download displayed records as CSV."""

    if data.empty:
        return

    csv_data = data.to_csv(index=False).encode("utf-8-sig")

    st.download_button(
        label="Download displayed data (CSV)",
        data=csv_data,
        file_name=filename,
        mime="text/csv",
        key=key,
    )


def show_data_table(data, filename, key, height=320):
    """Show and export a consistent analytical table."""

    st.dataframe(
        data,
        hide_index=True,
        use_container_width=True,
        height=height,
    )

    download_table(
        data=data,
        filename=filename,
        key=key,
    )
