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


# The renderer consumes the locally verified V31 snapshots without reaching the network.
PIN = "0b68b068bf90011c5b908395d02d92832ed91c0f"
MANIFEST_SHA256 = "c38ec1f5cdbf6a69eb5f75b37c9ee212f608dc5254269ce10111bda99c836703"
INLINE = {
    "MainlandFinance": "DIRECT",
    "Facebook": "META",
    "YouTube": "YouTube",
    "ProtonMail": "ProtonMail",
    "GitHub": "GitHub",
    "Netflix": "Netflix",
    "Disney": "Disney+",
    "Max": "Max",
    "Spotify": "Spotify",
    "Telegram": "Telegram",
    "PayPal": "PayPal",
    "Twitter": "XAI体系",
    "Amazon": "Amazon",
    "TikTok": "TikTok",
    "Games": "游戏平台",
    "Apple": "苹果服务",
    "Microsoft": "微软服务",
    "BiliBili": "哔哩哔哩",
    "ChinaApps": "DIRECT",
    "LAN": "DIRECT",
    "China": "DIRECT",
}
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def checked_records(entry, raw):
    filename = entry["file"]
    if len(raw) != entry["bytes"] or hashlib.sha256(raw).hexdigest() != entry["sha256"]:
        raise ValueError(f"{filename}: snapshot size or digest mismatch")
    rows = [s for s in raw.decode("utf-8").splitlines() if s and not s.startswith(("#", ";"))]
    if not rows or len(rows) != entry["records"] or len(set(rows)) != len(rows):
        raise ValueError(f"{filename}: missing or duplicate records")
    for value in rows:
        host = value[1:] if value.startswith(".") else value
        if len(host) > 253 or not all(LABEL.fullmatch(label) for label in host.split(".")):
            raise ValueError(f"{filename}: invalid domain record {value!r}")
        if filename == "STUN.list" and (value.startswith(".") or "." not in host):
            raise ValueError("STUN requires exact host names")
    return rows


def snapshots():
    folder = ROOT / "rules" / "v31"
    manifest = (folder / "manifest.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Unreviewed V31 manifest")
    entries = {item["file"]: item for item in json.loads(manifest)["files"]}
    # The archived global table only serves as input to historical comparisons.
    used = {name + ".list" for name in INLINE} | {"STUN.list", "Google.list"}
    if set(entries) != used | {"Global.list"} or "Global.list" in used:
        raise ValueError("Unexpected snapshot coverage")
    return {name: checked_records(entries[name], (folder / name).read_bytes())
            for name in sorted(used)}


def projection(name, policy, rows):
    # Match one leading dot as a suffix, retaining apex, order and selector.
    lines = [f"# BEGIN v36 {name}.list ({len(rows)} records)"]
    for row in rows:
        if row.startswith("."):
            lines.append(f"DOMAIN-SUFFIX,{row[1:]},{policy}")
        else:
            lines.append(f"DOMAIN,{row},{policy}")
    lines.append(f"# END v36 {name}.list")
    return "\n".join(lines)


def profile_text(commit):
    if commit != PIN:
        raise ValueError("Snapshot revision differs from the reviewed V31 inputs")
    template = (ROOT / "profile.template.conf").read_text(encoding="utf-8")
    sources = snapshots()
    replacements = {STUN: "\n".join(f"DOMAIN,{s},WebRTC" for s in sources["STUN.list"])}
    for name, policy in INLINE.items():
        replacements[f"@EMBED_{name}@"] = projection(name, policy, sources[name + ".list"])
    for token, content in replacements.items():
        if template.count(token) != 1 or token not in template.splitlines():
            raise ValueError(f"Missing, misplaced or duplicate token {token}")
        template = template.replace(token, content)
    if template.count(TOKEN) != 1 or f"# Rules snapshot: {TOKEN}" not in template.splitlines():
        raise ValueError("Expected the immutable snapshot heading only")
    text = template.replace(TOKEN, commit)
    if re.search(r"@[A-Za-z0-9_]+@", text):
        raise ValueError("Unresolved template token")
    if re.search(r"(?im)^\s*(?:DOMAIN-SET|RULE-SET)\s*,", text):
        raise ValueError("Remote rule references are not allowed in v36 Slim")
    return text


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


def render(commit, check=False):
    text = profile_text(commit)
    backup = emergency(text)
    outputs = {PRIMARY: text, "we-neuro-shadowrocket-home.conf": text, BACKUP: backup}
    # Validate every source and finish generating both modes before writing anything.
    for name, contents in outputs.items():
        path = ROOT / name
        if check:
            if path.read_bytes() != contents.encode("utf-8"):
                raise ValueError(f"Stale generated file: {name}")
        else:
            path.write_bytes(contents.encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rules-commit", default=None)
    parser.add_argument("--check", action="store_true", help="Verify all three generated files without writing")
    args = parser.parse_args()
    render(args.rules_commit or json.loads((ROOT / "release.json").read_text())["rules_commit"], args.check)
