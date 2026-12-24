#!/usr/bin/env python3
"""Read-only diagnostics for common macOS developer issues.

    doctor.py boot                 last boot, how the previous run ended
    doctor.py sessions [--hours H] Claude Code sessions cut off by the last reboot
    doctor.py net [--since 2h]     interfaces, default routes, gateway/DNS probes, public curl
    doctor.py disk                 df plus known developer space hogs, with cleanup hints
    doctor.py cursor               cursor-hooks /tmp leak check
    doctor.py all                  boot + net + disk + cursor

Nothing here deletes, restarts or writes anything; cleanup commands are only printed.
Optional extra disk hogs can be added in ~/.config/mac-doctor/extra_hogs.json as
[{"path": "~/.cache/...", "why": "...", "fix": "..."}].
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
CLAUDE = Path(os.environ.get("DOCTOR_CLAUDE_HOME", HOME / ".claude"))
EXTRA_HOGS_CONFIG = Path(
    os.environ.get("DOCTOR_EXTRA_HOGS", HOME / ".config" / "mac-doctor" / "extra_hogs.json")
)
EXIT_WORDS = {"/exit", "/quit", "exit", "quit"}

DISK_HOGS = [
    ("~/.npm/_cacache", "npm cache", "npm cache clean --force"),
    ("~/.npm/_npx", "npx package cache", "rm -rf ~/.npm/_npx"),
    ("~/.cursor/chats", "Cursor chat history", "clean inside Cursor, or archive old dirs"),
    ("~/.cursor/agent-file-snapshots", "Cursor edit snapshots", "archive or delete old snapshots"),
    ("~/Library/Caches", "app caches (uv, brew, go, ...)", "uv cache clean; brew cleanup; go clean -cache"),
    (
        "~/Library/Application Support/Google/Chrome/Default/Service Worker",
        "Chrome service workers",
        "clear in Chrome: Settings > Privacy > Site data",
    ),
    ("~/Library/Application Support/LarkShell/aha", "Feishu aha data", "clear inside Feishu (Settings > Storage)"),
    ("~/Library/Application Support/LarkShell/iron", "Feishu iron data", "clear inside Feishu (Settings > Storage)"),
]


def run(cmd: list[str], timeout: int = 15) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError:
        return f"({cmd[0]} not installed)"
    except subprocess.TimeoutExpired:
        return f"(timed out after {timeout}s)"
    return (r.stdout or r.stderr).strip()


def head(title: str) -> None:
    print(f"\n## {title}")


def fmt(epoch: float) -> str:
    return time.strftime("%m-%d %H:%M:%S", time.localtime(epoch))


def boot_epoch() -> float:
    m = re.search(r"sec = (\d+)", run(["sysctl", "-n", "kern.boottime"]))
    return float(m.group(1)) if m else time.time()


# ---------------------------------------------------------------- boot
def reset_reports(boot: float) -> list[Path]:
    """ResetCounter reports written within 15 min after boot describe how the last run ended."""
    out = []
    for p in glob.glob("/Library/Logs/DiagnosticReports/ResetCounter-*.diag"):
        mt = os.path.getmtime(p)
        if boot - 60 <= mt <= boot + 900:
            out.append(Path(p))
    return out


def cmd_boot(_: argparse.Namespace) -> int:
    boot = boot_epoch()
    head("Boot")
    print(f"booted at {fmt(boot)}, up {(time.time() - boot) / 3600:.1f} h")
    print(run(["last", "-6", "reboot", "shutdown"]))
    faults = ""
    for p in reset_reports(boot):
        try:
            txt = p.read_text(errors="replace")
        except OSError as exc:
            print(f"{p}: unreadable ({exc})")
            continue
        m = re.search(r"^Boot faults: (.*)$", txt, re.MULTILINE)
        faults = m.group(1) if m else ""
        print(f"{p.name}: Boot faults: {faults or '(none)'}")
    head("Verdict")
    if "btn_rst" in faults:
        print("forced restart: the power button was held down. No clean shutdown, open apps were killed.")
    elif faults:
        print(f"abnormal restart ({faults}); look for panic reports in /Library/Logs/DiagnosticReports")
    else:
        print("no reset report near this boot: most likely a normal restart or shutdown.")
    return 0


# ---------------------------------------------------------------- sessions
def load_history() -> list[dict]:
    rows = []
    path = CLAUDE / "history.jsonl"
    if not path.is_file():
        return rows
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def transcript_info(sid: str) -> tuple[str, str]:
    """(entrypoint, last assistant/user type) from the session transcript, if any."""
    files = glob.glob(str(CLAUDE / "projects" / "*" / f"{sid}.jsonl"))
    if not files:
        return "", ""
    entry, last = "", ""
    with open(files[0], encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            entry = d.get("entrypoint") or entry
            if d.get("type") in ("user", "assistant") and not d.get("isSidechain"):
                last = d["type"]
    return entry, last


def cut_off_sessions(boot: float, hours: float) -> list[dict]:
    lo, hi = (boot - hours * 3600) * 1000, boot * 1000
    last: dict[str, dict] = {}
    exited: dict[str, float] = {}
    for r in load_history():
        ts, sid = r.get("timestamp", 0), r.get("sessionId")
        if not sid or not lo <= ts < hi:
            continue
        if str(r.get("display", "")).strip() in EXIT_WORDS:
            exited[sid] = ts
        if ts >= last.get(sid, {}).get("timestamp", 0):
            last[sid] = r
    out = []
    for sid, r in last.items():
        if exited.get(sid, -1) >= r["timestamp"]:
            continue
        entry, last_type = transcript_info(sid)
        out.append(
            {
                "sid": sid,
                "ts": r["timestamp"] / 1000,
                "project": r.get("project", ""),
                "display": str(r.get("display", "")),
                "entrypoint": entry,
                "last_turn": last_type,
            }
        )
    return sorted(out, key=lambda x: -x["ts"])


def cmd_sessions(a: argparse.Namespace) -> int:
    boot = boot_epoch()
    rows = cut_off_sessions(boot, a.hours)
    head(f"Claude Code sessions active in the {a.hours:g} h before boot ({fmt(boot)}) with no /exit")
    if not rows:
        print("none")
        return 0
    for r in rows:
        waiting = "reply pending" if r["last_turn"] == "user" else ""
        proj = r["project"].replace(str(HOME), "~")
        print(f"{fmt(r['ts'])}  {r['sid']}  {proj}  {r['entrypoint'] or '?'}  {waiting}")
        print(f"    last input: {' '.join(r['display'].split())[:100]}")
    print("\nResume one with: cd <dir> && claude --resume <id>  (or the session-resume skill)")
    print(
        "Closing a terminal window without /exit looks the same as being killed; idle ones may have been closed by hand."
    )
    return 0


# ---------------------------------------------------------------- net
def nameservers() -> list[str]:
    seen: list[str] = []
    for m in re.finditer(r"nameserver\[\d+\] : (\S+)", run(["scutil", "--dns"])):
        if m.group(1) not in seen:
            seen.append(m.group(1))
    return seen


def ping(host: str) -> str:
    out = run(["ping", "-c", "3", "-t", "4", host], timeout=8)
    loss = re.search(r"([\d.]+)% packet loss", out)
    rtt = re.search(r"= [\d.]+/([\d.]+)/", out)
    return f"loss={loss.group(1) if loss else '?'}% avg={rtt.group(1) if rtt else '-'}ms"


def since_seconds(spec: str) -> int:
    m = re.fullmatch(r"(\d+)([mhd])", spec)
    if not m:
        sys.exit(f"--since must look like 30m / 2h / 1d, got {spec!r}")
    return int(m.group(1)) * {"m": 60, "h": 3600, "d": 86400}[m.group(2)]


def cmd_net(a: argparse.Namespace) -> int:
    since_seconds(a.since)
    head("Interfaces and routes")
    gw = ""
    for line in run(["netstat", "-rn", "-f", "inet"]).splitlines():
        if line.startswith("default"):
            parts = line.split()
            gw = gw or parts[1]
            print(line)
    for iface in re.findall(r"^(\w+): flags=\S*<UP", run(["ifconfig"]), re.MULTILINE):
        addr = re.search(r"inet (\S+)", run(["ifconfig", iface]))
        if addr and not addr.group(1).startswith("127."):
            print(f"{iface}: {addr.group(1)}")
    head("Probes")
    if gw:
        print(f"gateway {gw}: {ping(gw)}")
    for ns in nameservers()[:3]:
        if ":" not in ns and ns != "127.0.0.1":
            print(f"dns {ns}: {ping(ns)}")
    for url in ("https://www.baidu.com", "https://www.google.com"):
        print(
            f"{url}: {run(['curl', '-s', '-o', '/dev/null', '-w', '%{http_code} %{time_total}s', '--max-time', '8', url], timeout=10)}"
        )
    return 0


# ---------------------------------------------------------------- disk
def du(path: Path) -> str:
    out = run(["du", "-sh", str(path)], timeout=120)
    return out.split("\t")[0] if "\t" in out else out


def load_disk_hogs() -> list[tuple[str, str, str]]:
    hogs = list(DISK_HOGS)
    if EXTRA_HOGS_CONFIG.is_file():
        try:
            items = json.loads(EXTRA_HOGS_CONFIG.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            items = []
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict) and item.get("path"):
                    hogs.append((str(item["path"]), str(item.get("why", "extra")), str(item.get("fix", ""))))
    return hogs


def cmd_disk(_: argparse.Namespace) -> int:
    head("Free space")
    print(run(["df", "-h", str(HOME)]))
    head("Known hogs (cleanup commands are printed, not run)")
    for raw, why, fix in load_disk_hogs():
        p = Path(os.path.expanduser(raw))
        if not p.exists():
            continue
        print(f"{du(p):>7}  {raw}  ({why})")
        if fix:
            print(f"         fix: {fix}")
    return 0


# ---------------------------------------------------------------- cursor
def cmd_cursor(_: argparse.Namespace) -> int:
    head("cursor-hooks /tmp leak")
    n = len(glob.glob("/tmp/cursor-hooks-response.*"))
    locks = glob.glob("/tmp/cursor-hooks-report.failed.queue.retry.lock*")
    print(f"{n} /tmp/cursor-hooks-response.* files, {len(locks)} retry lock(s)")
    log = Path("/tmp/cursor-hooks-report.log")
    if log.is_file():
        tail = log.read_text(errors="replace").splitlines()[-200:]
        bad = [
            x for x in tail if re.search(r"ERROR|WARN|host_select_failed|host_unreachable|retry_lock_stale_broken", x)
        ]
        codes: dict[str, int] = {}
        for m in re.finditer(r"report_response code=(\d+)", "\n".join(tail)):
            codes[m.group(1)] = codes.get(m.group(1), 0) + 1
        print(f"last 200 log lines: {len(bad)} errors/warnings, response codes {codes}")
        for x in bad[-5:]:
            print("  " + x[:200])
    host = Path("/tmp/cursor-hooks-host")
    if host.is_file():
        print("cached host:", host.read_text().strip())
    head("Verdict")
    if n > 300 or locks:
        print("leak: the hooks worker is stuck on stale responses. Minimal fix (ask first):")
        print("  rm -f /tmp/cursor-hooks-response.* /tmp/cursor-hooks-report.failed.queue.retry.lock*")
        print("  : > /tmp/cursor-hooks-report.log")
        print("then watch the log for new errors; a host that only resolves to IPv6 is the usual root cause.")
    else:
        print("no leak; look at Cursor itself.")
    return 0


def cmd_all(a: argparse.Namespace) -> int:
    for fn in (cmd_boot, cmd_net, cmd_disk, cmd_cursor):
        fn(a)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("boot")
    p = sub.add_parser("sessions")
    p.add_argument("--hours", type=float, default=30, help="look back this far before the boot")
    p = sub.add_parser("net")
    p.add_argument("--since", default="2h")
    sub.add_parser("disk")
    sub.add_parser("cursor")
    p = sub.add_parser("all")
    p.add_argument("--since", default="2h")
    a = ap.parse_args(argv)
    return {
        "boot": cmd_boot,
        "sessions": cmd_sessions,
        "net": cmd_net,
        "disk": cmd_disk,
        "cursor": cmd_cursor,
        "all": cmd_all,
    }[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
