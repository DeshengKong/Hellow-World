#!/usr/bin/env python3
"""Static first-match regression suite for the generated profile.

This is an independent, limited model of the rule forms used by this profile,
not the Shadowrocket engine. It does not test DNS transport, TUN bypasses,
cached device selections, QUIC blocking, app attribution, or real egress IPs.
"""
from __future__ import annotations

import fnmatch
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import unittest
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "we-neuro-shadowrocket.conf"
BACKUP = ROOT / "we-neuro-shadowrocket-lax-emergency.conf"
CANONICAL = "https://raw.githubusercontent.com/DeshengKong/Hellow-World/master/shadowrocket/we-neuro-shadowrocket.conf"
BYBIT_NODE = "🇨🇳 台湾高级 IEPL 专线 1"
STATIC_NODES = {"HOME-Verizon-LAX", "DMIT-LAX-TLS", "DMIT-TYO-TLS", "美国高级 IEPL 专线 2"}
REGIONAL_NODES = {"香港高级 IEPL 专线 3", "台湾高级 IEPL 专线 1", "日本高级 IEPL 专线 1",
                  "新加坡高级 IEPL 专线 2", "韩国高级 IEPL 专线 1", "美国高级 IEPL 专线 3"}
IP_RULES = {"IP-CIDR", "IP-CIDR6"}
GOOGLE_SHARED_SNAPSHOT_SUFFIXES = {
    ".appspot.com", ".cloudfunctions.net", ".firebaseapp.com", ".firebaseio.com",
    ".gateway.dev", ".gcr.io", ".run.app", ".web.app",
}
VOICE_TCP_NETWORKS = {ipaddress.IPv4Network("20.168.48.117/32"), ipaddress.IPv4Network("40.118.236.137/32")}


# Target, suffix count and exact count. These are independent expectations for the fixed snapshot.
EMBEDDED = {
    "MainlandFinance": ("DIRECT", 256, 8),
    "Facebook": ("META", 543, 0),
    "YouTube": ("YouTube", 179, 0),
    "ProtonMail": ("ProtonMail", 5, 0),
    "GitHub": ("GitHub", 30, 0),
    "Netflix": ("Netflix", 27, 3),
    "Disney": ("Disney+", 164, 0),
    "Max": ("Max", 41, 0),
    "Spotify": ("Spotify", 20, 6),
    "Telegram": ("Telegram", 22, 2),
    "PayPal": ("PayPal", 246, 0),
    "Twitter": ("XAI体系", 26, 0),
    "Amazon": ("Amazon", 179, 0),
    "TikTok": ("TikTok", 27, 4),
    "Games": ("游戏平台", 655, 20),
    "Apple": ("苹果服务", 1548, 9),
    "Microsoft": ("微软服务", 608, 1),
    "BiliBili": ("哔哩哔哩", 62, 53),
    "ChinaApps": ("DIRECT", 387, 3),
    "LAN": ("DIRECT", 115, 9),
    "China": ("DIRECT", 3670, 17),
}


def active(text):
    # A # inside a DNS URL is data. Only whole comment lines are ignored.
    return [s.strip() for s in text.splitlines() if s.strip() and not s.lstrip().startswith(("#", ";"))]


def labels(host):
    parts = host.lower().rstrip(".").split(".")
    return {".".join(parts[i:]) for i in range(len(parts))}


