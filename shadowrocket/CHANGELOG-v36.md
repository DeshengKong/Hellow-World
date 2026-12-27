# v36 Slim · 2026-12-27

已发布，iPhone 和 Mac 实机验收待完成。基于 v35 提交 `b976be6c965f9aaa90490165a823cee6c11b8fc4`，数据固定到 `0b68b068bf90011c5b908395d02d92832ed91c0f`。

## 更新和回退

- iPhone 和 Mac 可分别更新现有日用配置。保留旧配置副本，确认首行含 v36 和 Slim，使用配置模式并核对手动选择。
- [日用链接](https://raw.githubusercontent.com/DeshengKong/Hellow-World/master/shadowrocket/we-neuro-shadowrocket.conf)、[旧 HOME 链接](https://raw.githubusercontent.com/DeshengKong/Hellow-World/master/shadowrocket/we-neuro-shadowrocket-home.conf) 和 [手动应急链接](https://raw.githubusercontent.com/DeshengKong/Hellow-World/master/shadowrocket/we-neuro-shadowrocket-lax-emergency.conf) 保持有效。旧 HOME 与日用内容相同。无更新入口的本地审核副本需要通过上述链接重新导入。
- 如需回退，可手动切回本机副本或导入 [v35 日用备份](https://raw.githubusercontent.com/DeshengKong/Hellow-World/b976be6c965f9aaa90490165a823cee6c11b8fc4/shadowrocket/we-neuro-shadowrocket.conf)。备份文件内仍有主分支更新地址，回退期间请暂停自动更新并检查外部规则表。

## 变更

方案 B 已内置 5 张表，本次将其余 16 张业务表的 4,234 条记录逐一在原位置展开，保留每个选择器。合计 21 个展开块、8,945 条记录。每个带前导点的记录展开为后缀规则，其余只匹配精确主机。保留单标签后缀和原优先级。原 Google 677 条与 STUN 350 条仍内置。

| 快照 | 后缀 | 精确主机 | 目标 | 内置阶段 |
|---|---:|---:|---|---|
| MainlandFinance | 256 | 8 | DIRECT | 方案 B |
| Facebook | 543 | 0 | META | 精简版 |
| YouTube | 179 | 0 | YouTube | 精简版 |
| ProtonMail | 5 | 0 | ProtonMail | 精简版 |
| GitHub | 30 | 0 | GitHub | 精简版 |
| Netflix | 27 | 3 | Netflix | 精简版 |
| Disney | 164 | 0 | Disney+ | 精简版 |
| Max | 41 | 0 | Max | 精简版 |
| Spotify | 20 | 6 | Spotify | 精简版 |
| Telegram | 22 | 2 | Telegram | 精简版 |
| PayPal | 246 | 0 | PayPal | 方案 B |
| Twitter | 26 | 0 | XAI体系 | 精简版 |
| Amazon | 179 | 0 | Amazon | 精简版 |
| TikTok | 27 | 4 | TikTok | 精简版 |
| Games | 655 | 20 | 游戏平台 | 精简版 |
| Apple | 1,548 | 9 | 苹果服务 | 精简版 |
| Microsoft | 608 | 1 | 微软服务 | 精简版 |
| BiliBili | 62 | 53 | 哔哩哔哩 | 精简版 |
| ChinaApps | 387 | 3 | DIRECT | 方案 B |
| LAN | 115 | 9 | DIRECT | 方案 B |
| China | 3,670 | 17 | DIRECT | 方案 B |

- 删除 Global 引用，保留 `FINAL,海外主力`。v31 的 [历史清单](rules/v31/manifest.json) 与 [GPL v2 许可](rules/v31/LICENSE) 保持不变。历史 Global 快照仅供回归对照。组装与运行均不需要该表。
- Apple 的六个显式主机仍在 Apple 业务表之前。保留 `www.cloudflare.com` 和方案 B 补入的 `cloudflare.com`、`icanhazip.com`、`ipv4.icanhazip.com`、`ipv6.icanhazip.com` 精确规则。
- 两个日用入口内容相同。日用和手动应急的 10,251 条有效规则一致。各模式的 General、分组、节点默认值、DNS、管理地址和语音例外均保持。三个线上入口均保留主配置更新地址。
- 渲染器验证固定数据版本、清单和 23 份保留快照的长度、摘要、数量、唯一性及语法，并拒绝外部规则表。`--check` 只读核查三个生成文件。

## 三条特殊 IP 规则

前置规则未命中且目的地址已知时，这三条规则只处理 TCP 443，保留原有 no-resolve。它们位于国内 GeoIP 之后、FINAL 之前。

| 目的地址 | 策略 | 日用默认 | 应急默认 |
|---|---|---|---|
| 157.240.1.0/24 | META | HOME-Verizon-LAX | HOME-Verizon-LAX |
| 20.168.48.117/32 | OpenAI | HOME-Verizon-LAX | DMIT-LAX-TLS |
| 40.118.236.137/32 | OpenAI | HOME-Verizon-LAX | DMIT-LAX-TLS |

旧 Global 的域名如果同时带有上述目的地址，并且没有前置匹配，旧版会先走海外主力，本版进入对应策略。只知道地址、没有域名的匹配逻辑保持不变。三条规则不匹配 UDP，已有 STUN 与指定 UDP 端口规则保持优先。

## 验证和回退

39 项离线测试涵盖金融、VPS 管理、服务、DNS、手选策略、规则顺序、故障输入和三个特殊 IP 范围。两种模式各核对 45,102 条快照记录与 v35，仅域名条件下仅有获批出口检测主机发生改组。模拟结果无法替代原生导入、真实出口、切网、后台恢复和功耗验收。

保留 v35 副本，分别在 Mac 和 iPhone 上验收。核对已保存的选择，禁止自动跨节点切换，未验收的节点必须与两个节点池隔离。原美国区域正则可匹配带 LAX 的名称。两条 DoH 在各自配置内仍共用同一个出口。家宽不可用时应急版 META 仍指向 HOME，暂停该业务。

出现解析异常、关键业务意外改道或连接异常时手动切回留存版本，重新确认选组及旧版外部规则可用性。无需转账、反复登录或 HTTPS 解密。
