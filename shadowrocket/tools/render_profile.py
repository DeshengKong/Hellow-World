"""Render two identical HOME entries and one separately selected emergency profile."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "@RULES_COMMIT@"
STUN = "@STUN_EXACT_HOSTS@"
PRIMARY = "we-neuro-shadowrocket.conf"
BACKUP = "we-neuro-shadowrocket-lax-emergency.conf"


def stun_rules():
    folder = ROOT / "rules" / "v31"
    manifest = json.loads((folder / "manifest.json").read_text())
    entry = next(item for item in manifest["files"] if item["file"] == "STUN.list")
    raw = (folder / "STUN.list").read_bytes()
    if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
        raise ValueError("STUN snapshot digest mismatch")
    names = [s.strip() for s in raw.decode().splitlines() if s.strip() and not s.startswith(("#", ";"))]
    if len(names) != entry["records"] or len(set(names)) != len(names):
        raise ValueError("Incomplete or duplicate STUN records")
    if not all(re.fullmatch(r"[a-z0-9-]+(?:[.][a-z0-9-]+)+", s) for s in names):
        raise ValueError("Only exact host names can be embedded")
    return "\n".join(f"DOMAIN,{s},WebRTC" for s in names)


def profile_text(commit):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Use a full immutable Git commit SHA")
    template = (ROOT / "profile.template.conf").read_text()
    if TOKEN not in template or template.count(STUN) != 1:
        raise ValueError("Missing or ambiguous template token")
    return template.replace(TOKEN, commit).replace(STUN, stun_rules())


def emergency(text):
    """Manual opt-in only. Preserve all business rules, including fixed META."""
    home, lax = "HOME-Verizon-LAX", "DMIT-LAX-TLS"
    out = []
    for line in text.splitlines():
        key = line.partition(" = ")[0]
        if line.startswith("# We Neuro Shadowrocket "):
            line += " - MANUAL LAX EMERGENCY"
        elif key == "update-url":
            line = line.replace("/" + PRIMARY, "/" + BACKUP)
        elif key in {"dns-server", "fallback-dns-server"}:
            line = line.replace("#proxy=" + home, "#proxy=" + lax)
        elif key in {"OpenAI", "Google", "Claude", "WebRTC"}:
            line = f"{key} = select,{lax},{home},policy-select-name={lax}"
        elif key == "出口检测":
            line = f"出口检测 = select,海外主力,{home},policy-select-name=海外主力"
        line = line.replace("Both encrypted resolvers use HOME", "Both encrypted resolvers use DMIT-LAX-TLS")
        line = line.replace("Exit checks default HOME", "Exit checks use the overseas selector (verify LAX)")
        line = line.replace("HOME default; manual LAX backup.", "manual emergency LAX default.")
        out.append(line)
    return "\n".join(out) + "\n"


def render(commit):
    text = profile_text(commit)
    backup = emergency(text)
    for name in (PRIMARY, "we-neuro-shadowrocket-home.conf"):
        (ROOT / name).write_bytes(text.encode())
    (ROOT / BACKUP).write_bytes(backup.encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rules-commit", default=None)
    args = parser.parse_args()
    render(args.rules_commit or json.loads((ROOT / "release.json").read_text())["rules_commit"])
