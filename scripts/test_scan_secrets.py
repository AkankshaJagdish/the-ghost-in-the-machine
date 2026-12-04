import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import scan_secrets

# Fake keys are assembled at runtime so this file does not trip the scanner.
FAKE_KEY = "sk" + "-" + "A1b2C3d4E5f6G7h8I9j0K1l2"


def test_detects_planted_key(tmp_path: Path) -> None:
    (tmp_path / "leak.py").write_text(f'KEY = "{FAKE_KEY}"\n')
    findings = scan_secrets.scan_tree(tmp_path)
    assert len(findings) == 1
    assert scan_secrets.main(["x", str(tmp_path)]) == 1


def test_detects_generic_assignment(tmp_path: Path) -> None:
    (tmp_path / "c.ts").write_text('const api' + '_key = "abcdefghijklmnop1234";\n')
    assert scan_secrets.scan_tree(tmp_path)


def test_detects_env_file(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("X=1\n")
    assert scan_secrets.scan_tree(tmp_path)


def test_clean_tree_passes(tmp_path: Path) -> None:
    (tmp_path / "ok.py").write_text("x = 1\n")
    (tmp_path / ".env.example").write_text("LLM_API_KEY=\n")
    assert scan_secrets.main(["x", str(tmp_path)]) == 0


def test_skips_node_modules(tmp_path: Path) -> None:
    d = tmp_path / "node_modules"
    d.mkdir()
    (d / "a.js").write_text(f'k="{FAKE_KEY}"')
    assert scan_secrets.scan_tree(tmp_path) == []


def test_mcp_server_lists_assets() -> None:
    import asset_mcp_server

    resp = asset_mcp_server.handle(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "list_assets", "arguments": {"label": "mirror"}}}
    )
    assert resp is not None and "mirror-reflection" in resp["result"]["content"][0]["text"]
