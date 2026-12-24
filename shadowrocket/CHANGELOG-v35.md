# V35 · 2026-12-24

## 更新与回退

- 保留原配置副本。在每台设备的「配置」页点当前文件，选「更新配置」，再确认「使用配置」和配置模式。查看文件第一行应为 `# We Neuro Shadowrocket v35 - 2026-12-24`。主入口、旧家宽入口与 V34 相同。若原文件没有更新地址，从[日常配置](https://raw.githubusercontent.com/DeshengKong/Hellow-World/master/shadowrocket/we-neuro-shadowrocket.conf)重新导入。
- 日常版继续使用家宽。可预先单独下载[手动 LAX 应急配置](https://raw.githubusercontent.com/DeshengKong/Hellow-World/master/shadowrocket/we-neuro-shadowrocket-lax-emergency.conf)，不要覆盖日常文件。两份文件分别更新。仅在需要时选择应急文件，恢复后手动切回日常版。每次切换后核对分组并重新连接。检查其余 22 份远程表加载情况。
- 如遇解析或导入错误，切回已备份的配置，或导入 [V34 历史配置](https://raw.githubusercontent.com/DeshengKong/Hellow-World/148d09263455d8b5b583800f44d38eb51342d3bd/shadowrocket/we-neuro-shadowrocket.conf)。历史文件内仍有主更新地址，回退期间暂停自动更新。仓库回退用新增提交撤销本次发布，不改写历史。

## 分流变化

1. 内置 V31 固定清单的 350 个 STUN 精确主机，包含原来的 5 个 Google 主机，取消对远程 STUN.list 的运行时依赖。保留局域网及金融规则的优先级、通用 UDP 端口规则和 WebRTC 分组。来源与许可证见 [STUN.list](rules/v31/STUN.list) 和 [GPL v2](rules/v31/LICENSE)。规则变更时由渲染器检查清单摘要，再生成精确域名。
2. 仅为目的地址在 157.240.1.0/24 内、尚未被前序规则处理的 TCP 443 连接增加 META 兜底。使用 no-resolve，放在 Global 和 GEOIP,CN 之后。覆盖此前的 157.240.1.1 模型样例。依据为 [AS32934 公布的覆盖前缀](https://bgp.he.net/AS32934)及[该子网归属](https://ipinfo.io/ips/157.240.1.0/24)。/24 是本次主动缩小的匹配范围，地址归属无法证明具体应用。没有扩大到整个 /17 或 ASN，不覆盖其他地址、端口及 IPv6。后续按分设备实测和归属变化复核。
3. 日常版的选组、DNS 和既有金融例外保持不变。手动应急版将 OpenAI、Claude、Google、WebRTC 和主备加密 DNS 默认改到 DMIT-LAX-TLS。出口检测引用海外主力，确认它选中 DMIT-LAX-TLS。META 继续只允许 HOME，家宽故障期间暂缓相关业务。由设备保存的旧选项可能覆盖默认值。没有自动切换或全系统断网保护。
4. OpenAI 与 WebRTC 仍是独立组，请保持两者同出口。保留已有两个 TCP 443 语音端点及 UDP 3478 规则，未扩张至共享云网段。

## 验证范围

Python 静态模型 15 项通过。日常版检查 135 个金融和 306 个其他路由样本，额外做 270 次金融选组复核。应急版核对 441 个样本的组归属和应急选项。两个模式各测试 350 个主机 × 6 种传输组合，核对 META 地址边界、协议、端口、先行策略，以及 24 张历史快照的清单摘要。35 个组、1,318 条顶层规则、22 份远程域名表。没有重新采集上游源。

iPhone 和 Mac 均待实机验收。留意当前实际节点、连接日志和新解析。检测网站只证明自身路由，不能代替业务和语音实测。无需为验证进行支付或反复登录。
