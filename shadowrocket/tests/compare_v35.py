"""Compare v36 with the approved v35 bytes. Local files only, no network calls."""
import argparse
from collections import Counter
from hashlib import sha256
import ipaddress
import json
from pathlib import Path
from test_routing import Profile, active, CONFIG, BACKUP, ROOT

OLD = {
    CONFIG: "bf10ea018096c29bf567e9e70f242445801ed5478ffa120a0aeca219a76a4526",
    BACKUP: "e6a2566c5fe3bd8948b37591e3d4726bfee6323c03913f50566c47bfe871f438",
}
EXITS = {"cloudflare.com", "icanhazip.com", "ipv4.icanhazip.com", "ipv6.icanhazip.com"}
VOICE = "dc02a63459b8ecec042ce70e90a2470424103901cdae97b73cd2ec35e55dddcf"
DATA = ROOT / "rules" / "v31"


def require(ok, description):
    if not ok:
        raise ValueError(description)


def missing_cases(reference, dest):
    finance = [r.lstrip(".") for r in active((DATA / "MainlandFinance.list").read_text())]
    paypal = [r.lstrip(".") for r in active((DATA / "PayPal.list").read_text())]
    cases = {}
    for label, missing in [
        ("finance_only", {"MainlandFinance.list"}),
        ("finance_and_china", {"MainlandFinance.list", "China.list"}),
        ("paypal_only", {"PayPal.list"}),
        ("all_remote", {r["file"] for r in Profile(reference).remotes}),
    ]:
        cases[label] = {}
        for version, path in (("v35", reference), ("v36", dest)):
            profile = Profile(path, unavailable=missing)
            cases[label][version] = {
                "finance": dict(Counter(profile.route(h)[0] for h in finance)),
                "paypal": dict(Counter(profile.route(h)[0] for h in paypal)),
            }
        require(cases[label]["v36"] == {"finance": {"DIRECT": 264}, "paypal": {"PayPal": 246}}, label)
    require(cases["finance_only"]["v35"]["finance"] == {"DIRECT": 212, "海外主力": 52}, "v35 finance")
    require(cases["finance_and_china"]["v35"]["finance"] == {"海外主力": 264}, "v35 double loss")
    require(cases["all_remote"]["v35"]["finance"] == {"海外主力": 264}, "v35 total loss")
    require(cases["paypal_only"]["v35"]["paypal"] == {"DIRECT": 12, "海外主力": 234}, "v35 PayPal")
    return cases


def compare(folder, target, rows, voice):
    reference = folder / target.name
    require(sha256(reference.read_bytes()).hexdigest() == OLD[target], "Wrong v35 file: " + str(reference))
    old, new = Profile(reference), Profile(target)
    for section in ("General", "Proxy", "Proxy Group", "Host"):
        require(old.sections[section] == new.sections[section], "Changed section: " + section)
    # The original first-match algorithm is run on each record, including duplicates across files.
    changed = {}
    for host in rows + sorted(EXITS):
        before, after = old.route(host)[:2], new.route(host)[:2]
        if before != after:
            require(host in EXITS and before[0] == "海外主力" and after[0] == "出口检测",
                    (host, before, after))
            changed[host] = [before, after]
    require(set(changed) == EXITS, "Missing intended change")
    require(not new.remotes, "Unexpected runtime ruleset")
    missing = {r["file"] for r in old.remotes}
    down = Profile(target, unavailable=missing)
    residual = []
    for case in json.loads((ROOT / "tests/service-cases.json").read_text())["tests"]:
        args = {k: case[k] for k in ("host", "address", "port", "protocol", "country") if k in case}
        normal, outage = new.route(**args)[:2], down.route(**args)[:2]
        if normal != outage:
            residual.append(dict(id=case["id"], host=case.get("host"), normal=normal, outage=outage))
    require(not residual, ("Unexpected service changes without remote tables", residual))
    result = dict(records=len(rows), distinct_hosts=len(set(rows)),
                  changed_in_snapshots=sorted(set(rows).intersection(changed)), approved_changes=changed,
                  unexpected_changes=0, missing=missing_cases(reference, target),
                  service_cases_changed_when_all_remotes_missing=residual)
    if voice:
        blob = voice.read_bytes()
        require(sha256(blob).hexdigest() == VOICE, "Unexpected voice snapshot")
        ips = {ipaddress.ip_network(x["ipv4Prefix"]) for x in json.loads(blob)["prefixes"]}
        require(len(ips) == 859 and all(x.prefixlen == 32 for x in ips), "Unexpected voice ranges")
        result["voice"] = {}
        for proto, port in [("UDP", 3478), ("TCP", 443)]:
            counts = Counter()
            for network in ips:
                args = dict(address=str(network.network_address), protocol=proto, port=port)
                v = new.route(**args)[:2]
                require(old.route(**args)[:2] == v, ("voice delta", args))
                counts[v[0]] += 1
            result["voice"][f"{proto}/{port}"] = dict(counts)
        require(result["voice"] == {"UDP/3478": {"WebRTC": 859},
                                    "TCP/443": {"OpenAI": 2, "海外主力": 857}}, "voice coverage")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True, help="v35 shadowrocket folder")
    parser.add_argument("--voice", type=Path, help="Optional locked 2026-12-11 voice JSON")
    parser.add_argument("--mode", choices=["home", "manual", "both"], default="both")
    args = parser.parse_args()
    rows = []
    for item in json.loads((DATA / "manifest.json").read_text())["files"]:
        content = (DATA / item["file"]).read_bytes()
        require(sha256(content).hexdigest() == item["sha256"], item["file"])
        rows.extend(s.lstrip(".") for s in active(content.decode()))
    require(len(rows) == 45102, "Incomplete snapshot set")
    report = {mode: compare(args.baseline, path, rows, args.voice)
              for mode, path in (("home", CONFIG), ("manual", BACKUP)) if args.mode in (mode, "both")}
    print(json.dumps(report, ensure_ascii=False, indent=2))
