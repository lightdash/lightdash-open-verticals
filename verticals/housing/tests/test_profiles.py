from pathlib import Path

import yaml

PROFILES = Path(__file__).resolve().parents[1] / "profiles" / "profiles.yml"


def test_both_targets_cap_bytes_billed():
    outputs = yaml.safe_load(PROFILES.read_text())["housing"]["outputs"]
    assert set(outputs) == {"dev", "ci"}
    for name, output in outputs.items():
        assert output.get("maximum_bytes_billed"), name
