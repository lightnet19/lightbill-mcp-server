"""Dokumentasi tidak boleh melenceng dari kode (jumlah tool, tabel README, versi, CHANGELOG)."""
import json
import re
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:          # Python 3.10
    import tomli as tomllib

from lightbill_mcp_server import __version__
from lightbill_mcp_server import server as s

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
CHANGELOG = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def _counts():
    non_raw = {n: t for n, t in s.TIERS.items() if n not in s.RAW_TOOLS}
    return {t: sum(v == t for v in non_raw.values()) for t in ("read", "write", "admin", "owner")}


def test_versions_consistent():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    server_json = json.loads((ROOT / "server.json").read_text())
    assert pyproject == __version__ == server_json["version"] == server_json["packages"][0]["version"]


def test_package_descriptions_match_code():
    description = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["description"]
    registry = json.loads((ROOT / "server.json").read_text())["description"]
    assert f"{len(s.TIERS)} tools" in description and f"{len(s.TIERS)} tools" in registry
    assert len(registry) <= 100          # batas MCP Registry


def test_readme_counts_match_code():
    c, total = _counts(), len(s.TIERS)
    assert f"**{total} tools**" in README
    assert f"## 🛠️ Daftar Tools ({total})" in README
    assert f"hanya **{c['read']} tool baca**" in README
    assert f"({c['write']} tool: ubah data operasional)" in README
    assert f"({c['admin']} tool: hapus, uang" in README
    assert f"({c['owner']} tool: aksi khusus owner" in README


def test_readme_table_lists_every_tool_with_correct_tier():
    mark = {"read": "R", "write": "W", "admin": "A", "owner": "O"}
    rows = dict(re.findall(r"^\|[^|]*\| `(lb_\w+)` \| ([RWAO])(?: raw)? \|", README, re.M))
    assert set(rows) == set(s.TIERS)
    assert all(rows[n] == mark[t] for n, t in s.TIERS.items())


def test_changelog_has_current_version_and_history():
    assert f"## [{__version__}]" in CHANGELOG
    for v in ("0.1.2", "0.1.1", "0.1.0"):
        assert f"## [{v}]" in CHANGELOG


def test_readme_links_changelog_and_files_exist():
    assert "(CHANGELOG.md)" in README
    for f in ("CHANGELOG.md", "scripts/sync_lightbill.py", "scripts/live_check.py", "run.sh.example"):
        assert (ROOT / f).exists(), f
