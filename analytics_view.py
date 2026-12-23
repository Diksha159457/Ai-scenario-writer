"""Dashboard for recorded generation reports."""

import json
from collections import Counter

import pandas as pd
import plotly.express as px
import streamlit as st

COLORS = ["#087e83", "#5269b2", "#b77924", "#8b5ca8"]


def model_label(value):
    return {"openai/gpt-oss-120b": "GPT-OSS 120B", "openai/gpt-oss-20b": "GPT-OSS 20B"}.get(value, value)


def language_label(value):
    return {"en": "English", "hi": "Hindi"}.get(value, value)


def heading(kicker, title, subtitle):
    st.markdown(
        f'<div class="studio-kicker">{kicker}</div><div class="studio-title">{title}</div>'
        f'<div class="studio-subtitle">{subtitle}</div>',
        unsafe_allow_html=True,
    )


def style_chart(fig, height=300):
    fig.update_layout(
        template="plotly_white",
        height=height,
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font=dict(color="#34445c", size=12),
        margin=dict(l=12, r=12, t=18, b=12),
        legend=dict(orientation="h", y=-0.25, title_text=""),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#e5eaf1")
    return fig


def render_analytics(store):
    st.markdown(
        '<div class="studio-kicker">OBSERVABILITY / GENERATION</div>'
        '<div class="studio-title">Performance overview</div>'
        '<div class="studio-subtitle">Monitor reliability, latency and output quality across recorded requests.</div>',
        unsafe_allow_html=True,
    )
    rows = store.rows()
    if not rows:
        st.info("No recorded generations yet. Generate a scenario to populate the dashboard.")
        return
    df = pd.DataFrame(rows)
    with st.container(border=True):
        a, b = st.columns([2, 1])
        models = a.multiselect(
            "Models", sorted(df.model.unique()), default=sorted(df.model.unique()), format_func=model_label
        )
        languages = b.multiselect(
            "Languages", sorted(df.language.unique()), default=sorted(df.language.unique()), format_func=language_label
        )
    df = df[df.model.isin(models) & df.language.isin(languages)].copy()
    if df.empty:
        st.info("No generations match these filters.")
        return
    cols = st.columns(4)
    cols[0].metric("Generations", len(df))
    cols[1].metric("Schema-valid outputs", f"{df.success.mean():.1%}")
    cols[2].metric("Warning-free outputs", f"{df.clean.mean():.1%}")
    cols[3].metric("p95 latency", f"{df.latency.quantile(0.95):.2f} s")
    a, b, c = st.columns(3)
    known = df.input_tokens.notna() & df.output_tokens.notna()
    a.metric("Recorded tokens", int((df.input_tokens + df.output_tokens).sum()) if known.any() else "—")
    b.metric(
        "Estimated USD (known only)", f"${df.estimated_cost.sum():.6f}" if df.estimated_cost.notna().any() else "—"
    )
    c.metric("Complete usage records", f"{known.sum()}/{len(df)}")
    left, right = st.columns([1.65, 1])
    with left, st.container(border=True):
        st.subheader("Latency trend")
        st.caption("End-to-end duration per recorded generation")
        chart_data = df.sort_values("id").assign(model=df.model.map(model_label))
        fig = px.line(
            chart_data,
            x="id",
            y="latency",
            color="model",
            markers=True,
            color_discrete_sequence=COLORS,
            labels={"id": "Generation ID", "latency": "Seconds"},
        )
        fig.update_traces(line=dict(width=3), marker=dict(size=7))
        fig.update_xaxes(dtick=max(1, int((df.id.max() - df.id.min()) / 8)))
        st.plotly_chart(style_chart(fig), theme=None, use_container_width=True, config={"displaylogo": False})
    with right, st.container(border=True):
        st.subheader("Output reliability")
        st.caption("Schema validation outcomes")
        valid = int(df.success.sum())
        fig = px.pie(
            names=["Valid", "Failed"],
            values=[valid, len(df) - valid],
            hole=0.72,
            color_discrete_sequence=["#087e83", "#c45b63"],
        )
        fig.update_traces(textinfo="none")
        fig.add_annotation(text=f"{valid / len(df):.0%}", x=0.5, y=0.5, showarrow=False, font_size=25)
        st.plotly_chart(style_chart(fig), theme=None, use_container_width=True, config={"displaylogo": False})
    a, b = st.columns(2)
    with a, st.container(border=True):
        st.subheader("Retry analysis")
        st.metric("Requests requiring retries", f"{(df.attempts > 1).mean():.1%}")
        st.caption(f"{int((df.attempts > 1).sum())} of {len(df)} requests required multiple attempts.")
    with b, st.container(border=True):
        st.subheader("Failure categories")
        errors = Counter(error for value in df.errors for error in json.loads(value))
        if errors:
            fig = px.bar(
                x=list(errors.values()),
                y=list(errors),
                orientation="h",
                labels={"x": "Attempts", "y": "Category"},
                color_discrete_sequence=["#c45b63"],
            )
            st.plotly_chart(style_chart(fig, 220), theme=None, use_container_width=True)
        else:
            st.metric("Failed attempts", 0)
            st.caption("No failed attempts recorded in this selection.")
    with st.container(border=True):
        st.subheader("Request history")
        display = df.drop(columns="errors").sort_values("id", ascending=False).copy()
        display.model = display.model.map(model_label)
        display.language = display.language.map(language_label)
        display.success = display.success.map({1: "Passed", 0: "Failed"})
        display.clean = display.clean.map({1: "Yes", 0: "No"})
        display.source = display.source.fillna("Historical").str.title()
        st.dataframe(
            display,
            hide_index=True,
            use_container_width=True,
            column_config={
                "id": "ID",
                "created_at": "Recorded at (UTC)",
                "model": "Model",
                "language": "Language",
                "success": "Validation",
                "clean": "Warning-free",
                "attempts": "Attempts",
                "source": "Source",
                "latency": st.column_config.NumberColumn("Latency (s)", format="%.2f"),
                "input_tokens": st.column_config.NumberColumn("Input tokens", format="%d"),
                "output_tokens": st.column_config.NumberColumn("Output tokens", format="%d"),
                "estimated_cost": st.column_config.NumberColumn("Estimated USD", format="$%.6f"),
            },
        )
        st.download_button("Export filtered metrics", df.to_csv(index=False), "generation_metrics.csv", "text/csv")
    st.caption(
        "Recorded requests only. No prompts or response text stored. Small-sample percentiles are descriptive; "
        "Missing usage or pricing is unknown, not zero. Costs are estimates."
    )
