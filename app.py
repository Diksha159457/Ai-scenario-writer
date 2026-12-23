import json
import os
import sqlite3

import streamlit as st
from pydantic import ValidationError

from analytics_view import heading, language_label, render_analytics
from src.analytics import AnalyticsStore
from src.generator import MODEL_NAME, ScenarioGenerationError, generate_with_report
from src.metrics import estimate_cost
from src.schemas import ScenarioInput
from studio_pages import render_experiment

HIGH_WAGE_SKILLS = [
    "asking_clarifying_questions",
    "receiving_feedback",
    "stakeholder_communication",
    "deadline_negotiation",
    "incident_communication",
]

LOW_WAGE_SKILLS = [
    "customer_handling",
    "basic_office_communication",
    "problem_reporting",
    "team_coordination",
    "handling_supervisor_pressure",
]


st.set_page_config(
    page_title="Scenario Studio",
    page_icon="🧩",
    layout="wide",
)


def apply_styles() -> None:
    st.markdown(
        """
        <style>
        .stApp { background: #f5f7fb; color: #17243a; }
        .block-container { padding-top: 3.8rem; padding-bottom: 3rem; max-width: 1440px; }
        [data-testid="stHeader"] { background: #f5f7fb; }
        [data-testid="stSidebar"] { border-right: 1px solid #dce3ed; }
        [data-testid="stMetric"] { background: #ffffff; border: 1px solid #dce3ed;
            border-radius: 14px; padding: 1rem; min-height: 96px; }
        [data-testid="stMetricValue"] { color: #14243a; }
        [data-testid="stMetricLabel"] { color: #46566d; }
        [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }
        [data-testid="stMetric"] { transition: border-color .15s ease; }
        [data-testid="stMetric"]:hover { border-color: #087e83; }
        h2 { font-size: 1.3rem !important; }
        h3 { font-size: 1.15rem !important; }
        .studio-kicker { color: #087e83; font-size: .75rem; font-weight: 800; letter-spacing: .12em; }
        .studio-title { font-size: 2rem; font-weight: 800; color: #14243a; margin: .3rem 0; }
        .studio-subtitle { color: #52647b; margin-bottom: 1.4rem; }
        @media (max-width: 700px) { .hero-grid, .metric-strip { grid-template-columns: 1fr !important; } }
        .hero {
            padding: 1.9rem;
            border-radius: 28px;
            background: rgba(255, 255, 255, 0.78);
            border: 1px solid rgba(16, 24, 40, 0.08);
            box-shadow: 0 22px 50px rgba(57, 73, 99, 0.10);
            margin-bottom: 1rem;
        }
        .hero-grid {
            display: grid;
            grid-template-columns: 1.35fr 0.9fr;
            gap: 1rem;
            align-items: center;
        }
        .hero h1 {
            font-size: 2.65rem;
            line-height: 1.05;
            margin: 0 0 0.5rem 0;
            color: #132238;
        }
        .hero p {
            color: #44556f;
            font-size: 1rem;
            margin: 0;
            line-height: 1.55;
        }
        .hero-panel {
            border-radius: 22px;
            padding: 1rem 1.1rem;
            background: linear-gradient(135deg, #16314d 0%, #335f8d 100%);
            color: white;
            box-shadow: inset 0 1px 0 rgba(255,255,255,0.08);
        }
        .hero-panel small {
            display: block;
            opacity: 0.75;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            margin-bottom: 0.4rem;
        }
        .hero-panel strong {
            display: block;
            font-size: 1.2rem;
            margin-bottom: 0.5rem;
        }
        .hero-panel span {
            display: block;
            font-size: 0.95rem;
            line-height: 1.55;
            opacity: 0.92;
        }
        .soft-card {
            background: rgba(255, 255, 255, 0.82);
            border: 1px solid rgba(16, 24, 40, 0.08);
            border-radius: 22px;
            padding: 1rem 1.1rem;
            box-shadow: 0 12px 28px rgba(78, 96, 123, 0.08);
            margin-bottom: 0.9rem;
        }
        .result-card {
            background: rgba(255, 255, 255, 0.84);
            border: 1px solid rgba(16, 24, 40, 0.08);
            border-radius: 24px;
            padding: 1rem 1.1rem;
            box-shadow: 0 14px 34px rgba(78, 96, 123, 0.08);
            margin-bottom: 1rem;
        }
        .section-title {
            font-size: 0.82rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #7a5c2f;
            margin-bottom: 0.35rem;
            font-weight: 700;
        }
        .line-box {
            padding: 1rem 1.1rem;
            border-radius: 18px;
            background: linear-gradient(135deg, #1f3653 0%, #355b82 100%);
            color: white;
            font-size: 1.05rem;
            line-height: 1.55;
            box-shadow: 0 12px 30px rgba(31, 54, 83, 0.22);
        }
        .chip {
            display: inline-block;
            padding: 0.28rem 0.7rem;
            border-radius: 999px;
            background: #eef4ff;
            color: #274472;
            font-size: 0.79rem;
            font-weight: 650;
            margin-right: 0.35rem;
            margin-bottom: 0.35rem;
        }
        .accent-chip {
            display: inline-block;
            padding: 0.33rem 0.75rem;
            border-radius: 999px;
            background: #fff2d8;
            color: #885c09;
            font-size: 0.78rem;
            font-weight: 700;
            margin-right: 0.35rem;
            margin-bottom: 0.35rem;
        }
        .metric-strip {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 0.75rem;
            margin: 0.4rem 0 1rem 0;
        }
        .metric {
            border-radius: 18px;
            padding: 0.9rem 1rem;
            background: rgba(255, 255, 255, 0.84);
            border: 1px solid rgba(16, 24, 40, 0.08);
            box-shadow: 0 10px 20px rgba(78, 96, 123, 0.06);
        }
        .metric small {
            display: block;
            color: #66758b;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            font-size: 0.7rem;
            margin-bottom: 0.35rem;
        }
        .metric strong {
            color: #132238;
            font-size: 1rem;
        }
        .json-block pre {
            border-radius: 18px;
        }
        .input-note {
            color: #41526d;
            font-size: 0.93rem;
            line-height: 1.55;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header() -> None:
    heading(
        "WORKSPACE / GENERATION",
        "Scenario Playground",
        "Create structured workplace practice scenarios in English or Hindi.",
    )


def render_metric_strip(payload: dict) -> None:
    st.markdown(
        f"""
        <div class="metric-strip">
            <div class="metric">
                <small>ICP</small>
                <strong>{payload["icp_type"]}</strong>
            </div>
            <div class="metric">
                <small>Milestone</small>
                <strong>{payload["milestone_code"]}</strong>
            </div>
            <div class="metric">
                <small>Language Mode</small>
                <strong>{payload["language"]}</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_scene(result: dict) -> None:
    scene = result["scene"]
    st.markdown('<div class="section-title">Scene</div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="soft-card">
            <strong>{scene["setting"]}</strong><br/>
            <span style="color:#596980;">{scene["time"]}</span><br/><br/>
            <span style="color:#27364c;">{scene["context"]}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_characters(result: dict) -> None:
    st.markdown('<div class="section-title">Characters</div>', unsafe_allow_html=True)
    cols = st.columns(len(result["characters"]))
    for col, character in zip(cols, result["characters"], strict=True):
        col.markdown(
            f"""
            <div class="soft-card">
                <strong>{character["name"]}</strong><br/>
                <span style="color:#42526b;">{character["role"]}</span><br/><br/>
                <span class="chip">{character["mood"]}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_strategy_chips(result: dict) -> None:
    st.markdown('<div class="section-title">Strategy Options</div>', unsafe_allow_html=True)
    for chip in result["strategy_chips"]:
        st.markdown(
            f"""
            <div class="soft-card">
                <div style="display:flex; gap:0.5rem; align-items:center; margin-bottom:0.4rem;">
                    <span class="accent-chip">{chip["id"]}</span>
                    <strong>{chip["label"]}</strong>
                </div>
                <span style="color:#31435d;">{chip["philosophy"]}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_list_section(title: str, items: list[str]) -> None:
    st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)
    bullet_html = "".join(f"<li>{item}</li>" for item in items)
    st.markdown(
        f"""
        <div class="soft-card">
            <ul style="margin:0; padding-left:1.1rem; color:#31435d;">
                {bullet_html}
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_rubric(result: dict) -> None:
    st.markdown('<div class="section-title">Rubric</div>', unsafe_allow_html=True)
    rubric_items = list(result["rubric"].items())
    axis_icons = {
        "communication": "💬",
        "composure": "🧘",
        "clarity": "🔍",
        "strategy": "♟️",
        "outcome": "🎯",
    }
    for left, right in zip(rubric_items[::2], rubric_items[1::2] + [None] * (len(rubric_items) % 2), strict=True):
        cols = st.columns(2)
        pairs = [left, right]
        for col, pair in zip(cols, pairs, strict=True):
            if pair is None:
                continue
            axis_name, axis = pair
            icon = axis_icons.get(axis_name, "📊")
            score = axis.get("max_score", axis) if isinstance(axis, dict) else axis
            what_good = axis.get("what_good_looks_like", "") if isinstance(axis, dict) else ""
            min_s = axis.get("min_score", 0) if isinstance(axis, dict) else 0
            max_s = axis.get("max_score", score) if isinstance(axis, dict) else score
            col.markdown(
                f"""
                <div class="soft-card">
                <div style="display:flex; align-items:center; gap:0.5rem; margin-bottom:0.5rem;">
                  <span style="font-size:1.3rem;">{icon}</span>
                  <strong style="text-transform:capitalize; font-size:1rem; color:#122033;">{axis_name}</strong>
                </div>
                <div style="font-size:2rem; font-weight:800; color:#132238; line-height:1;">{max_s}</div>
                <div style="font-size:0.78rem; color:#66758b; margin-bottom:0.5rem;">out of 100</div>
                <span class="chip">{min_s} – {max_s}</span><br/><br/>
                <span style="color:#31435d; font-size:0.88rem;">{what_good}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_json(result: dict) -> None:
    with st.expander("View raw JSON output"):
        st.markdown('<div class="json-block">', unsafe_allow_html=True)
        st.code(json.dumps(result, indent=2, ensure_ascii=False), language="json")
        st.markdown("</div>", unsafe_allow_html=True)


def render_result_view(result: dict, payload: dict) -> None:
    render_metric_strip(payload)
    st.markdown(
        f"""
        <div class="result-card">
            <div class="section-title">Episode Title</div>
            <div style="font-size:1.55rem; font-weight:700; color:#122033;">
                {result["episode_title"]}
            </div>
            <div style="margin-top:0.7rem;">
                <span class="chip">{payload["skill_target"]}</span>
                <span class="chip">{payload["language"]}</span>
                <span class="chip">{payload["milestone_code"]}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    render_scene(result)
    render_characters(result)
    st.markdown('<div class="section-title">Opening Tension</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="line-box">{result["antagonist_opening_line"]}</div>',
        unsafe_allow_html=True,
    )
    render_strategy_chips(result)
    render_list_section("Success Criteria", result["success_criteria"])
    render_rubric(result)
    render_list_section("Transfer Targets", result["transfer_targets"])
    render_json(result)


def build_payload(icp_type: str, milestone_code: str, skill_target: str, language: str) -> dict:
    return {
        "icp_type": icp_type,
        "milestone_code": milestone_code,
        "skill_target": skill_target.strip(),
        "language": language,
    }


def generate_validated_scenario(payload: dict) -> tuple[dict, dict]:
    validated_payload = ScenarioInput.model_validate(payload)
    report = generate_with_report(validated_payload)
    try:
        get_store().record(report, MODEL_NAME, validated_payload.language, estimate_cost(report, MODEL_NAME))
    except (OSError, sqlite3.Error):
        st.warning("Analytics storage unavailable; this generation was not recorded.")
    if not report.ok:
        raise ScenarioGenerationError("Generation failed after the configured attempts.")
    if report.warnings:
        st.warning("Generated output has quality warnings.")
    return report.scenario.model_dump(), validated_payload.model_dump()


def get_store():
    return AnalyticsStore(os.getenv("SCENARIO_ANALYTICS_DB", "outputs/analytics.sqlite3"))


def main() -> None:
    apply_styles()
    st.sidebar.title("Scenario Studio")
    st.sidebar.caption("LLM generation & reliability")
    page = st.sidebar.radio("Workspace", ["Scenario Playground", "Analytics", "Model Arena", "Evaluation Lab"])
    st.sidebar.divider()
    st.sidebar.caption("Structured outputs · English / Hindi")
    if page in ("Model Arena", "Evaluation Lab"):
        render_experiment(get_store(), benchmark=page == "Evaluation Lab")
        return
    if page == "Analytics":
        try:
            render_analytics(get_store())
        except (OSError, sqlite3.Error):
            st.error("Analytics storage is unavailable.")
        return

    render_header()
    left, right = st.columns([0.95, 1.65], gap="large")

    with left:
        st.markdown("### Input")
        with st.container(border=True):
            icp_type = st.selectbox(
                "Learner profile", ["high_wage", "low_wage"], format_func=lambda v: v.replace("_", " ").title()
            )
            milestone_code = st.selectbox(
                "Milestone Code",
                ["M01", "M02", "M03", "M04", "M05", "M06", "M07"],
            )
            skill_options = HIGH_WAGE_SKILLS if icp_type == "high_wage" else LOW_WAGE_SKILLS
            default_skill = "stakeholder_communication" if icp_type == "high_wage" else "problem_reporting"
            default_index = skill_options.index(default_skill) if default_skill in skill_options else 0
            skill_target = st.selectbox(
                "Skill Target", skill_options, index=default_index, format_func=lambda v: v.replace("_", " ").title()
            )
            language = st.selectbox("Primary Language", ["en", "hi"], format_func=language_label)
            submitted = st.button("Generate Scenario", use_container_width=True, type="primary")

        payload = build_payload(icp_type, milestone_code, skill_target, language)

        with st.expander("Inspect request JSON"):
            st.code(json.dumps(payload, indent=2), language="json")

        st.markdown(
            """
            <div class="soft-card">
                <div class="section-title">Scenario configuration</div>
                <div class="input-note">
                    Choose a learner profile and skill target to generate a structured practice scenario.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right:
        st.markdown("### Generated Scenario")
        if submitted:
            try:
                with st.spinner("Creating a workplace scenario..."):
                    result, validated_payload = generate_validated_scenario(payload)

                st.success("Scenario generated successfully.")
                st.session_state["playground_result"] = (result, validated_payload)

            except ValidationError as error:
                st.error(f"Input validation failed: {error}")
            except Exception:
                st.error("Scenario generation failed. Check provider configuration.")
        if "playground_result" in st.session_state:
            result, validated_payload = st.session_state["playground_result"]
            st.caption("Last successful generation · configuration shown below")
            render_result_view(result, validated_payload)
        elif not submitted:
            st.info("Fill in the form and click Generate Scenario to preview the UI.")


if __name__ == "__main__":
    main()
