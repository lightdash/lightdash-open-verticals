"""Sources the weekly job does not load are loaded by hand, and the project says so."""

from pathlib import Path

import yaml

from loaders.registry import load_sources

ABOUT = Path("lightdash/dashboards/about-the-data.yml")


def _about_text() -> str:
    dashboard = yaml.safe_load(ABOUT.read_text())
    return " ".join(
        " ".join(str(tile.get("properties", {}).get("content", "")).split())
        for tile in dashboard["tiles"]
    )


def test_only_ofcom_and_energy_certificates_are_loaded_by_hand():
    by_hand = [s.id for s in load_sources() if s.manual]
    # Ofcom refuses GitHub's runners (403). The energy certificate file is an 8 GB monthly snapshot behind a
    # personal token, loaded when a person starts it, so the weekly run skips both.
    assert by_hand == ["ofcom_broadband", "energy_certificates"]


def test_about_page_names_every_source_loaded_by_hand():
    text = _about_text()
    assert "No source is loaded by hand" not in text
    assert "**Loaded by hand.** Ofcom" in text
    assert "energy performance certificates" in text.split("**Loaded by hand.**", 1)[1].split("**Attribution.**", 1)[0]


# The shared Refresh at the repository root (this vertical lives in verticals/housing).
WORKFLOW = Path(__file__).resolve().parents[3] / ".github/workflows/refresh.yml"


def _load_step():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    steps = workflow["jobs"]["refresh"]["steps"]
    return next(step for step in steps if step.get("name") == "Load sources")


def test_the_certificate_token_reaches_only_a_run_that_loads_certificates():
    env = _load_step().get("env", {})
    assert env.get("EPC_API_TOKEN") == "${{ inputs.source == 'energy_certificates' && secrets.EPC_API_TOKEN || '' }}"
    job_env = yaml.safe_load(WORKFLOW.read_text())["jobs"]["refresh"].get("env", {})
    assert "EPC_API_TOKEN" not in job_env, "the token must not be in the job's environment for every step"
