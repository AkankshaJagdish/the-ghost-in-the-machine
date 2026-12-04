import copy
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import check_render_blueprint as c

ROOT = Path(__file__).resolve().parent.parent
DOC = yaml.safe_load((ROOT / "render.paid.yaml").read_text())
FREE = yaml.safe_load((ROOT / "render.yaml").read_text())


def mutated(fn):
    """Mutate the PAID document (services[0] is the backend pserv) and check it with the paid profile."""
    d = copy.deepcopy(DOC)
    fn(d)
    return c.check(d, "paid") + c.schema_errors(d)


def free_mutated(fn):
    d = copy.deepcopy(FREE)
    fn(d)
    return c.check(d, "free") + c.schema_errors(d)


def test_repo_blueprint_passes():
    assert c.check(DOC, "paid") == []
    assert c.schema_errors(DOC) == []


def test_free_blueprint_passes_and_has_only_free_web_services():
    assert c.check(FREE, "free") == []
    assert c.schema_errors(FREE) == []
    assert {s["type"] for s in FREE["services"]} == {"web"}
    assert {s["plan"] for s in FREE["services"]} == {"free"}
    assert {d["plan"] for d in FREE["databases"]} == {"free"}
    live = [ln for ln in (ROOT / "render.yaml").read_text().splitlines() if not ln.lstrip().startswith("#")]
    assert not any("pserv" in ln or "preDeployCommand" in ln for ln in live)


def test_free_profile_rejects_pserv_and_paid_plans():
    assert any("free profile" in e for e in free_mutated(lambda d: d["services"][0].update(type="pserv")))
    assert any("plan free" in e for e in free_mutated(lambda d: d["services"][1].update(plan="0.5c-512mb")))
    assert any("plan free" in e for e in free_mutated(lambda d: d["databases"][0].update(plan="0.1c-256mb")))


def test_free_profile_rejects_predeploy_and_disk_and_hostport():
    assert any("unknown keys" in e for e in free_mutated(lambda d: d["services"][0].update(preDeployCommand="x")))
    assert any("unknown keys" in e for e in free_mutated(lambda d: d["services"][0].update(disk={"name": "d"})))
    def f(d):
        d["services"][1]["envVars"].append(
            {"key": "BACKEND_HOSTPORT", "fromService": {"type": "pserv", "name": "ghost-backend", "property": "hostport"}}
        )
    assert any("BACKEND_HOSTPORT" in e for e in free_mutated(f))


def test_free_backend_needs_healthcheck_and_secret_group():
    def f(d):
        del d["services"][0]["healthCheckPath"]
    assert any("healthCheckPath" in e for e in free_mutated(f))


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
