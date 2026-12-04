# We Neuro Shadowrocket v34

更新日期为 2026-12-04。适用于已经导入节点的 Shadowrocket 用户。节点密码和订阅凭据保存在设备本地。

V34 将 `stun.hitv.com` 和 `stun.miwifi.com` 交给固定 STUN 表的 `WebRTC` 组，默认使用家宽。[V34 变更说明](CHANGELOG-v34.md)

## 从哪里更新

长期更新地址只有一个：

<https://raw.githubusercontent.com/DeshengKong/Hellow-World/master/shadowrocket/we-neuro-shadowrocket.conf>

旧 `we-neuro-shadowrocket-home.conf` 地址继续可用。两个入口的内容完全相同，旧入口内的 `update-url` 已指向上述长期地址，因此旧 v25 家宽配置也能迁移。今后编辑 `profile.template.conf` 并统一生成两个入口，避免重新分叉。

### 这次升级怎么操作

1. 在计划升级的设备上保留当前可用配置副本。使用上述固定地址更新并确认启用，配置首行应显示 **v34**。
2. 使用 **配置模式**。全局代理模式会改变分流行为。V34 的真实出口按设备单独验收。
3. 确认本机存在精确名称 `HOME-Verizon-LAX`、`DMIT-LAX-TLS`、`DMIT-TYO-TLS`。Bybit 应只匹配 **台湾高级 IEPL 专线 1**；允许截图中的 `🇨🇳`、`🇹🇼` 前缀或无旗名称，不允许专线 2、10、11、标准或实验节点。若候选为空或有重复，先纠正本机节点名称/订阅。
4. 在分组里核对 **OpenAI、Google、Claude、META、WebRTC、出口检测 → HOME-Verizon-LAX**。YouTube 引用 Google，海外主力默认 LAX。Muse、Facebook 是 META 的兼容别名，GrokBot 保留原来的手动选项。配置更新可能保留设备的手动选择，验收时读取实际选中的节点。
5. 确认配置的 23 份远程域名表加载成功，重新连接 Shadowrocket，并使用新建连接验收。“测试并选择最快”应保持关闭。

旧 N26、Starryblu、Wise、IBKR、嘉信、OKX 分组被移除是预期行为：这些已知业务域现在直接命中 `DIRECT`，无需再给这些组手动选节点。

## 路径表

下表是配置模式、资源加载成功、节点名称正确时的配置意图；设备保存的手动选择仍需核对。

| 业务 | 新版策略 | 说明 |
|---|---|---|
| N26 | 已知业务域固定 DIRECT | `n26.com`、`number26.de`、新增 `tech26.de`，包括子域 |
| Wise、IBKR、嘉信、Starryblu、OKX | 已知业务域固定 DIRECT | 补齐已核验的地区、交易和 API 域；不再经过可变业务分组 |
| 国内支付、银行 | DIRECT | 保留国内金融白名单，补齐农行 `abchina.com.cn` 和邮储 `psbc.cn` 的优先直连 |
| Coinbase | 仅 DMIT-LAX-TLS | 删除 DIRECT/PROXY 备选，避免误选 |
| Bybit | 台湾高级 IEPL 专线 1 | 限定候选，不再接受任意台湾高级节点；补 `api.bytick.com` |
| PayPal | LAX 首选，保留手动选项 | 保持原有使用方式 |
| Safepal | 海外主力 | 保持原策略 |
| Google / YouTube / Gemini / Antigravity / Colab / Cloud | 家宽首选，手动 LAX 备选 | Google 核心业务及已知专用端点保留，九个共享托管后缀移出专组 |
| Claude 体系 | 家宽首选，手动 LAX 备选 | 保留用户给出的域名，补专用身份/CDN租户和两个官方列出的遥测主机 |
| OpenAI | 家宽首选，手动 LAX 备选 | 保留 `chat.com`、`sora.com`；补两个专用域名范围与两个经核实的语音回退端点 |
| META / Facebook / Muse | 固定 HOME | 已知 Meta 域、Threads、Instagram、WhatsApp、Quest 及 Muse 统一；旧组是兼容别名 |
| Grok / Cursor | 原 GrokBot 手动分组 | 默认 LAX；保留家宽及原美国高级专线备选 |
| 苹果官网和在线商店指定主机 | 固定 DMIT-LAX-TLS | `apple.com`、`www.apple.com`、`*.store.apple.com`、`*.storeimages.cdn-apple.com` |
| Apple ID、iCloud、普通苹果服务 | 苹果服务，默认 DIRECT | 原有 Apple AI/Siri/relay 例外明确保留；Apple `17/8` 兜底放在业务域之后 |
| 微软普通服务 | 微软服务，默认 DIRECT | Copilot 例外保持 LAX；共享云租户不再整个归为微软直连 |
| 出口检测网站 | 家宽默认 | 增加 `ippure.com`；测试结果只代表测试网站本身的路由 |
| 已知 STUN / 指定 UDP 端口 | WebRTC，默认家宽 | 已有本地与金融规则优先，固定 STUN 表包含两个国内 STUN 主机 |
| 其他服务、国内 / 海外兜底 | 保留原分组默认 | 流媒体等仍可手动选择原节点；普通国内 DIRECT，普通海外主力默认 LAX |

