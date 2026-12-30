"""Host-only Slack delivery. Standard library only; never print credentials."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from urllib.parse import urlsplit

CONTACT = re.compile(r"contact-(\d{8}T\d{12}Z)-[0-9a-f]{32}\.json\Z")
MAX_PENDING = 1000
BATCH = 5
RETENTION = 90 * 86400


def atomic_json(path, value):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".notify-", delete=False) as output:
            temporary = Path(output.name)
            os.chmod(temporary, 0o600)
            json.dump(value, output, ensure_ascii=False)
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def contact_files(directory):
    return sorted((path for path in directory.iterdir()
                   if CONTACT.fullmatch(path.name) and not path.is_symlink() and path.is_file()),
                  key=lambda path: path.name)


def prune(directory, now):
    """Receipt-based retention, restricted to our exact filename shape."""
    deleted = 0
    for path in contact_files(directory):
        received = datetime.strptime(CONTACT.fullmatch(path.name)[1], "%Y%m%dT%H%M%S%fZ").replace(tzinfo=timezone.utc)
        if (now - received).total_seconds() >= RETENTION:
            path.unlink()
            deleted += 1
    return deleted


def slack_text(text):
    # Escape character by character so truncation cannot cut an entity. Bound
    # UTF-8 bytes too, keeping the block below Slack's 3,000-character limit.
    pieces, size = [], 0
    for char in text:
        escaped = {"&": "&amp;", "<": "&lt;", ">": "&gt;"}.get(char, char)
        if size + len(escaped.encode("utf-8")) > 2700:
            pieces.append("\n[truncated]")
            break
        pieces.append(escaped)
        size += len(escaped.encode("utf-8"))
    return "".join(pieces)


def payload(text):
    escaped = slack_text(text)
    return {"text": escaped, "mrkdwn": False, "parse": "none", "link_names": False,
            "unfurl_links": False, "unfurl_media": False,
            "blocks": [{"type": "section", "text": {"type": "plain_text", "text": escaped, "emoji": False}}]}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post(webhook, value):
    try:
        url = urlsplit(webhook)
        # Loopback HTTP is solely for the local fake receiver tests.
        valid = (url.scheme == "https" and url.hostname in {"hooks.slack.com", "hooks.slack-gov.com"} and url.port in {None, 443} and url.path.startswith("/services/")) or (
            url.scheme == "http" and url.hostname in {"127.0.0.1", "::1"})
        if not valid or url.username or url.password or url.query or url.fragment:
            raise ValueError("invalid notification destination")
        request = urllib.request.Request(webhook, data=json.dumps(value).encode("utf-8"),
                                         headers={"Content-Type": "application/json"}, method="POST")
        # No environment proxies, redirects, response bodies or exception text
        # enter logs. A redirect must never forward this secret URL elsewhere.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        with opener.open(request, timeout=5) as response:
            return response.status == 200 and response.read(32).strip() == b"ok"
    except Exception:
        print("dem-beta notify: delivery failed")
        return False


def read_json(path, maximum=16384):
    if path.is_symlink() or path.stat().st_size > maximum:
        raise ValueError("invalid notification record")
    with path.open(encoding="utf-8") as source:
        value = json.load(source)
    if not isinstance(value, dict):
        raise ValueError("invalid notification record")
    return value


def contact_text(record):
    if (record.get("kind") not in {"removal", "bug", "other"}
            or not isinstance(record.get("received_at"), str)
            or not isinstance(record.get("message"), str)
            or not isinstance(record.get("target_url"), (str, type(None)))):
        raise ValueError("invalid contact record")
    # Neither the source nor the reply address is sent to Slack.
    return (f"Beta contact: {record['kind']}\nReceived: {record['received_at']}\n"
            f"Target: {record.get('target_url') or '(none)'}\n"
            f"Reply address supplied: {'yes' if record.get('reply_to') else 'no'}\n"
            f"Message:\n{record['message'][:2000]}")


def operations(home, pending, now=None):
    now = now or datetime.now(timezone.utc)
    result = {}
    error = home / "status/reset-error.json"
    if error.exists():
        value = read_json(error)
        if set(value) != {"failed_at", "stage"} or value["stage"] not in {"prepare", "stop", "swap", "start", "ready", "finish", "restore"} or not isinstance(value["failed_at"], str):
            raise ValueError("invalid reset error")
        result["reset"] = f"Beta reset failed: {value['failed_at']} / {value['stage']}"
    switching = home / "host-state/deploy-switching.json"
    if switching.exists():
        value = read_json(switching)
        if (set(value) != {"started_at", "stage"} or value["stage"] not in
                {"prepare", "stop", "swap", "start", "ready", "finish"}):
            raise ValueError("invalid switch marker")
        started = datetime.fromisoformat(value["started_at"])
        if started.utcoffset() is None:
            raise ValueError("invalid switch timestamp")
        if (now - started).total_seconds() >= 1200:
            result["deployment_interrupted"] = f"Beta deployment failed: interrupted switch / {value['stage']} / {value['started_at']}"
    deployment = home / "host-state/deploy-event.json"
    if deployment.exists():
        value = read_json(deployment)
        allowed = {"preparing", "prepared", "preparation-failed", "cancelled", "switch-failed",
                   "deployed", "deployed-check-warning", "pre-switch-rejected", "approval-expired",
                   "cleanup-failed", "recovery-blocked", "early-reset-rejected"}
        if set(value) != {"at", "outcome"} or value["outcome"] not in allowed or not isinstance(value["at"], str):
            raise ValueError("invalid deployment event")
        result["deployment"] = f"Beta deployment: {value['at']} / {value['outcome']}"
        if (value["outcome"] == "preparing" and
                (now - datetime.fromisoformat(value["at"])).total_seconds() >= 2700):
            result["deployment"] += " / preparation interrupted or timed out; ordinary reset required"
    watch = home / "host-state/watch-alerts.json"
    if watch.exists():
        value = read_json(watch)
        if value.get("freeze"):
            result["freeze"] = "Beta watch: writes automatically frozen"
        if value.get("stop_web"):
            result["stop_web"] = "Beta watch: web stopped"
        if value.get("counters_unavailable"):
            result["counters"] = "Beta watch: counters unavailable"
    usage = shutil.disk_usage(home)
    disk = 100 * usage.used // usage.total
    if disk >= 80:
        # Deduplicate by severity, not by every changing percentage.
        result["disk"] = "Beta disk: " + ("critical (85% or more)" if disk >= 85 else "warning (80% or more)")
    if pending >= MAX_PENDING:
        result["contact_full"] = "Beta contact spool is full; contact requests cannot be accepted"
    return result


@contextmanager
def delivery_lock(path):
    with path.open("a+b") as file:
        if os.name == "nt":
            import msvcrt
            file.seek(0)
            if not file.read(1):
                file.write(b"0")
                file.flush()
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def traffic_module():
    spec = importlib.util.spec_from_file_location("beta_traffic_host", Path(__file__).with_name("traffic.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def analyze_traffic(home, now):
    # Hard process timeout also covers directory scans, blocked I/O and gzip.
    return traffic_module().run_analysis(home, now.timestamp())


def traffic_notifications(home, webhook, now):
    # This function runs only after all ready contacts have been delivered.
    traffic = traffic_module()
    stamp = now.timestamp()
    path = home / "host-state/traffic-state.json"
    try:
        try:
            state = traffic.load_state(path)
        except Exception:
            state = traffic.empty_state()
            result = {"failure": True}
        else:
            try:
                result = analyze_traffic(home, now)
            except Exception:
                result = {"failure": True}
        day = traffic.previous_day(stamp)
        try:
            day_result = traffic.run_analysis(home, stamp, daily=True) if state["daily_sent"] != day else None
        except Exception:
            day_result = {"failure": True}
        try:
            conditions, alerts, summary = traffic.prepare(state, stamp, result, day_result)
        except Exception:
            # No exception text or partially parsed input enters an alert.
            result = {"failure": True}
            conditions, alerts, summary = traffic.prepare(state, stamp, result)
        atomic_json(path, state)
        delivered = 0
        success = True
        if summary is not None:
            delivered += 1
            if post(webhook, payload(summary)):
                state["daily_sent"] = day
                atomic_json(path, state)
            else:
                # Daily delivery must not hold back current traffic alerts.
                success = False
        for record, phase, text in alerts[:traffic.TRAFFIC_BATCH - delivered]:
            if not post(webhook, payload(text)):
                return False
            record["last_sent"] = stamp
            if phase == "resolved":
                record["recovery_sent"] = stamp
            atomic_json(path, state)
        return success
    except Exception:
        print("dem-beta notify: traffic processing failed")
        return False


def security_text(brief):
    """Use only validated aggregates, never format free-form report fields."""
    def count(n):
        if type(n) is not int or not 0 <= n <= 99999999:
            raise ValueError("invalid count")
        return str(n)

    stamp = datetime.fromisoformat(brief["time"])
    if stamp.tzinfo is None:
        raise ValueError("invalid scan time")
    summary = brief["summary"]
    status = summary["status"]
    if status not in ("clear", "review", "urgent", "incomplete"):
        raise ValueError("invalid status")
    kev = "unknown" if summary["kev"] == "unknown" else count(summary["kev"])
    reboot = brief["reboot"]
    if reboot is not None and type(reboot) is not bool:
        raise ValueError("invalid reboot state")
    pending = "unknown" if brief["security"] is None else count(brief["security"])
    restart = {True: "yes", False: "no", None: "unknown"}[reboot]
    lines = [
        f"DEM beta live audit · {stamp.astimezone(timezone.utc):%Y-%m-%d %H:%M} UTC · {status}",
        f"Critical {count(summary['critical'])}, High {count(summary['high'])}, KEV {kev}",
        f"Ubuntu security updates {pending}, reboot {restart}",
        f"Audit errors {count(brief['errors'])}",
    ]
    if "triage" in brief:
        triage = brief["triage"]
        unique = triage["unique"]
        lines[1] = (f"Distinct IDs: Critical {count(unique['critical'])}, High {count(unique['high'])}, "
                    f"KEV {kev} (raw C/H {count(summary['critical'])}/{count(summary['high'])})")
        targets = triage["targets"]
        lines.append("Critical IDs: " + ", ".join(
            f"{name} {count(targets[name]['critical'])}" if name in targets else f"{name} ?"
            for name in ("ubuntu", "api", "web", "db")))
        groups = triage["kernel"]
        if groups:
            lines.append("Ubuntu Critical IDs (overlap): " + ", ".join(
                f"{key} {count(groups[key]['critical'])}"
                for key in ("running", "other", "shared", "unknown", "userspace")))
        fixes = triage["fixes"]
        lines.append(f"Priority IDs with listed fixes: all {count(fixes['all'])}, "
                     f"some {count(fixes['some'])}, unknown {count(fixes['unknown'])}")
        if triage["reboot_candidates"] is not None:
            lines.append(f"Priority IDs with reboot candidates: {count(triage['reboot_candidates'])}")
    if brief["delta"] is not None:
        lines.append(f"Priority changes since last complete scan: +{count(brief['delta']['added'])}"
                     f" / -{count(brief['delta']['removed'])}")
        for key in ("ids", "running"):
            if key in brief["delta"]:
                row = brief["delta"][key]
                lines.append(f"Priority {key}: +{count(row['added'])} / -{count(row['removed'])}")
    return "\n".join(lines)


def security_notification(home, webhook):
    directory = home / "host-state/security-audit"
    path = directory / "summary.json"
    receipt = directory / "delivered.json"
    try:
        if directory.is_symlink():
            raise ValueError("invalid audit directory")
        if not path.exists():
            return True
        brief = read_json(path)
        text = security_text(brief)
        if receipt.exists() and read_json(receipt)["time"] == brief["time"]:
            return True
        if not post(webhook, payload(text)):
            return False
        atomic_json(receipt, {"time": brief["time"]})
        return True
    except Exception:
        print("dem-beta notify: security summary processing failed")
        return False


def deliver(home, webhook, now=None):
    now = now or datetime.now(timezone.utc)
    directory = home / "contacts"
    sent = directory / "sent"
    invalid = directory / "invalid"
    if directory.is_symlink() or sent.is_symlink() or invalid.is_symlink():
        raise ValueError("invalid contact directory")
    sent.mkdir(mode=0o700, exist_ok=True)
    invalid.mkdir(mode=0o700, exist_ok=True)
    prune(sent, now)
    prune(invalid, now)
    prune(directory, now)
    pending = contact_files(directory)
    state_path = home / "host-state/notify-state.json"
    state = read_json(state_path, maximum=1024 * 1024) if state_path.exists() else {"events": {}}
    if not isinstance(state.get("events"), dict) or not isinstance(state.get("quarantined", []), list):
        raise ValueError("invalid notification state")
    ready = []
    for path in pending:
        if len(ready) >= BATCH:
            break
        try:
            text = contact_text(read_json(path))
            text.encode("utf-8")
        except (ValueError, OSError, TypeError):
            path.replace(invalid / path.name)
            print("dem-beta notify: invalid contact record quarantined")
            continue
        ready.append((path, text))
    events = operations(home, len(contact_files(directory)), now)
    quarantined = contact_files(invalid)
    names = {path.name for path in quarantined}
    announced = set(state.get("quarantined", [])) & names
    unseen = names - announced
    if unseen:
        # Keep the event discoverable after a failed delivery or process exit.
        # A new set of files is a new event, without sending their contents.
        batch = hashlib.sha256("\n".join(sorted(unseen)).encode()).hexdigest()
        events["contact_invalid"] = f"Beta contact: invalid records quarantined; count={len(unseen)}; batch={batch}"
    remembered = {key: value for key, value in state["events"].items() if key in events}
    def save_state():
        atomic_json(state_path, {"events": remembered, "quarantined": sorted(announced)})
    for kind, text in events.items():
        digest = hashlib.sha256(text.encode()).hexdigest()
        if remembered.get(kind) != digest:
            if not post(webhook, payload(text)):
                save_state()
                return False
            remembered[kind] = digest
            if kind == "contact_invalid":
                announced.update(names)
            save_state()
    save_state()
    for path, text in ready:
        if not post(webhook, payload(text)):
            return False
        path.replace(sent / path.name)
    traffic_ok = traffic_notifications(home, webhook, now)
    return security_notification(home, webhook) and traffic_ok


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("home", type=Path)
    parser.add_argument("--record-only", action="store_true")
    parser.add_argument("--watch", type=int, nargs=4, metavar=("DISK", "FREEZE", "STOP_WEB", "COUNTERS_UNAVAILABLE"))
    args = parser.parse_args()
    try:
        if args.watch is not None:
            disk, freeze, stop, unavailable = args.watch
            atomic_json(args.home / "host-state/watch-alerts.json",
                        dict(disk=disk, freeze=bool(freeze), stop_web=bool(stop), counters_unavailable=bool(unavailable)))
        if args.record_only:
            return 0
        webhook = os.environ.get("DEM_BETA_SLACK_WEBHOOK_URL", "")
        if not webhook:
            print("dem-beta notify: webhook is not configured; skipped")
            return 0
        with delivery_lock(args.home / "host-state/notify.lock"):
            return 0 if deliver(args.home, webhook) else 1
    except Exception:
        print("dem-beta notify: processing failed")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
