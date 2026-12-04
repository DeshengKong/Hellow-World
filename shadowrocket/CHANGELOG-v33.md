# V33 — 2026-12-04

## 分流变更

- OpenAI 默认 `HOME-Verizon-LAX`，保留手动 `DMIT-LAX-TLS`。补入 `oaistatsig.com` 的后缀和 `cdn.openaimerge.com` 的精确主机，并限定两个已验证语音媒体地址的 TCP 443 回退也走 OpenAI 组。正常 UDP 3478 策略保持原样，未知目的地址继续按原规则判定。[OpenAI 网络要求](https://help.openai.com/en/articles/9247338-network-recommendations-for-chatgpt-errors-on-web-and-apps) · [OpenAI Voice 地址表](https://openai.com/chatgpt-voice.json)
- 农行 `abchina.com.cn`、邮储 `psbc.cn` 在金融区优先 `DIRECT`。其他金融分流及 Coinbase、PayPal、Bybit 例外维持已建立策略。[农行域名公告](https://www.abchina.com.cn/cn/PersonalServices/SvcBulletin/202207/t20220721_2168645.htm) · [邮储域名公告](https://static.cninfo.com.cn/finalpage/2026-10-22/1225613702.PDF)
- Google 专组移出 `appspot.com`、`cloudfunctions.net`、`firebaseapp.com`、`firebaseio.com`、`gateway.dev`、`gcr.io`、`pkg.dev`、`run.app`、`web.app` 九个共享后缀。685 条原 Google 快照按原序保留 677 条投影，其他 23 个远程表继续锁定既有 V31 数据提交。`googleusercontent.com` 保留为待验的兼容范围。[Cloud Run 默认域](https://docs.cloud.google.com/run/docs/configuring/instances/default-url) · [Artifact Registry](https://docs.cloud.google.com/artifact-registry/docs/docker/names) · [Colab FAQ](https://research.google.com/colaboratory/faq.html)
- 提前处理回环、局域网和两条已核实的国内 STUN 主机。补 GitHub 根域显式匹配，规范 10 条既有 IPv6 前缀语法。DNS 上游、其他组的默认节点、QUIC、局域网 TUN 排除及国内外兜底保持原设置。

## 验证与回退

- 公开仓库 12 项单元测试通过，包含 135 个金融样本、270 个金融选组复核、306 个服务样本和增补边界检查。24 份历史快照完整性通过，运行时 23 份远程引用均固定到完整 SHA。两个订阅入口内容一致。
- Mac mini 上核对了 OpenAI、金融、共享依赖和家宽 DNS 取样。正常语音与两个已验证端点范围的受控回退完成 Mac 原生验证。系统 IPv6、备用 DNS 故障行为、手机业务验收按后续设备和场景单独记录。
- 生产回滚基线为 `a39504d1cd81e56ff92f4b09d4e2e47e98f74d2c`。以新增提交还原 V32 的树，保留原固定订阅 URL 和既有提交历史。
