"""Slim-specific offline checks. Addresses below are routing inputs only. No packets are sent."""
from collections import Counter
import ipaddress
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from test_routing import CONFIG, BACKUP, ROOT, Profile, EMBEDDED, active
from test_reliability import HOME, LAX, TYO, PIN, records, renderer, digest

META = "157.240.1.0/24"
VOICE = ("20.168.48.117/32", "40.118.236.137/32")
NETS = (META,) + VOICE
SAMPLES = ("157.240.1.1", "20.168.48.117", "40.118.236.137")
END = "FINAL,海外主力"
CN = "GEOIP,CN,DIRECT,no-resolve"
FIXED = [(net, "META" if net == META else "OpenAI") for net in NETS]
SPECIAL = [f"AND,((PROTOCOL,TCP),(DEST-PORT,443),(IP-CIDR,{net},no-resolve)),{target}"
           for net, target in FIXED]
# Each row is (protocol, port, supplied GeoIP, expected first rule). None means the per-address rule.
CASES = [
    ("TCP", 443, None, None), ("TCP", 443, "US", None), ("TCP", 443, "CN", CN),
    ("TCP", 442, None, END), ("TCP", 444, None, END), ("TCP", 80, None, END),
    ("TCP", 8443, None, END), ("TCP", 3478, None, END),
    ("UDP", 443, None, END), ("UDP", 8443, None, END),
    ("UDP", 3478, None, "AND,((PROTOCOL,UDP),(DEST-PORT,3478)),WebRTC"),
    ("UDP", 5349, None, "AND,((PROTOCOL,UDP),(DEST-PORT,5349)),WebRTC"),
    ("UDP", 19302, None, "AND,((PROTOCOL,UDP),(DEST-PORT,19302)),WebRTC"),
]


class SlimChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = [(Profile(CONFIG), HOME), (Profile(BACKUP), LAX)]

    def test_end_of_profile_exactly_bounded(self):
        for p, _ in self.pairs:
            self.assertEqual(p.sections["Rule"][-5:], [CN, *SPECIAL, END])
            self.assertEqual([r["line"] for r in p.rules if r["kind"] == "AND" and "network" in r], SPECIAL)
            self.assertEqual(digest(p.sections["Rule"]),
                             "585d66c9a4460e01bd396c4942511fb1903389e87e7703a5beba44fc9a86949f")
            for net, _ in FIXED:
                target = ipaddress.ip_network(net)
                # No earlier standalone address rule may intercept a special address.
                self.assertFalse(any(target.overlaps(r["network"]) for r in p.rules[:-5]
                                     if "network" in r and r["network"].version == target.version))

    def test_every_address_transport_port_and_geoip(self):
        for p, default in self.pairs:
            seen = Counter()
            for ((net, _), special) in zip(FIXED, SPECIAL):
                # Include network and broadcast boundaries as matcher inputs.
                for address in ipaddress.ip_network(net):
                    for proto, port, country, line in CASES:
                        expected = line or special
                        policy = expected.rsplit(",", 1)[-1] if expected != CN else "DIRECT"
                        node = {"DIRECT":"DIRECT", "WebRTC":default, "海外主力":LAX,
                                "META":HOME, "OpenAI":default}[policy]
                        result = p.route(address=str(address), protocol=proto, port=port, country=country)
                        self.assertEqual(result, (policy, node, expected), (str(address), proto, port, country))
                        seen[policy] += 1
            self.assertEqual(seen, {"META":512, "OpenAI":4, "DIRECT":258, "WebRTC":774, "海外主力":1806})

    def test_immediate_neighbors_ipv6_and_no_known_ip(self):
        for p, _ in self.pairs:
            for net, _ in FIXED:
                network = ipaddress.ip_network(net)
                for ip in (network.network_address-1, network.broadcast_address+1):
                    self.assertEqual(p.route(address=str(ip)), ("海外主力", LAX, END))
            for h in ("www.wikipedia.org", "en.wikipedia.org", "ordinary-v36.invalid"):
                self.assertEqual(p.route(h), ("海外主力", LAX, END))
                for ip in SAMPLES:
                    self.assertEqual(p.route(h, address="::ffff:"+ip), ("海外主力", LAX, END))

    def test_former_global_domains_now_reach_only_the_three_exceptions(self):
        # Synthetic addresses do not assert DNS mappings for these real host names.
        roots = ("wikipedia.org", "reddit.com", "nytimes.com")
        archive = set(records("Global"))
        for root in roots:
            self.assertIn("."+root, archive)
            for h in (root, "www."+root, "X."+root.upper()+"."):
                for p, default in self.pairs:
                    self.assertEqual(p.route(h, overrides={"海外主力":TYO}), ("海外主力", TYO, END))
                    for ip, line in zip(SAMPLES, SPECIAL):
                        policy = line.rsplit(",",1)[-1]
                        node = HOME if policy=="META" else default
                        self.assertEqual(p.route(h, address=ip), (policy, node, line))
                        self.assertEqual(p.route(h, address=ip, country="CN"), ("DIRECT","DIRECT", CN))
                        self.assertEqual(p.route(h, "UDP", 443, ip), ("海外主力",LAX,END))
                        self.assertEqual(p.route(h, "TCP", 8443, ip), ("海外主力",LAX,END))
                        self.assertEqual(p.route(h, "UDP", 3478, ip)[:2], ("WebRTC",default))

    def test_special_rules_respect_saved_choices_and_manual_emergency(self):
        for p, default in self.pairs:
            alternate = LAX if default == HOME else HOME
            choices = {"海外主力": TYO, "OpenAI":alternate, "WebRTC":default}
            for h in ("", "www.wikipedia.org", "unknown-v36.invalid"):
                for ip, line in zip(SAMPLES, SPECIAL):
                    expected = ("META", HOME) if line.endswith(",META") else ("OpenAI", alternate)
                    self.assertEqual(p.route(h, address=ip, overrides=choices), (*expected, line))
                    self.assertEqual(p.route(h, "UDP", 3478, ip, overrides=choices)[:2], ("WebRTC", default))
                    self.assertEqual(p.route(h, "TCP", 80, ip, overrides=choices), ("海外主力", TYO, END))
            self.assertEqual(p.groups["META"]["members"], [HOME])

    def test_special_ips_do_not_override_named_services_or_management(self):
        fixed = {"api.tech26.de":"DIRECT", "wise.com":"DIRECT", "www.psbc.cn":"DIRECT",
                 "api.bytick.com":"Bybit", "api.coinbase.com":"Coinbase", "safepal.com":"海外主力",
                 "pay.douyin.com":"DIRECT", "tp-pay.snssdk.com":"DIRECT",
                 "appleid.apple.com":"苹果服务", "apple-pay-gateway.apple.com":"苹果服务",
                 "www.apple.com":LAX, "www.microsoft.com":"微软服务", "login.microsoftonline.com":"微软服务",
                 "auth0.openai.com":"OpenAI", "chatgpt.com":"OpenAI", "anthropic.auth0.com":"Claude",
                 "accounts.google.com":"Google", "www.instagram.com":"META", "www.youtube.com":"YouTube",
                 "api.github.com":"GitHub", "steampowered.com":"游戏平台", "tiktok.com":"TikTok",
                 "ipv4.icanhazip.com":"出口检测", "www.cloudflare.com":"出口检测",
                 "cloudflare.com":"出口检测", "stun.l.google.com":"WebRTC", "ordinary-v36.cn":"DIRECT"}
        for p, _ in self.pairs:
            hosts = fixed.copy()
            hosts.update({"admin."+r["value"]:"DIRECT" for r in p.rules[:5] if r["kind"]=="DOMAIN-SUFFIX"})
            for host, target in hosts.items():
                expected = p.route(host)
                self.assertEqual(expected[0], target, host)
                self.assertNotEqual(expected[2], END)
                for ip in SAMPLES:
                    self.assertEqual(p.route(host, address=ip), expected, (host, ip))
            for rule in p.rules[:3]:
                self.assertEqual(p.route("www.wikipedia.org", address=str(rule["network"].network_address)),
                                 ("DIRECT", "DIRECT", rule["line"]))

    def test_all_domestic_finance_and_paypal_against_all_three_ips(self):
        for p, _ in self.pairs:
            for name, policy in [("MainlandFinance", "DIRECT"), ("PayPal","PayPal")]:
                for entry in records(name):
                    hosts = [entry.lstrip(".")] + (["child"+entry] if entry.startswith(".") else [])
                    for host in hosts:
                        reference = p.route(host)
                        self.assertEqual(reference[0], policy, host)
                        for ip in SAMPLES:
                            self.assertEqual(p.route(host, address=ip), reference, (host, ip))

    def test_no_snapshot_needed_at_runtime_and_global_not_needed_to_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for path in (CONFIG, BACKUP):
                copy = directory/path.name
                shutil.copyfile(path, copy)
                self.assertNotIn("Global.list", copy.read_text())
                self.assertNotRegex(copy.read_text(), r"(?im)^\s*(?:DOMAIN-SET|RULE-SET)\s*,")
                self.assertEqual(Profile(copy).remotes, [])
            shutil.copyfile(ROOT/"profile.template.conf", directory/"profile.template.conf")
            shutil.copytree(ROOT/"rules"/"v31", directory/"rules"/"v31",
                            ignore=shutil.ignore_patterns("Global.list"))
            with patch.object(renderer, "ROOT", directory):
                renderer.render(PIN)
                renderer.render(PIN, check=True)
                for path in (CONFIG, BACKUP, ROOT/"we-neuro-shadowrocket-home.conf"):
                    self.assertEqual((directory/path.name).read_bytes(), path.read_bytes())

    def test_expanded_sources_keep_precedence_across_all_business_groups(self):
        old_five = {"MainlandFinance", "ChinaApps", "PayPal", "China", "LAN"}
        new = set(EMBEDDED)-old_five
        self.assertEqual(len(new), 16)
        self.assertEqual(sum(EMBEDDED[k][1] for k in new), 4136)
        self.assertEqual(sum(EMBEDDED[k][2] for k in new), 98)
        for p, _ in self.pairs:
            ordered = [line.split()[3].removesuffix(".list") for line in p.text.splitlines()
                       if line.startswith("# BEGIN v36 ")]
            self.assertEqual(ordered, list(EMBEDDED))
            self.assertEqual(len(p.rules), 10251)
            self.assertEqual(len(p.groups), 35)
            self.assertTrue(all(g["kind"]=="select" for g in p.groups.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
