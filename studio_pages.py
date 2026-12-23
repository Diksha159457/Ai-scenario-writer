"""Controlled live comparisons and bilingual evaluation."""

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from analytics_view import COLORS, heading, language_label, model_label, style_chart
from src.generator import MODEL_NAME, generate_with_report
from src.metrics import estimate_cost

MODELS = list(dict.fromkeys([MODEL_NAME, "openai/gpt-oss-20b", "openai/gpt-oss-120b"]))


def render_experiment(store, benchmark=False):
    heading(
        "EXPERIMENTS / BENCHMARK" if benchmark else "EXPERIMENTS / COMPARISON",
        "Evaluation Lab" if benchmark else "Model Arena",
        "Compare identical inputs using schema validation and automated quality checks.",
    )
    samples = json.loads((Path(__file__).parent / "tests/test_inputs.json").read_text())
    key = "eval_results" if benchmark else "arena_results"
    with st.container(border=True):
        st.subheader("Experiment configuration")
        a, b = st.columns(2)
        models = a.multiselect("Models", MODELS, default=MODELS[:2], format_func=model_label, key=key + "_models")
        if benchmark:
            count = b.slider("Cases per language", 1, 5, 2, key=key + "_count")
            cases = [s for lang in ("en", "hi") for s in [x for x in samples if x["language"] == lang][:count]]
        else:
            index = b.selectbox(
                "Shared scenario",
                range(len(samples)),
                format_func=lambda i: (
                    f"{language_label(samples[i]['language'])} · {samples[i]['skill_target'].replace('_', ' ').title()}"
                ),
                key=key + "_case",
            )
            cases = [samples[index]]
        st.caption(
            f"{len(models) * len(cases)} generations · up to three attempts each · provider limits and charges apply"
        )
        run = st.button(
            "Run live evaluation" if benchmark else "Compare models",
            disabled=not models,
            type="primary",
            key=key + "_run",
        )
    signature = json.dumps([models, cases], sort_keys=True)
    if run:
        results = []
        progress = st.progress(0)
        try:
            for model in models:
                for case in cases:
                    report = generate_with_report(case, model=model)
                    cost = estimate_cost(report, model)
                    store.record(report, model, case["language"], cost, "evaluation" if benchmark else "arena")
                    results.append(
                        {
                            "Model": model,
                            "Language": case["language"],
                            "Skill": case["skill_target"],
                            "Valid": report.ok,
                            "Clean": report.ok and not report.warnings,
                            "Latency (s)": report.total_latency_s,
                            "Attempts": len(report.attempts),
                            "Tokens": report.input_tokens + report.output_tokens if report.usage_complete else None,
                            "Estimated USD": cost,
                        }
                    )
                    progress.progress(len(results) / (len(models) * len(cases)))
        except Exception:
            st.error("Run interrupted. Check provider configuration and database access.")
        st.session_state[key] = results
        st.session_state[key + "_signature"] = signature
    results = st.session_state.get(key, [])
    if not results or st.session_state.get(key + "_signature") != signature:
        st.info("Run the selected configuration to view its results. Previous results are hidden when inputs change.")
        return
    df = pd.DataFrame(results)
    a, b, c, d = st.columns(4)
    a.metric("Completed runs", f"{len(df)}/{len(models) * len(cases)}")
    b.metric("Schema validity", f"{df.Valid.mean():.1%}")
    c.metric("Warning-free", f"{df.Clean.mean():.1%}")
    d.metric("Mean latency", f"{df['Latency (s)'].mean():.2f} s")
    summary = (
        df.groupby("Model", sort=False)
        .agg(
            Runs=("Valid", "size"), Validity=("Valid", "mean"), Clean=("Clean", "mean"), Latency=("Latency (s)", "mean")
        )
        .reset_index()
    )
    summary["Model"] = summary.Model.map(model_label)
    left, right = st.columns(2)
    with left, st.container(border=True):
        st.subheader("Mean latency by model")
        fig = px.bar(
            summary,
            x="Model",
            y="Latency",
            color="Model",
            color_discrete_sequence=COLORS,
            labels={"Latency": "Seconds"},
        )
        fig.update_layout(showlegend=False)
        st.plotly_chart(style_chart(fig, 260), theme=None, use_container_width=True, config={"displaylogo": False})
    with right, st.container(border=True):
        st.subheader("Token usage by model")
        usage = df.dropna(subset=["Tokens"]).copy()
        if usage.empty:
            st.info("No complete token records.")
        else:
            usage["Model"] = usage.Model.map(model_label)
            fig = px.bar(
                usage.groupby("Model", as_index=False).Tokens.mean(),
                x="Model",
                y="Tokens",
                color="Model",
                color_discrete_sequence=COLORS,
                labels={"Tokens": "Mean tokens (known runs)"},
            )
            fig.update_layout(showlegend=False)
            st.plotly_chart(style_chart(fig, 260), theme=None, use_container_width=True, config={"displaylogo": False})
    with st.container(border=True):
        st.subheader("Model summary")
        summary["Validity"] = summary.Validity.map(lambda v: f"{v:.1%}")
        summary["Clean"] = summary.Clean.map(lambda v: f"{v:.1%}")
        st.dataframe(
            summary,
            hide_index=True,
            use_container_width=True,
            column_config={
                "Clean": "Warning-free",
                "Latency": st.column_config.NumberColumn("Mean latency (s)", format="%.2f"),
            },
        )
        st.subheader("Run details")
        display = df.copy()
        display.Model = display.Model.map(model_label)
        display.Language = display.Language.map(language_label)
        display.Skill = display.Skill.str.replace("_", " ").str.title()
        display.Valid = display.Valid.map({True: "Passed", False: "Failed"})
        display.Clean = display.Clean.map({True: "Yes", False: "No"})
        st.dataframe(
            display,
            hide_index=True,
            use_container_width=True,
            column_config={
                "Valid": "Validation",
                "Clean": "Warning-free",
                "Latency (s)": st.column_config.NumberColumn(format="%.2f"),
                "Tokens": st.column_config.NumberColumn(format="%d"),
                "Estimated USD": st.column_config.NumberColumn(format="$%.6f"),
            },
        )
        st.download_button("Export experiment CSV", df.to_csv(index=False), f"{key}.csv", "text/csv")
    st.caption("Automated heuristic checks, not human-rated quality. Missing usage or pricing is unknown, not zero.")