`run.app`、`appspot.com`、`web.app`、`pkg.dev` 等共享命名空间按现有业务规则和普通兜底判定。保留的 Google 快照条目按固定 V31 原始顺序写入配置。完整范围和实测边界见 [V33 变更说明](CHANGELOG-v33.md)。

## 这次为什么要改结构

v30 的问题不止漏了一个域名。`tech26.de` 没有 N26 专属规则，会落到 Global/海外主力；N26、Starryblu 分组又混用了 DIRECT 默认、地区正则和设备保存的选择。没有历史连接日志，不能把那次 N26 登录的确切原因断言成其中某一项。

另外，旧版 53 个外部文件跟随上游分支变化，里面还混有整个共享平台、IP 段、ASN、关键词和 User-Agent 规则。按顺序匹配时，早出现的宽泛规则能截获后面本来属于其他业务的连接。例如：

- Netflix 的整个 `us-west-2.amazonaws.com` 与大量共享地址；Amazon 的整个 `amazonaws.com`、`cloudfront.net`。
- 微软/China 的整个 `windows.net`、`msecnd.net`；Apple、微软和 China 重复收录整个 `akadns.net`。
- 共享 Auth0、Stripe、Sentry 等被归入 OpenAI；`chat.com`、`sora.com` 和 Facebook 被泛 AI 表抢先匹配。
- TikTok 的整个 `snssdk.com` 抢在抖音 DIRECT 规则之前，影响已确认的抖音登录和支付主机。
- China 表的整个 `.ms` 顶级域。它不是“微软/中国域名”的判据。

v31 将关键域写在主配置前部；保留业务的手动选择，只删除六个需要固定 DIRECT 的金融分组。其他规则由 49 个**固定 commit、固定 SHA-256** 的上游输入生成 24 份本仓库快照，每个配置引用都固定到数据提交的完整 SHA，发布后不会跟着上游悄悄变化。

清理是取消错误分类，不是封锁这些平台。明确的专用租户仍保留；无法归属的共享地址回到正常兜底。共享的 `.cn` 地址仍遵循国内 DIRECT，这是有意保留的国内策略。社区域名表是覆盖线索，不等于对每一个域名的所有权作了独立认证。

## DNS 如何工作

```ini
dns-server = https://cloudflare-dns.com/dns-query#proxy=HOME-Verizon-LAX
fallback-dns-server = https://dns.google/dns-query#proxy=HOME-Verizon-LAX
proxy-dns-server = 223.5.5.5,119.29.29.29
dns-direct-system = true
dns-direct-fallback-proxy = false
```

主解析和备用解析都通过**实际节点 HOME-Verizon-LAX**，不是通过名称相似的分组。备用解析提供解析服务的冗余，不提供出口线路的冗余。旧 `fallback-dns-server = system` 以及 `[Host]` 下 Apple/iCloud 的系统 DNS 覆盖已移除。

`proxy-dns-server` 只用于解析代理节点自身的域名，帮助建立代理连接；它不是“所有代理业务域名的 DNS”。DIRECT 业务仍使用本地/系统解析，这是有意的国内直连行为。浏览器或应用自行建立的 DoH、系统绕过、其他模块覆盖及未接管的流量需要另行观察，本配置不把它们当成已经受控。

### 家宽完全断线时的手动应急

仅把 Google/Claude 切到 LAX **不能**处理家宽 DNS 同时断线的场景。完整操作是：

1. 将当前配置的这两项一起改为：

   ```ini
   dns-server = https://cloudflare-dns.com/dns-query#proxy=DMIT-LAX-TLS
   fallback-dns-server = https://dns.google/dns-query#proxy=DMIT-LAX-TLS
   ```

2. OpenAI、Google、Claude、WebRTC 可手动选 `DMIT-LAX-TLS`。出口检测可选 `海外主力`，并确认海外主力选择 `DMIT-LAX-TLS`。如 GrokBot 当时手动用了家宽，可一起选回 LAX。META 固定 HOME，家宽故障时暂缓 Meta 业务。
3. 重新连接，验证新连接与解析结果。家宽恢复后更新统一配置恢复两条 HOME DNS，并核对相应分组回到家宽。

配置更新会覆盖本地 DNS 应急改动。这里不设置自动跨出口切换；“指定节点丢失/不可用时客户端究竟怎样失败”仍须在真实设备上验收，不能以文本配置冒充已验证的全系统断网保护。

## 实机验收：看新连接，而不是只看 IP 检测页

