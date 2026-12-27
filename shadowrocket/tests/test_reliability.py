"""Offline tests for preserved order, failure modes, selectors and narrow exit checks."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_routing import Profile, ROOT, CONFIG, BACKUP, active, EMBEDDED
sys.path.insert(0, str(ROOT / "tools"))
import render_profile as renderer

HOME = "HOME-Verizon-LAX"
LAX = "DMIT-LAX-TLS"
TYO = "DMIT-TYO-TLS"
DATA = ROOT / "rules" / "v31"
APPLE = ("idmsa.apple.com", "appleid.apple.com", "buy.itunes.apple.com",
         "apple-pay-gateway.apple.com", "www.icloud.com", "setup.icloud.com")
ADDED = ("cloudflare.com", "icanhazip.com", "ipv4.icanhazip.com", "ipv6.icanhazip.com")
ORIGINAL = {x["file"] for x in json.loads((DATA / "manifest.json").read_text())["files"]} - {"Google.list", "STUN.list"}
# Real 2026-12-27 GET failure sets. Preserve all three even when some references are now local.
R3 = {"PayPal.list", "Amazon.list", "ChinaApps.list", "LAN.list", "China.list"}
R2 = R3 | {"TikTok.list"}
R1 = R2 | {"ProtonMail.list", "Disney.list", "Telegram.list"}
LOSS = [("healthy", set())] + [(f, {f}) for f in sorted(ORIGINAL)] + [
    ("finance+China", {"MainlandFinance.list", "China.list"}),
    ("four DIRECT tables", {"MainlandFinance.list", "LAN.list", "ChinaApps.list", "China.list"}),
    ("round 1", R1), ("round 2", R2), ("round 3", R3), ("no available tables", ORIGINAL)]
PIN = "0b68b068bf90011c5b908395d02d92832ed91c0f"
RAW = f"https://raw.githubusercontent.com/DeshengKong/Hellow-World/{PIN}/shadowrocket/rules/v31/"


def records(name):
    return active((DATA / (name + ".list")).read_text())


def digest(lines):
    return sha256("\n".join(lines).encode()).hexdigest()


def render_line(value, policy):
    return ("DOMAIN-SUFFIX," if value.startswith(".") else "DOMAIN,") + value.lstrip(".") + "," + policy


class Reliability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modes = [Profile(CONFIG), Profile(BACKUP)]
        cls.offline = [Profile(path, unavailable=ORIGINAL) for path in (CONFIG, BACKUP)]
        cls.finance = records("MainlandFinance")
        cls.paypal = records("PayPal")

    def test_reverse_projection_recovers_exact_v35_rules(self):
        # Fold each strictly identical inline block back into its original table reference.
        # The hash covers every remaining v35 active rule in order, including IP and AND rules.
        rules = self.modes[0].sections["Rule"].copy()
        for name, (policy, suffix, exact) in EMBEDDED.items():
            rows = records(name)
            self.assertEqual((sum(x.startswith(".") for x in rows), sum(not x.startswith(".") for x in rows)),
                             (suffix, exact))
            block = [render_line(r, policy) for r in rows]
            matches = [i for i, r in enumerate(rules) if r == block[0] and rules[i:i+len(block)] == block]
            self.assertEqual(len(matches), 1, name)
            i = matches[0]
            rules[i:i+len(block)] = [f"DOMAIN-SET,{RAW}{name}.list,{policy}"]
        for hosts, policy, anchor, shift in [(APPLE, "苹果服务", f"DOMAIN-SET,{RAW}Apple.list,苹果服务", -6),
                                             (ADDED, "出口检测", "DOMAIN,www.cloudflare.com,出口检测", 1)]:
            index = rules.index(anchor) + shift
            self.assertEqual(rules[index:index+len(hosts)], [render_line(h, policy) for h in hosts])
            del rules[index:index+len(hosts)]
        # Recreate the one deleted reference after GEOIP only in this v35 comparison.
        self.assertEqual(len(rules), 1317)
        self.assertEqual(rules[-5], "GEOIP,CN,DIRECT,no-resolve")
        rules.insert(len(rules) - 4, f"DOMAIN-SET,{RAW}Global.list,海外主力")
        self.assertEqual(len(rules), 1318)
        self.assertEqual(digest(rules), "9f74d7e006562d14c764b0d869ada554277597a38aceaf63428083fb69eb70ea")

    def test_exact_general_groups_and_metadata(self):
        fingerprints = [
            ("5f4328bbc528f2764b82ae0c62a893d01ff6a504a4331fd85867e12db91026ec",
             "69dac94bb0ce3061ecaadcebfc0dd4e3a266e8a1f1fc180adc2dac110b589fa0"),
            ("eb7f0df1a8417d7c4919cb03c79922d3590fb59b9aed08d584f2ec403797a9e2",
             "112730f2dfd4a4ae2f9d802b8efdd19a4dbe4e18517bd61befc5c572e711ab64")]
        meta = json.loads((ROOT / "release.json").read_text())
        self.assertEqual(meta["version"], "v36")
        self.assertEqual(meta["baseline_commit"], "b976be6c965f9aaa90490165a823cee6c11b8fc4")
        for p, pair in zip(self.modes, fingerprints):
            self.assertEqual((digest(p.sections["General"]), digest(p.sections["Proxy Group"])), pair)
            self.assertEqual(p.snapshot_shas, set())
            self.assertEqual(meta["rules_commit"], PIN)
            self.assertEqual(meta["validation"]["embedded_v36"],
                             {n: suffix + exact for n, (_, suffix, exact) in EMBEDDED.items()})
            self.assertEqual(len(p.rules), meta["validation"]["top_level_rules"])
            self.assertEqual(len(p.remotes), meta["validation"]["remote_snapshots_in_profile"])
            self.assertEqual(len(p.groups), 35)
            self.assertTrue(all(g["kind"] == "select" for g in p.groups.values()))
            self.assertNotIn("EXAMPLE-UNAPPROVED-LAX", p.text)
            self.assertEqual(p.sections["Proxy"], [])
            self.assertFalse(re.search(r"@[A-Za-z0-9_]+@", p.text))
            self.assertTrue(p.text.startswith("# We Neuro Shadowrocket v36 - "))
        renderer.render(PIN, check=True)

    def test_finance_paypal_apple_and_exit_in_all_29_scenarios(self):
        self.assertEqual((len(ORIGINAL), len(LOSS)), (22, 29))
        checks = [(s.lstrip("."), "DIRECT", render_line(s, "DIRECT")) for s in self.finance]
        checks += [("probe" + s, "DIRECT", render_line(s, "DIRECT")) for s in self.finance if s.startswith(".")]
        for path in (CONFIG, BACKUP):
            for label, missing in LOSS:
                with self.subTest(mode=path.name, unavailable=label):
                    p = Profile(path, unavailable=missing)
                    for h, policy, line in checks:
                        self.assertEqual(p.route(h), (policy, "DIRECT", line), h)
                    for value in self.paypal:
                        self.assertEqual(p.route(value[1:]), ("PayPal", LAX, render_line(value, "PayPal")))
                    for h in APPLE:
                        self.assertEqual(p.route(h), ("苹果服务", "DIRECT", render_line(h, "苹果服务")))
                    for h in ADDED + ("www.cloudflare.com",):
                        self.assertEqual(p.route(h), ("出口检测", HOME if path == CONFIG else LAX,
                                                      render_line(h, "出口检测")))

    def test_direct_finance_precedes_ports_geoip_and_cloud(self):
        # Each known finance entry must win even against a conflicting IP or port.
        probes = [dict(protocol="UDP", port=v) for v in (3478, 5349, 19302)]
        probes += [dict(country="US"), dict(country="CN"), dict(address="157.240.1.1"),
                   dict(address="20.168.48.117"), dict(address="40.118.236.137"),
                   dict(address="17.1.2.3"), dict(address="2001:67c:4e8::1")]
        for p in self.offline:
            for s in self.finance:
                h = s.lstrip(".")
                for kw in probes:
                    self.assertEqual(p.route(h.upper() + ".", overrides={"海外主力": TYO}, **kw),
                                     ("DIRECT", "DIRECT", render_line(s, "DIRECT")), (h, kw))

    def test_exact_hosts_do_not_capture_children_or_deceptive_names(self):
        financial = {render_line(s, "DIRECT") for s in self.finance}
        exact = [x for x in self.finance if not x.startswith(".")]
        self.assertEqual(len(exact), 8)
        for p in self.modes + self.offline:
            for x in exact:
                self.assertNotIn(p.route("child." + x)[2], financial)
            for value in self.finance:
                self.assertNotIn(p.route(value.lstrip(".") + ".invalid")[2], financial)
            for h in ["notalipay.com", "fakewechatpay.com", "weixin.qq.com.invalid", "xslife.xy-asia.com"]:
                self.assertNotIn(p.route(h)[2], financial)
            for h in ["test.icbc", "test.alipay", "probe.weixin.com", "api.mch.weixin.qq.com"]:
                self.assertIn(p.route(h)[2], financial)
            self.assertEqual(p.route("ordinary-v36.cn")[0], "DIRECT")

    def test_banks_payments_vps_and_subscriptions(self):
        groups = {
            "DIRECT": "www.icbc.com.cn www.ccb.com www.abchina.com.cn www.boc.cn www.psbc.cn psbc.com "
                      "www.cmbchina.com bankcomm.com www.95516.com alipay.com alipay.net openaboc.com "
                      "pay.weixin.qq.com api.mch.weixin.qq.com wechatpay.com wx.tenpay.com www.unionpay.com "
                      "aweme.snssdk.com tp-pay.snssdk.com pay.qq.com pay.douyin.com "
                      "api.tech26.de wise.com ibkr.com schwab.com starryblu.com okx.com",
            "PayPal": "paypal.com.cn www.paypal.com venmo.s3.amazonaws.com",
            "Coinbase": "api.coinbase.com", "Bybit": "api.bytick.com bybit.com", "海外主力": "safepal.com",
        }
        for p in self.modes + self.offline:
            for policy, values in groups.items():
                for host in values.split():
                    self.assertEqual(p.route(host)[0], policy, host)
            for rule in p.rules[:5]:
                for kw in (dict(), dict(protocol="UDP", port=3478)):
                    key = ({"address": str(rule["network"].network_address)} if "network" in rule
                           else {"host": "admin." + rule["value"]})
                    self.assertEqual(p.route(**key, **kw), ("DIRECT", "DIRECT", rule["line"]))
            for host in ["router.asus.com", "routerlogin.com", "my.home.arpa", "www.baidu.com", "www.zhihu.com"]:
                self.assertEqual(p.route(host)[0], "DIRECT", host)

    def test_manual_selections_remain_selectable(self):
        for p in self.modes + self.offline:
            for exit_node in (LAX, "DIRECT", "海外主力"):
                manual = {"PayPal": exit_node, "海外主力": TYO}
                for value in self.paypal:
                    self.assertEqual(p.route(value[1:], overrides=manual)[:2],
                                     ("PayPal", TYO if exit_node == "海外主力" else exit_node))
            for host in APPLE:
                self.assertEqual(p.route(host, overrides={"苹果服务": "海外主力", "海外主力": TYO})[:2],
                                 ("苹果服务", TYO))
            for value in self.finance:
                self.assertEqual(p.route(value.lstrip("."), overrides={"海外主力": TYO, "PayPal": TYO})[:2],
                                 ("DIRECT", "DIRECT"))

    def test_exit_probe_scope_webrtc_and_auth(self):
        for p in self.modes + self.offline:
            for exit_choice, target in [(HOME, HOME), ("海外主力", TYO)]:
                choices = {"海外主力": TYO, "出口检测": exit_choice, "WebRTC": LAX}
                for host in ADDED + ("www.cloudflare.com", "ippure.com", "my.ippure.com", "api.ippure.com"):
                    self.assertEqual(p.route(host, overrides=choices)[:2], ("出口检测", target))
                for host in ("challenges.cloudflare.com", "cdn.cloudflare.com", "other.icanhazip.com",
                             "test.ipv4.icanhazip.com", "icanhazip.com.invalid", "cloudflare.com.invalid"):
                    self.assertNotEqual(p.route(host, overrides=choices)[0], "出口检测")
                for host in ("stun.chat.bilibili.com", "stun.hitv.com", "stun.miwifi.com", "stun.cloudflare.com",
                             "stun.l.google.com"):
                    port = 19302 if host == "stun.l.google.com" else 3478
                    self.assertEqual(p.route(host, "UDP", port, overrides=choices)[:2], ("WebRTC", LAX))
            for host, policy in {"accounts.google.com":"Google", "auth0.openai.com":"OpenAI",
                                 "setup.auth.openai.com":"OpenAI", "anthropic.auth0.com":"Claude",
                                 "challenges.cloudflare.com":"海外主力", "cdn.workos.com":"海外主力",
                                 "js.stripe.com":"海外主力", "login.microsoftonline.com":"微软服务",
                                 "apple-relay.cloudflare.com":"AI", "www.apple.com": LAX,
                                 "chatgpt.livekit.cloud":"OpenAI", "meta.ai":"META"}.items():
                self.assertEqual(p.route(host)[0], policy, host)
        self.assertEqual(self.modes[0].route("login.live.com")[0], "游戏平台")
        # Confirm retained divergence and manual control, not an inferred app identity.
        self.assertEqual(self.modes[0].route("chatgpt.com", overrides={"OpenAI": LAX})[1], LAX)
        self.assertEqual(self.modes[0].route("stun.l.google.com", overrides={"OpenAI": LAX})[1], HOME)

    def test_no_remotes_legacy_finance_and_domestic_tables(self):
        original = json.loads((ROOT / "tests/finance-cases.json").read_text())
        for p, down in zip(self.modes, self.offline):
            for case in original["tests"]:
                h = case["host"]
                for opts in [{}] + original["policy_overrides_for_adversarial_recheck"]:
                    self.assertEqual(p.route(h, overrides=opts)[:2], down.route(h, overrides=opts)[:2], h)
            for table in ("LAN", "ChinaApps", "China"):
                for record in records(table):
                    h = record.lstrip(".")
                    # A previous named policy can legitimately win over China. Never lose a DIRECT hit.
                    if p.route(h)[0] == "DIRECT":
                        self.assertEqual(down.route(h)[0], "DIRECT", h)

    def test_dns_common_path_and_manual_emergency(self):
        # Read the binding graph only. This does not claim that a native resolver retries.
        from urllib.parse import parse_qs, urlsplit
        for p, selected in zip(self.modes, (HOME, LAX)):
            bindings = []
            for key in ("dns-server", "fallback-dns-server"):
                value = urlsplit(p.general[key])
                self.assertEqual((value.scheme, value.path), ("https", "/dns-query"))
                bindings.append((value.hostname, parse_qs(value.fragment)["proxy"][0]))
            self.assertEqual(bindings, [("cloudflare-dns.com", selected), ("dns.google", selected)])
            for unavailable, expected in [({"cloudflare-dns.com"}, 1), ({"dns.google"}, 1),
                                          ({"cloudflare-dns.com", "dns.google"}, 0), ({selected}, 0)]:
                usable = [v for v in bindings if unavailable.isdisjoint(v)]
                self.assertEqual(len(usable), expected)
            self.assertEqual(p.resolve("META"), HOME)
            self.assertEqual(p.general["dns-direct-fallback-proxy"], "false")

    def test_name_inventory_risks(self):
        # Simulated inventory diagnostics. No live nodes are imported or contacted.
        for p in self.modes:
            names = [HOME, LAX, TYO]
            required = {p.resolve(g) for g in ("OpenAI", "Claude", "WebRTC", "出口检测", "META", "海外主力")}
            required |= {item for item in p.groups["海外主力"]["members"] if item != "PROXY"}
            self.assertEqual(required, set(names))
            def unresolved(inventory):
                counts = Counter(inventory)
                return {node for node in required if counts[node] != 1}
            self.assertEqual(unresolved(names), set())
            for node in names:
                self.assertEqual(unresolved([s for s in names if s != node]), {node})
                self.assertEqual(unresolved(names + [node]), {node})
            # The unchanged LAX region selector can admit the unapproved label if imported.
            # This is a documented external inventory risk, not an enabled route.
            us_filter = p.groups["美国节点"]["params"]["policy-regex-filter"]
            self.assertTrue(re.search(us_filter, "EXAMPLE-UNAPPROVED-LAX"))
            for group in p.groups:
                self.assertNotEqual(p.resolve(group), "EXAMPLE-UNAPPROVED-LAX")

    def test_stale_unreferenced_snapshot_cannot_affect_runtime(self):
        # Only referenced files can be read. Make any read of a removed source an error.
        original = Path.read_text
        def guard(path, *a, **kw):
            if path.suffix == ".list":
                raise AssertionError(f"Attempted read of obsolete remote cache: {path.name}")
            return original(path, *a, **kw)
        with patch.object(Path, "read_text", guard):
            for path in (CONFIG, BACKUP):
                p = Profile(path)
                self.assertEqual(p.remotes, [])
                self.assertEqual(p.route("wechatpay.com")[0], "DIRECT")
                self.assertEqual(p.route("paypal.com.cn")[0], "PayPal")


class InputIntegrity(unittest.TestCase):
    def test_invalid_snapshots_stop_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            shutil.copytree(DATA, d / "rules/v31")
            shutil.copyfile(ROOT / "profile.template.conf", d / "profile.template.conf")
            paths = [d / f.name for f in ROOT.glob("we-neuro-shadowrocket*.conf")]
            self.assertEqual(len(paths), 3)
            for path in paths:
                path.write_bytes(b"keep this previous file")
            with patch.object(renderer, "ROOT", d):
                for name in list(EMBEDDED) + ["STUN", "Google"]:
                    path = d / "rules/v31" / (name + ".list")
                    data = path.read_bytes()
                    for bad in (None, b"", b"<html>503 Service Unavailable</html>", data[:-1], b"!" + data[1:]):
                        if bad is None:
                            path.unlink()
                        else:
                            path.write_bytes(bad)
                        with self.assertRaises((FileNotFoundError, ValueError)):
                            renderer.render(PIN)
                        self.assertTrue(all(p.read_bytes() == b"keep this previous file" for p in paths))
                    path.write_bytes(data)
                mf = d / "rules/v31/manifest.json"
                mf.write_bytes(mf.read_bytes() + b" ")
                with self.assertRaisesRegex(ValueError, "manifest"):
                    renderer.render(PIN)
                self.assertTrue(all(p.read_bytes() == b"keep this previous file" for p in paths))

    def test_bad_semantics_or_wrong_revision(self):
        for raw in [b"domain.org\ndomain.org", b"..invalid", b".bad,name", b"*.tenant.com",
                    b"REJECT", b".", b"bad..example", b" bad.com", b".test-.com", b"$key"]:
            entry = dict(file="China.list", records=len(raw.splitlines()), bytes=len(raw),
                         sha256=sha256(raw).hexdigest())
            with self.assertRaises(ValueError):
                renderer.checked_records(entry, raw)
        for rev in ("master", "a"*40, PIN[:8]):
            with self.assertRaises(ValueError):
                renderer.profile_text(rev)

    def test_reject_duplicate_tokens_wrong_remote_and_missing_blocks(self):
        text = (ROOT / "profile.template.conf").read_text()
        token = "@EMBED_MainlandFinance@"
        for broken in [text.replace(token, ""), text.replace(token, token+"\n"+token),
                       text.replace("@EMBED_Apple@", "@EMBED_China@"), text+"\n@UNKNOWN_TOKEN@\n",
                       text + "\nDOMAIN-SET,https://example.invalid/Global.list,海外主力\n",
                       text + "\n rule-set ,https://example.invalid/service.list,GitHub\n"]:
            with patch.object(Path, "read_text", return_value=broken), self.assertRaises(ValueError):
                renderer.profile_text(PIN)


if __name__ == "__main__":
    unittest.main(verbosity=2)