class Profile:
    def __init__(self, path=CONFIG, unavailable=()):
        self.text = path.read_text()
        self.sections = {}
        section = None
        for line in active(self.text):
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1]
                if section in self.sections:
                    raise ValueError("Duplicate section: " + section)
                self.sections[section] = []
            else:
                if section is None:
                    raise ValueError("Content before a section")
                self.sections[section].append(line)
        self.general = dict(line.split(" = ", 1) for line in self.sections["General"])
        self.groups = {}
        for line in self.sections["Proxy Group"]:
            name, body = line.split(" = ", 1)
            fields = body.split(",")
            params = dict(f.split("=", 1) for f in fields[1:] if "=" in f)
            members = [f for f in fields[1:] if "=" not in f]
            if name in self.groups:
                raise ValueError("Duplicate group: " + name)
            self.groups[name] = {"kind": fields[0], "members": members, "params": params}
        self.rules = []
        self.remotes = []
        self.snapshot_shas = set()
        for line in self.sections["Rule"]:
            kind, rest = line.split(",", 1)
            rule = {"kind": kind, "line": line}
            if kind == "AND":
                match = re.fullmatch(
                    r"\(\(PROTOCOL,(UDP|TCP)\),\(DEST-PORT,(\d+)\)(?:,\(IP-CIDR,([^,()]+),no-resolve\))?\),(.+)",
                    rest,
                )
                if not match:
                    raise ValueError("Unsupported AND: " + line)
                protocol, port, network, policy = match.groups()
                rule.update(protocol=protocol, port=int(port), policy=policy)
                if network:
                    rule["network"] = ipaddress.IPv4Network(network)
            elif kind == "FINAL":
                rule["policy"] = rest
            else:
                fields = rest.split(",")
                rule.update(value=fields[0], policy=fields[1], flags=fields[2:])
            if kind == "DOMAIN-SET":
                url = urlsplit(rule["value"])
                match = re.fullmatch(r"/DeshengKong/Hellow-World/([0-9a-f]{40})/shadowrocket/rules/v31/([A-Za-z]+\.list)", url.path)
                if url.scheme != "https" or url.netloc != "raw.githubusercontent.com" or not match or url.query or url.fragment:
                    raise ValueError("Non-immutable remote URL: " + rule["value"])
                self.snapshot_shas.add(match[1])
                rule["file"] = match[2]
                # A failed request with no usable cache is modeled as an empty set.
                # Whether the native app starts in this condition requires device testing.
                lines = [] if match[2] in unavailable else active((ROOT / "rules" / "v31" / match[2]).read_text())
                if any("," in s or "*" in s for s in lines):
                    raise ValueError("Non-domain content in DOMAIN-SET")
                rule["exact"] = {s for s in lines if not s.startswith(".")}
                rule["suffix"] = {s[1:] for s in lines if s.startswith(".")}
                self.remotes.append(rule)
            elif kind in IP_RULES:
                rule["network"] = ipaddress.ip_network(rule["value"])
                required_version = 6 if kind == "IP-CIDR6" else 4
                if rule["network"].version != required_version:
                    raise ValueError("IP rule has the wrong address family: " + line)
            elif kind not in {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-WILDCARD", "AND", "GEOIP", "FINAL"}:
                raise ValueError("Unsupported rule type: " + kind)
            self.rules.append(rule)

    def resolve(self, policy, overrides=None, seen=()):
        overrides = overrides or {}
        if policy in seen:
            raise ValueError("Policy cycle: " + " -> ".join(seen + (policy,)))
        if policy in overrides:
            return self.resolve(overrides[policy], overrides, seen + (policy,))
        if policy not in self.groups:
            return policy
        group = self.groups[policy]
        default = group["params"].get("policy-select-name")
        if not default:
            if policy == "Bybit":
                default = BYBIT_NODE  # Fixture, not a claim about the device inventory.
            elif policy == "韩国节点":
                default = "韩国高级 IEPL 专线 1"
            elif group["members"]:
                default = group["members"][0]
            else:
                raise ValueError("No fixture selection: " + policy)
        return self.resolve(default, overrides, seen + (policy,))

    def route(self, host="", protocol="TCP", port=443, address=None, country=None, overrides=None):
        host = host.lower().rstrip(".")
        suffixes = labels(host) if host else set()
        ip = ipaddress.ip_address(address) if address else None
        for rule in self.rules:
            kind = rule["kind"]
            matched = False
            if kind == "DOMAIN":
                matched = host == rule["value"]
            elif kind == "DOMAIN-SUFFIX":
                matched = rule["value"] in suffixes
            elif kind == "DOMAIN-WILDCARD":
                matched = fnmatch.fnmatchcase(host, rule["value"])
            elif kind == "DOMAIN-SET":
                matched = host in rule["exact"] or bool(suffixes & rule["suffix"])
            elif kind in IP_RULES:
                matched = ip is not None and ip.version == rule["network"].version and ip in rule["network"]
            elif kind == "AND":
                network = rule.get("network")
                matched = (protocol == rule["protocol"] and port == rule["port"]
                           and (network is None or ip is not None and ip in network))
            elif kind == "GEOIP":
                matched = country == rule["value"]  # Caller-supplied fixture, no GeoIP database.
            elif kind == "FINAL":
                matched = True
            if matched:
                return rule["policy"], self.resolve(rule["policy"], overrides), rule["line"]
        raise ValueError("No final rule")


class RoutingRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = Profile()
        cls.backup = Profile(BACKUP)
        cls.finance = json.loads((ROOT / "tests" / "finance-cases.json").read_text())
        cls.service = json.loads((ROOT / "tests" / "service-cases.json").read_text())

    def assert_case(self, case, overrides=None):
        result = self.profile.route(host=case.get("host", ""), protocol=case.get("protocol", "TCP"),
                                    port=case.get("port", 443), address=case.get("address"),
                                    country=case.get("country"), overrides=overrides)
        if "expected_rule_policy_any" in case:
            self.assertIn(result[0], case["expected_rule_policy_any"], result[2])
        expected = case["expected_policy"]
        if overrides and result[0] == "海外主力":
            expected = self.profile.resolve("海外主力", overrides)
        self.assertIn(result[1], [expected] + case.get("expected_policy_aliases", []), result[2])

    def test_financial_domains_and_boundaries(self):
        for case in self.finance["tests"]:
            with self.subTest(id=case["id"], host=case["host"]):
                self.assert_case(case)

    def test_financial_invariants_after_overseas_selection_changes(self):
        for overrides in self.finance["policy_overrides_for_adversarial_recheck"]:
            for case in self.finance["tests"]:
                with self.subTest(id=case["id"], overrides=overrides):
                    self.assert_case(case, overrides)

    def test_service_routing_and_known_collisions(self):
        for case in self.service["tests"]:
            with self.subTest(id=case["id"], host=case.get("host"), address=case.get("address")):
                self.assert_case(case)

    def test_bybit_filter_accepts_only_line_one(self):
        regex = self.profile.groups["Bybit"]["params"]["policy-regex-filter"]
        for case in self.finance["bybit_node_filter_tests"]:
            with self.subTest(node=case["name"]):
                self.assertEqual(bool(re.search(regex, case["name"])), case["should_match"])
        self.assertEqual(self.profile.groups["Bybit"]["members"], [])
        self.assertEqual(self.profile.groups["Bybit"]["params"]["select"], "0")

    def test_groups_defined_acyclic_and_financial_groups_removed(self):
        removed = {"N26", "Starryblu", "Wise", "IBKR", "嘉信", "OKX"}
        self.assertFalse(removed & self.profile.groups.keys())
        self.assertEqual(self.profile.groups["Coinbase"]["members"], ["DMIT-LAX-TLS"])
        terminals = STATIC_NODES | REGIONAL_NODES | {"DIRECT", "REJECT", "PROXY", BYBIT_NODE}
        known = terminals | self.profile.groups.keys()
        for name, group in self.profile.groups.items():
            with self.subTest(group=name):
                self.assertEqual(group["kind"], "select")
                self.assertTrue(set(group["members"]) <= known)
                self.assertIn(self.profile.resolve(name), terminals)
                if "policy-regex-filter" in group["params"]:
                    re.compile(group["params"]["policy-regex-filter"])
        for rule in self.profile.rules:
            self.assertIn(rule["policy"], known)
        # Validate every selectable group edge, not just the current default path.
        def visit(name, trail=()):
            self.assertNotIn(name, trail, " -> ".join(trail + (name,)))
            group = self.profile.groups[name]
            edges = list(group["members"])
            edges.append(group["params"].get("policy-select-name", ""))
            for child in edges:
                if child in self.profile.groups:
                    visit(child, trail + (name,))
        for name in self.profile.groups:
            visit(name)
        self.assertEqual(self.profile.rules[-1]["kind"], "FINAL")
        self.assertEqual(sum(r["kind"] == "FINAL" for r in self.profile.rules), 1)

    def test_shared_google_selection_and_independent_webrtc(self):
        for name in ("Google", "Claude", "OpenAI", "WebRTC", "出口检测"):
            self.assertEqual(self.profile.resolve(name), "HOME-Verizon-LAX")
        self.assertEqual(self.profile.groups["YouTube"]["members"], ["Google"])
        for host in ["www.youtube.com", "rr1.googlevideo.com", "gemini.google.com", "colab.research.google.com", "antigravity.google"]:
            with self.subTest(host=host):
                self.assertEqual(self.profile.route(host, overrides={"Google": "DMIT-LAX-TLS"})[1], "DMIT-LAX-TLS")
        self.assertEqual(self.profile.route("stun.l.google.com", protocol="UDP", port=19302,
                                          overrides={"Google": "DMIT-LAX-TLS"})[1], "HOME-Verizon-LAX")

    def test_embedded_stun_hosts_and_siblings(self):
        hosts = active((ROOT / "rules/v31/STUN.list").read_text())
        self.assertEqual(len(hosts), 350)
        self.assertEqual(len(set(hosts)), 350)
        ports = [("UDP", 3478), ("UDP", 5349), ("UDP", 19302), ("UDP", 5000), ("TCP", 443), ("TCP", 3478)]
        for p, node in [(self.profile, "HOME-Verizon-LAX"), (self.backup, "DMIT-LAX-TLS")]:
            exact = [r["value"] for r in p.rules if r["kind"] == "DOMAIN" and r["policy"] == "WebRTC"]
            self.assertEqual(exact, hosts)
            for host in hosts:
                for protocol, port in ports:
                    with self.subTest(host=host, protocol=protocol, port=port, node=node):
                        self.assertEqual(p.route(host, protocol, port),
                                         ("WebRTC", node, f"DOMAIN,{host},WebRTC"))
            for host in ("www.hitv.com", "www.miwifi.com", "www.var6.cn", "x.stun.hitv.com"):
                self.assertEqual(p.route(host)[:2], ("DIRECT", "DIRECT"))
            self.assertEqual(p.route("stun.hitv.com", "UDP", 3478, "192.168.1.1")[0], "DIRECT")

    def test_meta_bounded_tcp_fallback(self):
        for p in (self.profile, self.backup):
            tcp = [r for r in p.rules if r["kind"] == "AND" and r["protocol"] == "TCP"]
            self.assertEqual(tcp, p.rules[-4:-1])
            self.assertEqual(tcp[0]["line"], "AND,((PROTOCOL,TCP),(DEST-PORT,443),(IP-CIDR,157.240.1.0/24,no-resolve)),META")
            for last in range(256):
                self.assertEqual(p.route(address=f"157.240.1.{last}")[:2], ("META", "HOME-Verizon-LAX"))
            for address in ("157.240.0.255", "157.240.2.0"):
                self.assertEqual(p.route(address=address)[0], "海外主力")
            addr = "157.240.1.1"
            self.assertEqual(p.route(address=addr, port=8443)[0], "海外主力")
            self.assertEqual(p.route(address=addr, protocol="UDP")[0], "海外主力")
            self.assertEqual(p.route(address=addr, protocol="UDP", port=3478)[0], "WebRTC")
            self.assertEqual(p.route(address=addr, country="CN")[0], "DIRECT")
            for host, policy in [("api.tech26.de", "DIRECT"), ("www.psbc.cn", "DIRECT"),
                                 ("chatgpt.com", "OpenAI"), ("www.instagram.com", "META")]:
                self.assertEqual(p.route(host, address=addr)[0], policy)

    def test_manual_emergency_is_isolated(self):
        base, alt = self.profile, self.backup
        self.assertEqual(base.rules, alt.rules)
        self.assertEqual(len(base.rules), 10251)
        self.assertEqual(len(base.groups), 35)
        self.assertEqual(alt.sections["Proxy"], [])
        self.assertEqual(alt.sections["Host"], base.sections["Host"])
        expected = dict(base.general)
        expected["update-url"] = CANONICAL.rsplit("/", 1)[0] + "/" + BACKUP.name
        for key in ("dns-server", "fallback-dns-server"):
            expected[key] = expected[key].replace("HOME-Verizon-LAX", "DMIT-LAX-TLS")
        self.assertEqual(alt.general, expected)
        changed = {"OpenAI", "Google", "Claude", "WebRTC", "出口检测"}
        self.assertEqual(set(alt.groups), set(base.groups))
        self.assertEqual({k for k in base.groups if base.groups[k] != alt.groups[k]}, changed)
        for key in changed:
            self.assertEqual(set(alt.groups[key]["members"]), set(base.groups[key]["members"]))
            self.assertEqual(alt.resolve(key), "DMIT-LAX-TLS")
        self.assertEqual(alt.resolve("META"), "HOME-Verizon-LAX")
        for case in self.finance["tests"] + self.service["tests"]:
            query = {k: case[k] for k in ("host", "protocol", "port", "address", "country") if k in case}
            policy = base.route(**query)[0]
            self.assertEqual(alt.route(**query)[:2], (policy, alt.resolve(policy)))
        for network in VOICE_TCP_NETWORKS:
            addr = network.network_address
            for p, node in [(base, "HOME-Verizon-LAX"), (alt, "DMIT-LAX-TLS")]:
                self.assertEqual(p.route(address=addr)[1], node)
                self.assertEqual(p.route(address=addr, protocol="UDP", port=3478)[1], node)

    def test_dns_is_node_bound_and_has_no_system_fallback(self):
        general = self.profile.general
        for key in ("dns-server", "fallback-dns-server"):
            urls = general[key].split(",")
            self.assertEqual(len(urls), 1)
            url = urlsplit(urls[0])
            self.assertEqual(url.scheme, "https")
            self.assertEqual(parse_qs(url.fragment), {"proxy": ["HOME-Verizon-LAX"]})
            self.assertNotIn("ecs", parse_qs(url.fragment))
        self.assertEqual(general["proxy-dns-server"], "223.5.5.5,119.29.29.29")
        self.assertEqual(general["dns-direct-system"], "true")
        self.assertEqual(general["dns-direct-fallback-proxy"], "false")
        self.assertEqual(general["ipv6"], "false")
        self.assertEqual(general["udp-policy-not-supported-behaviour"], "REJECT")
        self.assertEqual(general["block-quic"], "all-proxy")
        self.assertEqual(self.profile.sections["Host"], ["localhost = 127.0.0.1"])

    def test_no_credentials_or_unreviewed_broad_rule_types(self):
        self.assertEqual(self.profile.sections["Proxy"], [])
        allowed = {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-WILDCARD", "AND", "GEOIP", "FINAL"} | IP_RULES
        self.assertTrue({r["kind"] for r in self.profile.rules} <= allowed)
        ips = [r for r in self.profile.rules if r["kind"] in IP_RULES]
        self.assertEqual(len(ips), 41)  # 3 management + 18 local + 14 Telegram + 5 Google + 1 Apple.
        self.assertEqual(sum(r["kind"] == "IP-CIDR6" for r in ips), 10)
        self.assertEqual(sum(r["policy"] == "Telegram" for r in ips), 14)
        self.assertTrue(all(r["flags"] == ["no-resolve"] for r in ips))
        self.assertEqual([r["value"] for r in self.profile.rules if r["kind"] == "DOMAIN-WILDCARD"],
                         ["*mask*.apple-dns.net", "*mask*.icloud.com", "*siri*.apple.com"])

    def test_immutable_snapshots_hashes_and_compatibility_alias(self):
        self.assertEqual(self.profile.snapshot_shas, set())
        self.assertEqual(self.profile.remotes, [])
        manifest = json.loads((ROOT / "rules" / "v31" / "manifest.json").read_text())
        expected = {r["file"] for r in manifest["files"]} - {"Global.list", "Google.list", "STUN.list"}
        blocks = re.findall(r"^# BEGIN v36 (\w+\.list) ", self.profile.text, re.M)
        self.assertEqual(len(blocks), 21)
        self.assertEqual(set(blocks), expected)
        self.assertNotIn("Global.list", self.profile.text)
        for item in manifest["files"]:
            with self.subTest(file=item["file"]):
                payload = (ROOT / "rules" / "v31" / item["file"]).read_bytes()
                self.assertEqual(hashlib.sha256(payload).hexdigest(), item["sha256"])
                self.assertEqual(len(payload), item["bytes"])
                self.assertEqual(len(active(payload.decode())), item["records"])
        exclusions = json.loads((ROOT / "domain-exclusions.json").read_text())["exclusions"]
        applied = {(r["source_id"], r["record"]) for item in manifest["files"] for r in item["removed_domains"]}
        self.assertEqual(applied, {(e["source_id"], e["record"]) for e in exclusions})
        self.assertEqual(CONFIG.read_bytes(), (ROOT / "we-neuro-shadowrocket-home.conf").read_bytes())
        self.assertEqual(self.profile.general["update-url"], CANONICAL)
        sha = "0b68b068bf90011c5b908395d02d92832ed91c0f"
        template = (ROOT / "profile.template.conf").read_text().replace("@RULES_COMMIT@", sha)
        names = active((ROOT / "rules/v31/STUN.list").read_text())
        projection = "\n".join("DOMAIN," + name + ",WebRTC" for name in names)
        template = template.replace("@STUN_EXACT_HOSTS@", projection)
        for name, (policy, _, _) in EMBEDDED.items():
            rows = active((ROOT / "rules/v31" / (name + ".list")).read_text())
            lines = [f"# BEGIN v36 {name}.list ({len(rows)} records)"]
            for row in rows:
                kind = "DOMAIN-SUFFIX" if row.startswith(".") else "DOMAIN"
                lines.append(f"{kind},{row.lstrip('.')},{policy}")
            lines.append(f"# END v36 {name}.list")
            template = template.replace(f"@EMBED_{name}@", "\n".join(lines))
        self.assertEqual(self.profile.text, template)
        release = ROOT / "release.json"
        if release.exists():
            self.assertEqual(json.loads(release.read_text())["rules_commit"], sha)

    def test_google_projection_preserves_order_and_scopes_tenants(self):
        start = self.profile.text.index("# Google.list projected from ")
        end = self.profile.text.index("\n\n", start)
        source = active((ROOT / "rules" / "v31" / "Google.list").read_text())
        self.assertEqual(set(source) & GOOGLE_SHARED_SNAPSHOT_SUFFIXES, GOOGLE_SHARED_SNAPSHOT_SUFFIXES)
        expected = []
        for domain in source:
            if domain in GOOGLE_SHARED_SNAPSHOT_SUFFIXES:
                continue
            kind = "DOMAIN-SUFFIX" if domain.startswith(".") else "DOMAIN"
            expected.append(f"{kind},{domain.lstrip('.')},Google")
        self.assertEqual(active(self.profile.text[start:end]), expected)
        self.assertEqual(self.profile.route("lh3.googleusercontent.com")[:2], ("Google", "HOME-Verizon-LAX"))
        for suffix in sorted(GOOGLE_SHARED_SNAPSHOT_SUFFIXES | {".pkg.dev"}):
            with self.subTest(suffix=suffix):
                self.assertEqual(self.profile.route("synthetic-tenant" + suffix)[:2], ("海外主力", "DMIT-LAX-TLS"))

    def test_exact_voice_fallback_and_financial_priority(self):
        tcp = [r for r in self.profile.rules if r["kind"] == "AND" and r["protocol"] == "TCP"
               and r["policy"] == "OpenAI"]
        self.assertEqual(self.profile.rules[-3:-1], tcp)
        self.assertEqual({r["network"] for r in tcp}, VOICE_TCP_NETWORKS)
        self.assertEqual({(r["port"], r["policy"]) for r in tcp}, {(443, "OpenAI")})
        for network in VOICE_TCP_NETWORKS:
            target = network.network_address
            with self.subTest(endpoint=target):
                self.assertEqual(self.profile.route(address=target)[:2], ("OpenAI", "HOME-Verizon-LAX"))
                self.assertEqual(self.profile.route(address=target, port=8443)[:2], ("海外主力", "DMIT-LAX-TLS"))
                self.assertEqual(self.profile.route(address=target + 1)[:2], ("海外主力", "DMIT-LAX-TLS"))
                self.assertEqual(self.profile.route(address=target, protocol="UDP", port=3478)[:2],
                                 ("WebRTC", "HOME-Verizon-LAX"))
                for domain in ("www.abchina.com.cn", "www.psbc.cn"):
                    for protocol, port in (("TCP", 443), ("UDP", 3478)):
                        route = self.profile.route(host=domain, address=target, protocol=protocol, port=port)
                        self.assertEqual(route[:2], ("DIRECT", "DIRECT"))
                        self.assertEqual(route[2], f"DOMAIN-SUFFIX,{domain.removeprefix('www.')},DIRECT")

    def test_retained_ip_exceptions_against_frozen_primary_evidence(self):
        directory = ROOT / "rules" / "v31" / "evidence"
        review = json.loads((directory / "ip-review.json").read_text())
        for source in review["sources"]:
            data = (directory / source["file"]).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), source["sha256"])
        owned = json.loads((directory / "google-owned.json").read_text())
        cloud = json.loads((directory / "google-cloud-customers.json").read_text())
        def networks(obj):
            return {ipaddress.ip_network(p.get("ipv4Prefix", p.get("ipv6Prefix"))) for p in obj["prefixes"]}
        owned_nets, cloud_nets = networks(owned), networks(cloud)
        google_rules = {r["network"] for r in self.profile.rules if r["kind"] in IP_RULES and r["policy"] == "Google"}
        expected = {ipaddress.ip_network(n) for n in review["google_kept_prefixes"]}
        self.assertEqual(google_rules, expected)
        self.assertTrue(expected <= owned_nets)
        for net in expected:
            self.assertFalse(any(net.version == c.version and net.overlaps(c) for c in cloud_nets))
        telegram = {ipaddress.ip_network(s) for s in active((directory / "telegram-cidr.txt").read_text())}
        self.assertEqual(telegram, {r["network"] for r in self.profile.rules if r["kind"] in IP_RULES and r["policy"] == "Telegram"})
        self.assertEqual({r["value"] for r in self.profile.rules if r["kind"] == "IP-CIDR" and r["policy"] == "苹果服务"},
                         set(review["apple_kept_prefixes"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
