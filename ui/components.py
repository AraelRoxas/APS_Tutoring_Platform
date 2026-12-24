
import streamlit as st


# ==========================================
# Page Header
# ==========================================

def render_page_header(
    title: str,
    subtitle: str | None = None
):

    st.title(title)

    if subtitle:
        st.caption(subtitle)


# ==========================================
# Metric Cards
# ==========================================

def render_metric_cards(
    metrics: list[dict]
):

    if not metrics:
        return

    columns = st.columns(
        len(metrics),
        gap="small"
    )

    for column, metric in zip(
        columns,
        metrics
    ):

        with column:

            st.metric(
                label=metric["label"],
                value=metric["value"],
                help=metric.get("help")
            )


# ==========================================
# Section Header
# ==========================================

def render_section_header(
    title: str,
    description: str | None = None
):

    st.subheader(title)

    if description:
        st.caption(description)
