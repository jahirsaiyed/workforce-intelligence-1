"""Agent handler registry. Importing this package registers all built-in agents."""
from app.agents import base  # noqa: F401

# Import handler modules so their @register_agent decorators run.
from app.agents import (  # noqa: F401,E402
    planner,
    resume_analyzer,
    skill_gap,
    job_matcher,
    career_advisor,
    retention,
    evaluator,
    risk_safety,
    reporter,
    generic,
    agentification,
    workforce,
    talent_acquisition,
    triage,
)