| 验收项目 | 应观察到什么 |
|---|---|
| `api.tech26.de` / `app.n26.com` | 连接记录命中主配置 DIRECT，不能显示 N26 地区组或海外主力 |
| Google / Claude 请求 | 业务组指向 HOME-Verizon-LAX；包括身份/API/内容域，不只首页 |
| `chat.com` / `sora.com` | 命中 OpenAI；`facebook.com` 命中 META |
| Bybit | 分组只有确认的专线 1；`api.bytick.com` 命中 Bybit |
| 苹果官网 | `www.apple.com` 和指定商店主机命中 DMIT-LAX-TLS |
| 出口检测 | 当前选择家宽时，检测网站显示预期家宽公网地址 |
| DNS 测试 | 新解析经家宽绑定的加密 DNS；解析器品牌、城市或多个 anycast 地址本身不能等同于本地泄漏 |
| WebRTC 测试 | 关注公网候选是否出现非预期本地公网出口；私网地址或 mDNS 名称不能单独当作公网泄漏结论 |

验收时保留相同时间段的连接日志、域名、命中规则、实际节点及测试结果。不要为测试反复操作银行转账/付款；正常新连接的日志即可提供路由证据。

域名规则分不清同一主机上的 `/us` 与 `/cn` 路径，也无法根据“哪个 App 发起”区分完全共享的第三方主机。因此苹果官网规则同样作用于这些主机的其他地区页面；Apple Pay 的商户、发卡行和服务端后续通信也不能由手机代理统一控制。共享 STUN、npm、GitHub、支付及身份平台仍按它们自己的明确策略或普通兜底处理，不宣称所有第三方调用都属于 Claude/Google。配置一致性不等于账号风控保证。

## 维护和回归

从仓库根目录运行：

```bash
python shadowrocket/tools/build_rules.py --source-cache /path/to/verified-input-cache
python shadowrocket/tools/render_profile.py
python shadowrocket/tests/test_routing.py
```

没有本地缓存时，构建器只下载 `sources.lock.json` 指定的完整 commit URL，并校验 SHA-256；内容不一致直接报错，不悄悄接受变化。排除清单见 `domain-exclusions.json`，逐项记录范围、理由及证据强度。不要只改生成后的 `.list` 而不修改输入/排除清单。

升级规则的发布顺序：审阅并更新 source lock → 构建域名快照 → 静态回归 → 创建不可变数据提交 → 将 `release.json` 的 `rules_commit` 指向该提交 → 统一生成两个入口并再次验证 → 原子快进主分支。不要让配置引用可变 `master` 的业务清单。Google/Apple/Telegram 的本地 IP 例外需单独核验；本次快照证据放在 `rules/v31/evidence/`。

回归覆盖金融域边界、主力组切换后的不变量、Google/Claude/OpenAI/Apple/流媒体等业务归属、共享根回落、Bybit 候选筛选、分组引用、DNS URL 的 `#proxy` 片段、快照哈希和两个入口一致性。静态测试与 Mac 的连接实测分别记录，iPhone 单独验收。具体数量和范围见 [V33 变更说明](CHANGELOG-v33.md)。

回退前保留当前可用配置副本。V33 的只读历史地址为：

<https://raw.githubusercontent.com/DeshengKong/Hellow-World/08edc791cddb9891d5efbd179f1e15e6bd663686/shadowrocket/we-neuro-shadowrocket.conf>

仓库级回退通过新增提交撤销 V34 发布提交，恢复 V33 的配置、模板与元数据，固定订阅地址保持稳定。

## 主要依据与许可

- 金融域证据及继承范围：[domain-evidence.json](domain-evidence.json)。
- Shadowrocket 官方 DNS 代理、节点引导解析公告：[2.2.62](https://t.me/s/ShadowrocketNews/864)、[2.2.64](https://t.me/s/ShadowrocketNews/937)。
- [Claude 官方网络要求](https://code.claude.com/docs/en/network-config)。
- [Apple 自有地址及 APNs 说明](https://support.apple.com/en-us/102266)。
- [Google API 网络范围说明](https://docs.cloud.google.com/vpc/docs/access-apis-external-ip?hl=en)、[goog.json](https://www.gstatic.com/ipranges/goog.json)、[cloud.json](https://www.gstatic.com/ipranges/cloud.json)。
- [Telegram 官方网络范围](https://core.telegram.org/resources/cidr.txt)。
- [Akamai GTM 客户域名说明](https://techdocs.akamai.com/gtm/docs/traffic-mgmt-domains)。
- [抖音官方授权接口](https://open.douyin.com/platform/resource/docs/openapi/account-permission/douyin-default-get-permission-code)。
- [IANA `.ms` 顶级域说明](https://www.iana.org/domains/root/db/ms.html)。

域名快照源自 `blackmatrix7/ios_rule_script`，保留作者及来源标识，修改内容和日期见各文件头、排除清单及 manifest。上游 GNU GPL v2 全文随附于 [rules/v31/LICENSE](rules/v31/LICENSE)。本配置仅做流量选择，不启用 MITM，也不要求安装 CA 证书。


## V32 Meta 专项修订

Meta 第一方及已维护业务域统一固定 HOME，Facebook/Muse 兼容组只引用 META。沿用 V31 不可变规则快照，增加显式核心域；已覆盖 STUN 独立策略仍在前且默认 HOME。第三方服务、无域名 IP 流量、云端执行与系统绕过不保证同出口。见 [V32 变更说明](CHANGELOG-v32.md)。
