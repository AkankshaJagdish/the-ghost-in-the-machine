import copy
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import check_render_blueprint as c

DOC = yaml.safe_load((Path(__file__).resolve().parent.parent / "render.yaml").read_text())


def mutated(fn):
    d = copy.deepcopy(DOC)
    fn(d)
    return c.check(d) + c.schema_errors(d)


def test_repo_blueprint_passes():
    assert c.check(DOC) == []
    assert c.schema_errors(DOC) == []


def test_pserv_healthcheck_rejected():
    assert any("web services only" in e for e in mutated(lambda d: d["services"][0].update(healthCheckPath="/")))


def test_bad_plan_rejected():
    assert any("documented table" in e for e in mutated(lambda d: d["services"][0].update(plan="starter")))


def test_small_backend_plan_rejected():
    assert any("too small" in e for e in mutated(lambda d: d["services"][0].update(plan="0.5c-512mb")))


def test_region_mismatch_rejected():
    assert any("region" in e for e in mutated(lambda d: d["services"][1].update(region="ohio")))


def test_secret_literal_rejected():
    def f(d):
        d["services"][0]["envVars"].append({"key": "OTHER_API_KEY", "value": "sk-abc"})
    assert any("secret" in e for e in mutated(f))


def test_unknown_key_rejected():
    assert any("unknown keys" in e for e in mutated(lambda d: d["services"][0].update(bogus=1)))


def test_missing_group_rejected():
    def f(d):
        d["services"][1]["envVars"] = [e for e in d["services"][1]["envVars"] if "fromGroup" not in e]
    assert any("fromGroup" in e for e in mutated(f))
