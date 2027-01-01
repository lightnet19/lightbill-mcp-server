#!/usr/bin/env python3
"""Selaraskan MCP server dengan repo LightBill.

Membaca lightbill-app/src/lib/route-policy.ts dan src/app/api/**/route.ts, lalu:
  1. memverifikasi setiap panggilan (method + path) di server.py ada di backend & punya policy;
  2. menulis lightbill_mcp_server/permissions.py (izin LightBill per tool).

Pemakaian:
  python scripts/sync_lightbill.py /path/ke/LightBill          # verifikasi + tulis ulang permissions.py
  python scripts/sync_lightbill.py /path/ke/LightBill --check  # hanya verifikasi (exit 1 bila tidak sesuai)
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "lightbill_mcp_server" / "server.py"
OUT = ROOT / "lightbill_mcp_server" / "permissions.py"
OWNER_TOOLS: set[str] = set()  # tool tier "owner": tambah catatan izin khusus owner
# Izin tambahan yang diperiksa di dalam handler per aksi (tidak ada di route-policy); keberadaannya diverifikasi.
HANDLER_ACTIONS = {
    "lb_whatsapp_staff_hold_set": "MANAGE_MESSAGING",
    "lb_invoice_mark_paid": "VERIFY_PAYMENTS",
    "lb_job_create": "MANAGE_JOBS",
    "lb_job_delete": "MANAGE_JOBS",
    "lb_whatsapp_start": "MANAGE_MESSAGING",
    "lb_whatsapp_disconnect": "MANAGE_MESSAGING",
    "lb_whatsapp_stop": "MANAGE_MESSAGING",
    "lb_whatsapp_ai_settings_set": "MANAGE_MESSAGING",
}
OWNER_ACTIONS = {"lb_payment_gateway_set": "MANAGE_PAYMENT_SETTINGS (khusus owner)"}  # lib/auth.ts canOwnerAction
METHOD_RE = re.compile(r"export\s+(?:async\s+)?(?:function|const)\s+(GET|POST|PUT|PATCH|DELETE)\b")


def load_routes(app: Path) -> dict[str, set[str]]:
    routes = {}
    api = app / "src" / "app" / "api"
    for f in api.rglob("route.ts"):
        path = "/api/" + f.parent.relative_to(api).as_posix()
        routes[path] = set(METHOD_RE.findall(f.read_text(encoding="utf-8")))
    return routes


def load_policy(app: Path) -> dict[str, dict[str, str]]:
    src = (app / "src" / "lib" / "route-policy.ts").read_text(encoding="utf-8")
    policy: dict[str, dict[str, str]] = {}
    for line in src.splitlines():
        m = re.match(r"\s*'(/api/[^']+)':\s*\{(.*)\},?\s*$", line)
        if not m:
            continue
        entries = {}
        for meth, body in re.findall(r"(GET|POST|PUT|PATCH|DELETE):\s*\{([^}]*)\}", m.group(2)):
            kind = re.search(r"kind:\s*'(\w+)'", body).group(1)
            acts = re.findall(r"Action\.(\w+)", body)
            if kind == "staff":
                entries[meth] = acts[0]
            elif kind == "staffAnyOf":
                entries[meth] = " atau ".join(acts)
            elif kind == "anyStaff":
                entries[meth] = "staf mana pun"
            elif kind == "public":
                entries[meth] = "publik (tanpa izin)"
            else:
                entries[meth] = kind
        policy[m.group(1)] = entries
    return policy


def to_regex(route: str) -> re.Pattern:
    return re.compile("^" + re.sub(r"\[[^\]]+\]", "[^/]+", route) + "$")


def tool_calls(src: str) -> dict[str, list[tuple[str, str]]]:
    calls: dict[str, list[tuple[str, str]]] = {}
    for block in re.split(r"\n(?=@tool\()", src)[1:]:
        name = re.search(r"async def (lb_\w+)", block).group(1)
        raw = 'raw=True' in block.split("\n", 1)[0]
        found = []
        for meth, path in re.findall(r'_(?:request|call)\(\s*"(\w+)",\s*f?"([^"]+)"', block):
            found.append((meth, path))
        for path in re.findall(r'_find\(\s*f?"([^"]+)"', block):
            found.append(("GET", path))
        calls[name] = [("RAW", "")] if raw else found
        if block.startswith('@tool("owner"'):
            OWNER_TOOLS.add(name)
    return calls


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("lightbill", type=Path, help="root repo LightBill (berisi lightbill-app/)")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    app = args.lightbill / "lightbill-app"
    routes, policy = load_routes(app), load_policy(app)
    compiled = [(r, to_regex(r)) for r in routes]
    errors, perms = [], {}
    for name, calls in tool_calls(SERVER.read_text(encoding="utf-8")).items():
        if calls == [("RAW", "")]:
            perms[name] = "sesuai endpoint yang dipanggil (lihat src/lib/route-policy.ts)"
            continue
        if not calls:
            errors.append(f"{name}: tidak ada panggilan API terdeteksi")
            continue
        parts = []
        for meth, path in calls:
            concrete = re.sub(r"\{[^}]+\}", "X", path).split("?")[0]
            hit = next((r for r, rx in compiled if rx.match(concrete)), None)
            if not hit:
                errors.append(f"{name}: route tidak ada: {meth} {path}")
                continue
            if meth not in routes[hit]:
                errors.append(f"{name}: method {meth} tidak ada di {hit} (ada: {sorted(routes[hit])})")
                continue
            p = policy.get(hit, {}).get(meth)
            if not p:
                errors.append(f"{name}: tidak ada policy untuk {meth} {hit}")
                continue
            if p not in parts:
                parts.append(p)
        specific = [p for p in parts if p not in ("staf mana pun", "publik (tanpa izin)")]
        extra = HANDLER_ACTIONS.get(name)
        if extra:
            handler = app / "src" / "app" / (hit.lstrip("/") + "/route.ts")
            if f"Action.{extra}" not in handler.read_text(encoding="utf-8"):
                errors.append(f"{name}: Action.{extra} tidak lagi diperiksa di {hit}")
            elif extra not in specific:
                specific.append(extra)
        perms[name] = " + ".join(specific or parts)
        if name in OWNER_TOOLS:
            if name not in OWNER_ACTIONS:
                errors.append(f"{name}: tool owner tanpa entri OWNER_ACTIONS")
            else:
                perms[name] = f"{perms[name]} + {OWNER_ACTIONS[name]}"
    if errors:
        print("TIDAK SESUAI:\n  " + "\n  ".join(errors))
        return 1
    body = "".join(f'    "{k}": "{v}",\n' for k, v in sorted(perms.items()))
    content = ('"""Izin LightBill (src/lib/route-policy.ts) per tool. DIBANGKITKAN oleh scripts/sync_lightbill.py."""\n\n'
               "TOOL_PERMISSIONS: dict[str, str] = {\n" + body + "}\n")
    if args.check:
        if OUT.read_text(encoding="utf-8") != content:
            print("permissions.py usang: jalankan tanpa --check")
            return 1
        print(f"OK: {len(perms)} tool sesuai dengan LightBill")
        return 0
    OUT.write_text(content, encoding="utf-8")
    print(f"OK: {len(perms)} tool diverifikasi; permissions.py ditulis")
    return 0


if __name__ == "__main__":
    sys.exit(main())
