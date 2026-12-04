#!/usr/bin/env python3
"""Offline checks for render.yaml against facts from https://render.com/docs/blueprint-spec.

Two layers: (1) the JSON schema Render publishes (https://render.com/schema/render.yaml.json, vendored in
scripts/data/), and (2) project rules: key allowlists, plan ids from the documented tables, no secret literals,
shared region and env group. Usage: python scripts/check_render_blueprint.py [path/to/render.yaml]

Profiles: render.yaml is checked as "free" (only type web with plan free, database plan free, no pserv, no
pre-deploy command, backend health check set, BACKEND_URL entered by hand). render.paid.yaml (the documented
paid fallback) is checked as "paid". Override with --profile free|paid.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = Path(__file__).resolve().parent / "data" / "render.yaml.schema.json"

TOP_KEYS = {"databases", "services", "envVarGroups"}
SERVICE_KEYS = {
    "type", "name", "runtime", "region", "dockerContext", "dockerfilePath", "plan", "envVars", "healthCheckPath",
}
DB_KEYS = {"name", "plan", "region", "postgresMajorVersion", "databaseName", "user", "ipAllowList"}
GROUP_KEYS = {"name", "envVars"}
ENVVAR_KEYS = {"key", "value", "generateValue", "sync", "fromDatabase", "fromService", "fromGroup"}
FROM_DB_PROPS = {"connectionString", "host", "port", "user", "password", "database"}
FROM_SERVICE_PROPS = {"host", "port", "hostport"}
# Plan ids from the spec's tables (Web Service tab, Private Service tab, Render Postgres table).
WEB_PLANS = {"free", "0.5c-512mb", "1c-2g", "2c-4g", "2c-8g", "2c-16g", "4c-8g", "4c-16g", "4c-32g"}
PSERV_PLANS = WEB_PLANS - {"free"}
DB_PLANS = {"free", "0.1c-256mb", "0.5c-1g", "1c-2g", "1c-4g", "2c-4g", "2c-8g", "2c-16g", "4c-16g", "4c-32g"}
SECRET_NAME = re.compile(r"(SECRET|PASSWORD|TOKEN|API_KEY|_KEY)$")
# Private service plans must hold the measured YOLO peak RSS (about 502 MB) with headroom.
BACKEND_MIN_PLAN = "1c-2g"


def _env_entries(envvars: list, where: str, errors: list[str]) -> None:
    for e in envvars or []:
        extra = set(e) - ENVVAR_KEYS
        if extra:
            errors.append(f"{where}: unknown envVar keys {sorted(extra)}")
        if "fromGroup" in e:
            continue
        key = e.get("key", "?")
        sources = [k for k in ("value", "generateValue", "sync", "fromDatabase", "fromService") if k in e]
        if len(sources) != 1:
            errors.append(f"{where}: {key} must have exactly one value source, has {sources}")
        if "value" in e and SECRET_NAME.search(key) and str(e["value"]) != "":
            errors.append(f"{where}: {key} looks like a secret and has a literal value")
        if "sync" in e and e["sync"] is not False:
            errors.append(f"{where}: {key} sync must be false")
        if "fromDatabase" in e and e["fromDatabase"].get("property") not in FROM_DB_PROPS:
            errors.append(f"{where}: {key} bad fromDatabase property")
        if "fromService" in e:
            fs = e["fromService"]
            if fs.get("property") not in FROM_SERVICE_PROPS and "envVarKey" not in fs:
                errors.append(f"{where}: {key} bad fromService property")


def check(doc: dict, profile: str = "free") -> list[str]:
    errors: list[str] = []
    free = profile == "free"
    if set(doc) - TOP_KEYS:
        errors.append(f"unknown top-level keys {sorted(set(doc) - TOP_KEYS)}")
    services = doc.get("services", [])
    dbs = doc.get("databases", [])
    groups = {g["name"]: g for g in doc.get("envVarGroups", [])}
    for g in groups.values():
        if set(g) - GROUP_KEYS:
            errors.append(f"group {g['name']}: unknown keys")
        _env_entries(g.get("envVars", []), f"group {g['name']}", errors)

    regions = set()
    for d in dbs:
        if set(d) - DB_KEYS:
            errors.append(f"database {d.get('name')}: unknown keys {sorted(set(d) - DB_KEYS)}")
        if d.get("plan") not in DB_PLANS:
            errors.append(f"database {d.get('name')}: plan {d.get('plan')!r} not in documented table")
        if free and d.get("plan") != "free":
            errors.append(f"database {d.get('name')}: free profile requires plan free, got {d.get('plan')!r}")
        regions.add(d.get("region"))
        if d.get("ipAllowList") != []:
            errors.append("database must set ipAllowList: [] (private network only)")
    names = {s["name"]: s for s in services}
    for s in services:
        n = s.get("name")
        if set(s) - SERVICE_KEYS:
            errors.append(f"service {n}: unknown keys {sorted(set(s) - SERVICE_KEYS)}")
        if free and s.get("type") != "web":
            errors.append(f"{n}: free profile allows only type web (pserv and workers are not free), got {s.get('type')!r}")
        if free and s.get("plan") != "free":
            errors.append(f"{n}: free profile requires plan free, got {s.get('plan')!r}")
        if free and (s.get("type") == "web" and "healthCheckPath" not in s):
            errors.append(f"{n}: web service needs healthCheckPath")
        if s.get("type") == "pserv":
            if "healthCheckPath" in s:
                errors.append(f"{n}: healthCheckPath is for web services only")
            if s.get("plan") not in PSERV_PLANS:
                errors.append(f"{n}: pserv plan {s.get('plan')!r} not in documented table")
        elif s.get("type") == "web":
            if s.get("plan") not in WEB_PLANS:
                errors.append(f"{n}: web plan {s.get('plan')!r} not in documented table")
        else:
            errors.append(f"{n}: unexpected type {s.get('type')!r}")
        regions.add(s.get("region"))
        envs = s.get("envVars", [])
        _env_entries(envs, f"service {n}", errors)
        used = [e["fromGroup"] for e in envs if "fromGroup" in e]
        if "ghost-shared" not in used:
            errors.append(f"{n}: must use fromGroup ghost-shared")
        for e in envs:
            if "fromService" in e and e["fromService"].get("name") not in names:
                errors.append(f"{n}: fromService references unknown service")
            if "fromDatabase" in e and e["fromDatabase"].get("name") not in {d["name"] for d in dbs}:
                errors.append(f"{n}: fromDatabase references unknown database")
    if len(regions) != 1 or None in regions:
        errors.append(f"all resources must set one shared explicit region, got {sorted(map(str, regions))}")
    shared = groups.get("ghost-shared")
    if not shared or not any(e.get("key") == "PROXY_SHARED_SECRET" and e.get("generateValue") is True
                             for e in shared.get("envVars", [])):
        errors.append("ghost-shared must generate PROXY_SHARED_SECRET")
    be = names.get("ghost-backend", {})
    if not free and be.get("plan") != BACKEND_MIN_PLAN and be.get("plan") not in PSERV_PLANS - {"0.5c-512mb"}:
        errors.append("ghost-backend plan too small for the YOLO detector")
    if free:
        fe_env = {e.get("key"): e for e in names.get("ghost-frontend", {}).get("envVars", [])}
        if fe_env.get("BACKEND_URL", {}).get("sync") is not False:
            errors.append("ghost-frontend must declare BACKEND_URL with sync: false (public https URL entered by hand)")
        if "BACKEND_HOSTPORT" in fe_env:
            errors.append("ghost-frontend must not use BACKEND_HOSTPORT: free services cannot reach private services")
        for e in be.get("envVars", []):
            if "fromService" in e:
                errors.append("free backend must not be referenced over the private network")
    bkeys = {e.get("key") for e in be.get("envVars", [])}
    if not {"LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"} <= bkeys:
        errors.append("backend must declare LLM_API_KEY, LLM_BASE_URL, LLM_MODEL")
    for e in names.get("ghost-frontend", {}).get("envVars", []):
        if e.get("key", "").startswith("LLM_") or e.get("key", "").startswith("NEXT_PUBLIC_"):
            errors.append(f"frontend must not declare {e['key']}")
    if "TRUSTED_PROXIES" in bkeys:
        errors.append("TRUSTED_PROXIES must not be guessed in the Blueprint")
    return errors


def schema_errors(doc: dict) -> list[str]:
    import jsonschema

    validator = jsonschema.Draft202012Validator(json.loads(SCHEMA.read_text()))
    return [f"schema: {'/'.join(map(str, e.absolute_path))}: {e.message}" for e in validator.iter_errors(doc)]


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    path = Path(args[0]) if args else ROOT / "render.yaml"
    profile = "paid" if path.name == "render.paid.yaml" else "free"
    for i, a in enumerate(argv):
        if a == "--profile" and i + 1 < len(argv):
            profile = argv[i + 1]
            args = [x for x in args if x != profile]
            path = Path(args[0]) if args else path
    doc = yaml.safe_load(path.read_text())
    errors = check(doc, profile) + schema_errors(doc)
    for e in errors:
        print("FAIL", e)
    print(f"{path.name} ({profile}): OK" if not errors else f"{path.name} ({profile}): {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
