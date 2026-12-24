---
name: mac-doctor
description: "只读诊断本机 Mac 高频开发问题并拿日志证据下结论：上次关机/强制重启/panic 原因、重启前被切断的 Claude Code 会话、Wi-Fi/路由/DNS 基础网络探测、磁盘空间清理大户、cursor-hooks 堆 /tmp 异常。USE WHEN: 排查本机 Mac 关机重启、断网慢网、磁盘清理或 cursor-agent 挂死。DO NOT USE WHEN: 线上服务或远端开发机故障、公司内网 VPN/代理专项排查（改用 corp-mac-net）或续跑旧会话（改用 session-resume）。"
allowed-tools: Bash, Read, Grep
metadata:
  version: "0.2.0"
  display_name: "本机 Mac 排障"
  requires_bins: "python3"
---

# mac-doctor

> 先跑只读诊断脚本拿证据再下结论，不从零敲 `ifconfig`/`last`/`du`。不删文件、不改配置，清理命令只打印不执行。

## 流程

```bash
D=~/.claude/skills/mac-doctor/scripts/doctor.py
python3 $D boot               # 开机时间与上次关机/强重启/panic
python3 $D sessions           # 重启前未 /exit 的 Claude Code 会话
python3 $D net --since 2h     # 网卡、默认路由、网关/DNS ping 与公网 curl 探测
python3 $D disk               # df 与常见开发大户（可配 ~/.config/mac-doctor/extra_hogs.json）
python3 $D cursor             # cursor-hooks 在 /tmp 堆文件与重试锁
python3 $D all                # boot + net + disk + cursor
```

- 结论必须指向具体日志行或数字；问「过去某时刻」先跑 `boot` 取时间点再对齐日志窗口。
- 若涉及公司 VPN 或本地内网代理，组合调用对应的公司内网诊断 skill（如 `corp-mac-net`）。
- **动手修前先问**：删文件、清缓存、重置网络均需用户确认。

## 读结果对照

| 症状 | 先看 | 常见根因与处理 |
|---|---|---|
| 上次关机/重启 | `boot`：`ResetCounter-*.diag` 的 `Boot faults` | `btn_rst` = 长按电源强重启；有 panic 查 `/Library/Logs/DiagnosticReports/*.panic` |
| 重启前断掉会话 | `sessions` | 口径：重启前 30h 内有输入且无 `/exit`（`reply pending` = 等回复时断）；无法区分手关窗口与强杀，须标明 |
| 公网慢 / 断网 | `net`：网关连续 ping 丢包、DNS 响应、`curl` 耗时 | 网关持续丢包为 Wi-Fi/本地网问题（单次不回属正常）；网关正常而公网/DNS 异常再查上层 VPN 或代理 |
| 磁盘快满 | `disk` | 大户常见为 npm/npx 缓存、Cursor 历史与快照、`~/Library/Caches`；浏览器/IM 客户端需在应用内清 |
| cursor-agent 挂死 | `cursor` | 多为 cursor-hooks 堆 `/tmp` 撞锁（常伴上报域名仅解析 IPv6）；按最小清理命令处理后观察新错 |

## 系统细日志与限制

- 仅脚本给不出答案时窄时间窗跑：`log show --style compact --start '...' --end '...' --predicate 'process == "configd" OR process == "mDNSResponder" OR subsystem CONTAINS "wifi"' | tail -50` 或 `pmset -g log | grep -iE 'wake|sleep|shutdown|network' | tail -30`。
- 限制：新版 macOS 隐私隐藏 SSID，`networksetup` 显示未连接不代表断网；全盘扫描用 `du -xhd1 ~ | sort -h | tail`。
