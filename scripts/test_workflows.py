"""Rules for the workflows under .github/workflows that the YAML linter cannot check."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))


def steps(text):
    """Each step of every job as (name, block text)."""
    for block in re.split(r"\n(?=      - )", text):
        name = re.search(r"name: (.+)", block)
        yield (name.group(1) if name else ""), block


def test_a_failed_demo_job_fails_the_run():
    # A job-level continue-on-error turns a failed demo job into a green run, so a broken demo goes unseen.
    for path in WORKFLOWS:
        assert not re.search(r"^    continue-on-error: true", path.read_text(), re.M), path.name


def test_a_failed_demo_step_fails_the_job_once_the_rest_has_run():
    for path in WORKFLOWS:
        text = path.read_text()
        demo_ids = []
        for name, block in steps(text):
            if "demo" in name.lower() and "continue-on-error: true" in block:
                step_id = re.search(r"\n\s+id: (\S+)", block)
                assert step_id, f"{path.name}: '{name}' needs an id"
                demo_ids.append(step_id.group(1))
        if not demo_ids:
            continue
        final = [b for n, b in steps(text) if n == "Fail the run if a demo step failed"]
        assert final, f"{path.name}: no 'Fail the run if a demo step failed' step"
        for step_id in demo_ids:
            assert f"steps.{step_id}.outcome == 'failure'" in final[0], f"{path.name}: final step ignores {step_id}"


def test_claude_code_worktrees_are_ignored():
    # Otherwise the clean-checkout checks in the factory stop on them, and they could be committed.
    assert subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", ".claude/worktrees/x"]).returncode == 0
