"""codex-DSH-bridge installer. Only fixed files under the current user's home are managed."""
import argparse
from hashlib import sha256
import importlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "agent-pair/scripts"))
import worker

VERSION = (ROOT / "VERSION").read_text(encoding="ascii").strip()
FILES = (
    "SKILL.md", "agents/openai.yaml", "scripts/desktop.py", "scripts/handoff.py",
    "scripts/worker.py", "scripts/account.yml", "references/headless.md",
    "references/desktop.md", "references/handoff.md",
)
PLUGIN = ".codex/agent-pair-desktop"
PATCH = ".dsh/profiles/desktop/cordis.patch.yml"
RULES = ".codex/AGENTS.md"
# Keep the original installation ledger and protocol IDs across layout changes.
PRIOR_NAMES = {
    "worker.py": "worker_v2.py",
    "desktop-plugin.mjs": "desktop-v22.mjs",
    "headless.md": "desktop-v2.md",
    "desktop.md": "desktop-v22.md",
    "handoff.md": "handoff-v23.md",
}
STATE = ".codex/agent-relay-install/v2.3"
META = STATE + "/manifest.json"
check = worker.check


def dependencies(install):
    try:
        import yaml, zstandard
    except ImportError:
        check(install, "Dependencies missing. Run python -m pip install -r requirements.txt")
        command = [sys.executable, "-m", "pip", "install", "--only-binary=:all:"]
        if sys.prefix == sys.base_prefix:
            command.append("--user")
        subprocess.run(command + ["-r", str(ROOT / "requirements.txt")], check=True)
        # A first user-site installation may require a new interpreter.
        sys.exit(subprocess.call([sys.executable, "-B", "-X", "utf8", __file__]
                                 + [a for a in sys.argv[1:] if a != "--install-deps"]))


def checked(home, key):
    p = home / key
    check(p.is_relative_to(home) and p.resolve() == p, "Refusing redirected path: " + key)
    return p


def get(p):
    return p.read_bytes() if p.exists() else None


def put(p, data):
    if data is None:
        p.unlink(missing_ok=True)
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(".ar-" + uuid.uuid4().hex[:12])
    try:
        with tmp.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, p)
    finally:
        tmp.unlink(missing_ok=True)


def fingerprint(data):
    return None if data is None else sha256(data).hexdigest()


def sources(home):
    files = {}
    for client in (".codex", ".dsh"):
        for name in FILES:
            files[client + "/skills/agent-pair/" + name] = (ROOT / "agent-pair" / name).read_bytes()
    files[PLUGIN + "/desktop-plugin.mjs"] = (ROOT / "integrations/dsh/desktop-plugin.mjs").read_bytes()
    return files


def blocks(home):
    name = (home / PLUGIN / "desktop-plugin.mjs").as_posix().replace("'", "''")
    check("\n" not in name and "\r" not in name, "Invalid home")
    patch = ("# Agent Pair Desktop BEGIN\n- insert:\n"
             "    - id: agent-pair-desktop-v22\n"
             "      name: '" + name + "'\n# Agent Pair Desktop END\n")
    return {PATCH: patch, RULES: (ROOT / "integrations/codex/resume-rule.md").read_text(encoding="utf8")}


def validate_yaml(data):
    import yaml
    try:
        tree = yaml.compose(data.decode("utf-8-sig"))
    except yaml.YAMLError:
        raise ValueError("Cannot parse desktop patch. Check YAML before installing.") from None
    check(tree is None or isinstance(tree, yaml.SequenceNode) and not tree.flow_style,
          "Expected a block list in the desktop patch. Existing settings left intact.")


def append_block(key, old, block):
    raw = old or b""
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    first, last = block.splitlines()[0], block.splitlines()[-1]
    if key == PATCH:
        if text.strip() == "[]":
            raw = b""
        validate_yaml(raw)
    if first in text or last in text:
        check(text.count(first) == text.count(last) == 1 and first in text and last in text,
              "Conflicting markers: " + key)
        existing = text[text.index(first):text.index(last) + len(last)]
        # Accept the exact pre-rename heading without rewriting an installed rule.
        if key == RULES:
            existing = existing.replace("\n## AgentRelay · Agent Pair 续办\n",
                                        "\n## codex-DSH-bridge · Agent Pair 续办\n", 1)
        check(existing.replace("\n\n", "\n") == block.strip().replace("\n\n", "\n"),
              "Different managed block already exists. Inspect before upgrading: " + key)
        return old, ""
    if key == PATCH:
        check("agent-pair-desktop" not in text, "Plugin already registered outside markers")
    suffix = ("\n\n" if raw else "") + block
    if b"\r\n" in raw:
        suffix = suffix.replace("\n", "\r\n")
    data = raw + suffix.encode()
    if key == PATCH:
        validate_yaml(data)
    return data, suffix


def prior_path(key):
    parent, name = key.rsplit("/", 1)
    return parent + "/" + PRIOR_NAMES.get(name, name)


def plan(home, upgrade=False, rule=True, baseline=None):
    baseline = baseline or {}

    def original(key):
        return baseline[key] if key in baseline else get(checked(home, key))

    desired = sources(home)
    saved = {k: original(k) for k in desired}
    for client in (".codex", ".dsh"):
        folder = checked(home, client + "/skills/agent-pair")
        if folder.exists() and any(f.is_file() for f in folder.iterdir()):
            check(upgrade, "Existing skill. Back it up, then use install --upgrade: " + client)
    for key, value in saved.items():
        check(value is None or value == desired[key] or upgrade, "File conflict: " + key)
    added = {}
    replaced = {}
    for k, block in blocks(home).items():
        if k == RULES and not rule:
            continue
        saved[k] = original(k)
        data = saved[k]
        if k == PATCH and upgrade and data:
            # An unmanaged plugin registration must be restored on uninstall.
            old = block.replace("desktop-plugin.mjs", PRIOR_NAMES["desktop-plugin.mjs"])
            old_line, new_line = old.splitlines()[-2], block.splitlines()[-2]
            if old_line.encode() in data.splitlines():
                append_block(k, data, old)
                check(data.count(old_line.encode()) == 1, "Ambiguous plugin registration")
                data = data.replace(old_line.encode(), new_line.encode(), 1)
                replaced[k] = (new_line, old_line)
        desired[k], added[k] = append_block(k, data, block)
    return saved, desired, added, replaced


def commit(home, before, after):
    written = []
    try:
        for k, data in after.items():
            p = checked(home, k)
            check(get(p) == before[k], "Concurrent change: " + k)
            if data != before[k]:
                put(p, data)
                written.append(k)
                check(get(p) == data, "Write verification failed: " + k)
    except BaseException:
        for k in reversed(written):
            p = checked(home, k)
            if get(p) == after[k]:
                put(p, before[k])
        raise


def manifest(home):
    meta = json.loads(checked(home, META).read_text(encoding="utf8"))
    keys = set(sources(home))
    if "version" not in meta:
        keys = {prior_path(k) for k in keys}
    check(set(meta["blocks"]) in ({PATCH}, {PATCH, RULES}) and
          (keys | set(meta["blocks"])) == set(meta["before"]) == set(meta["after"]),
          "Invalid install manifest")
    return meta


def verify(home):
    meta = manifest(home)
    check(meta.get("version") == VERSION, "Previous installation found. Use install --upgrade.")
    for key, data in sources(home).items():
        check(get(checked(home, key)) == data, "Missing or changed: " + key)
    for key, block in blocks(home).items():
        if key in meta["blocks"]:
            p = checked(home, key)
            check(p.is_file() and not append_block(key, p.read_bytes(), block)[1],
                  "Missing integration: " + key)
    for name in ("inbox", "reports"):
        check(checked(home, PLUGIN + "/" + name).is_dir(), "Missing desktop directory")
    return meta


def prepare_install(home, upgrade=False, rule=True):
    """Build the same write plan for inspection and installation, without writing."""
    marker = checked(home, META)
    snapshot, baseline = {}, {}
    if marker.exists():
        previous = manifest(home)
        if previous.get("version") == VERSION:
            verify(home)
            return None
        check(previous.get("version", "2.3") in ("2.3", "2.3.1"),
              "Unrecognized installation version. Inspect before changing files.")
        check(upgrade, "Previous installation found. Close Desktop and use install --upgrade.")
        # Compute removal in memory. Commit the entire switch once, including the new ledger.
        snapshot, baseline = restore_plan(home)
        rule = rule and RULES in previous["blocks"]
    before, after, added, replaced = plan(home, upgrade, rule, baseline)
    if snapshot:
        for k in after.keys() - snapshot.keys():
            if k not in (PATCH, RULES):
                check(before[k] is None, "New path already in use: " + k)
    for name in ("inbox", "reports"):
        folder = checked(home, PLUGIN + "/" + name)
        check(not folder.exists() or folder.is_dir(), "Desktop directory conflict")
    return before, after, added, replaced, baseline, snapshot


def install(home, upgrade=False, rule=True):
    prepared = prepare_install(home, upgrade, rule)
    if prepared is None:
        print("Already installed. Files verified. Uninstall first to change rule options.")
        return
    before, after, added, replaced, baseline, snapshot = prepared
    for name in ("inbox", "reports"):
        checked(home, PLUGIN + "/" + name).mkdir(parents=True, exist_ok=True)
    vault = checked(home, STATE + "/backup-" + uuid.uuid4().hex[:12])
    vault.mkdir(parents=True)
    for key, data in before.items():
        if data is not None:
            put(vault / key, data)
            check(get(vault / key) == data, "Backup failed: " + key)
    meta = dict(version=VERSION, backup=vault.name, blocks=added, replaced=replaced,
                before={k: fingerprint(v) for k,v in before.items()},
                after={k: fingerprint(v) for k,v in after.items()})
    # Install the new files and registration before retiring the previous filenames.
    current = {**before, META: None, **snapshot}
    final = dict(after)
    for key, value in baseline.items():
        if key != META:
            final.setdefault(key, value)
    final[META] = json.dumps(meta, indent=2).encode()
    commit(home, current, final)
    print("Installed codex-DSH-bridge v" + VERSION + ". Backups:", vault)
    print("Reopen DSH Desktop and Codex. Then run python setup_relay.py doctor")


def restore_plan(home):
    ledger = checked(home, META).read_bytes()
    meta = manifest(home)
    check(ledger == checked(home, META).read_bytes(), "Concurrent ledger change")
    name = meta["backup"]
    check(name.startswith("backup-") and Path(name).name == name, "Invalid backup")
    before, after = {}, {}
    for k, expected in meta["after"].items():
        data = before[k] = get(checked(home, k))
        if k in meta["blocks"]:
            suffix = meta["blocks"][k].encode()
            if not suffix:
                if k in meta.get("replaced", {}):
                    new, old = meta["replaced"][k]
                    check(data and data.count(new.encode()) == 1, "Edited registration: " + k)
                    after[k] = data.replace(new.encode(), old.encode(), 1)
                continue
            check(data and data.count(suffix) == 1, "Edited integration. Inspect first: " + k)
            result = data.replace(suffix, b"", 1)
            if k == PATCH and meta["before"][k] is not None:
                original = get(checked(home, STATE + "/" + name + "/" + k))
                check(fingerprint(original) == meta["before"][k], "Backup mismatch: " + k)
                if original.decode("utf-8-sig").strip() == "[]" and not result.strip():
                    result = original
            after[k] = result if result or meta["before"][k] is not None else None
        else:
            check(fingerprint(data) == expected, "Preserving locally edited file: " + k)
            prior = get(checked(home, STATE + "/" + name + "/" + k))
            check(fingerprint(prior) == meta["before"][k], "Backup mismatch: " + k)
            after[k] = prior
    before[META] = ledger
    after[META] = None
    return before, after


def uninstall(home):
    before, after = restore_plan(home)
    commit(home, before, after)
    print("Uninstalled. Backups, task data and unrelated settings preserved.")


TESTED_DESKTOP = "0.3.0-rc.2"


def windows_supported():
    if os.name != "nt":
        return False
    release = sys.getwindowsversion()
    return release.major == 10 and release.product_type == 1


def default_homes(home):
    for key, default in (("CODEX_HOME", ".codex"), ("DSH_HOME", ".dsh")):
        check(not os.getenv(key) or Path(os.environ[key]).resolve() == home / default,
              key + " must use the default home for this release")


def plugin_running(home):
    """Check local readiness only. Never start a client or read a conversation."""
    import desktop
    receipt = checked(home, PLUGIN + "/ready.json")
    check(desktop.HOME == receipt.parent and receipt.is_file(), "Plugin not ready")
    ready = desktop.connected()
    pid, timestamp = ready["pid"], ready["time"]
    check(type(pid) is int and 0 < pid < 2**31 and type(timestamp) is int
          and 0 < timestamp <= int(time.time() * 1000)
          and uuid.UUID(ready["boot"]).version == 4,
          "Invalid plugin receipt")
    # Reject a PID reused by another process after the marker was written.
    ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    probe = ("$ErrorActionPreference='Stop';$p=Get-Process -Id " + str(pid) + ";"
             "$start=([DateTimeOffset]$p.StartTime).ToUnixTimeMilliseconds();"
             "if(!$start -or $start -gt " + str(timestamp) + "){exit 1}")
    result = subprocess.run([str(ps), "-NoProfile", "-NonInteractive", "-Command", probe],
                            capture_output=True, timeout=15)
    check(result.returncode == 0 and ready == desktop.connected(), "Stale plugin receipt")


def diagnostics(home, command, rule=True):
    report = dict(schema_version=1, version=VERSION, command=command, checks=[],
                  installation="unknown", resume_rule="unknown", live_access="not_tested",
                  pairing="not_checked")

    def record(key, status="pass", hint="", **facts):
        report["checks"].append(dict(id=key, status=status, hint=hint, **facts))

    def finish(state, action, ok=False):
        report.update(state=state, next_action=action, ok=ok,
                      review_required=any(c["status"] == "warn" for c in report["checks"]))
        return report

    def failed():
        return any(c["status"] == "fail" for c in report["checks"])

    # Do not echo exception strings, user paths, environment contents or receipts.
    try:
        if not windows_supported():
            record("windows", "fail", "Use Windows 10 or 11.")
        else:
            record("windows")
        py = ".".join(map(str, sys.version_info[:3]))
        if (3, 10) <= sys.version_info[:2] <= (3, 13) and sys.maxsize > 2**32:
            record("python", version=py)
        else:
            record("python", "fail", "Select a 64-bit Python 3.10 through 3.13.", version=py)
        if failed():
            return finish("blocked", "check_platform")
        default_homes(home)
        record("homes")
    except (OSError, ValueError, RuntimeError):
        record("homes", "fail", "Use the default Codex and DSH user directories.")
        return finish("blocked", "check_homes")

    try:
        for key, folder, hint in (
            ("codex_profile", ".codex", "Initialize Codex under this Windows user first."),
            ("dsh_profile", ".dsh/profiles/desktop", "Initialize DSH Desktop and sign in first."),
        ):
            if checked(home, folder).is_dir():
                record(key)
            else:
                record(key, "fail", hint)
        if (home / ".codex/AGENTS.override.md").is_file():
            record("rule_precedence", "warn", "Check whether AGENTS.override.md shadows the resume rule.")
    except (OSError, ValueError, RuntimeError):
        record("profiles", "fail", "Check permissions and redirected profile paths.")
    try:
        info = worker.desktop()
        version = info["version"]
        check(re.fullmatch(r"\d+\.\d+\.\d+[\w.+-]{0,40}", version), "Bad version")
        if version == TESTED_DESKTOP:
            record("desktop", version=version)
        else:
            record("desktop", "warn", "Retest this version before using it for real work.", version=version)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        record("desktop", "fail", "Check DSH Desktop >=0.3.0, its bundled CLI and DSH_DESKTOP_EXE.")
    if failed():
        return finish("blocked", "check_clients")

    for module, package, pinned in (("yaml", "PyYAML", "6.0.3"), ("zstandard", "zstandard", "0.25.0")):
        try:
            installed = importlib.import_module(module).__version__
            if installed == pinned:
                record(package, version=pinned)
            else:
                record(package, "warn", "Review dependency version against requirements.txt.", expected=pinned)
        except (ImportError, OSError, AttributeError):
            record(package, "fail", "Check this interpreter and the pinned binary wheels.")
    if failed():
        if importlib.util.find_spec("pip") is None:
            record("pip", "fail", "Select an interpreter with pip.")
            return finish("blocked", "check_python")
        return finish("needs_dependencies", "review_dependencies")

    try:
        exists = checked(home, META).is_file()
        if exists:
            meta = manifest(home)
            report["installation"] = "current" if meta.get("version") == VERSION else "previous"
        else:
            report["installation"] = "absent"
        if report["installation"] == "current":
            verify(home)
            report["resume_rule"] = "installed" if RULES in meta["blocks"] else "skipped"
            record("managed_files")
        else:
            # Only an existing ledger can select the migration path automatically.
            # Do not evaluate unmanaged conflicts with --upgrade.
            prepared = prepare_install(home, upgrade=exists, rule=rule)
            report["planned_resume_rule"] = RULES in prepared[1]
            record("install_plan")
            action = "review_upgrade" if exists else "review_install"
            if command == "doctor":
                record("managed_files", "fail", "Run preflight before installing this release.")
                return finish("not_installed", "run_preflight")
            return finish("ready_to_upgrade" if exists else "ready_to_install", action, True)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, IndexError):
        record("managed_files", "fail", "Inspect the ledger, skill files, patch and rule markers. Preserve local edits.")
        return finish("conflict", "inspect_files")
    if command == "preflight":
        return finish("installed", "run_doctor", True)
    try:
        plugin_running(home)
        record("desktop_plugin")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        record("desktop_plugin", "fail", "Check plugin registration. When idle, reopen DSH Desktop and retry doctor.")
        return finish("plugin_not_ready", "check_plugin")
    return finish("local_ready", "check_pairing", True)


def show_report(report, as_json):
    if as_json:
        print(json.dumps(report, ensure_ascii=True, separators=(",", ":")))
    else:
        print("codex-DSH-bridge", report["version"], report["command"])
        for item in report["checks"]:
            print(item["status"].upper(), item["id"], item.get("version", ""), item["hint"])
        print("Conditional Codex rule:", report["resume_rule"])
        print(report["state"], "-", report["next_action"])
        print("Pairing, login and model access have not been tested.")
    return 0 if report["ok"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("command", choices=["preflight", "install", "doctor", "uninstall"])
    parser.add_argument("--upgrade", action="store_true", help="Migrate an approved previous installation")
    parser.add_argument("--no-rule", action="store_true", help="Leave global Codex instructions unchanged")
    parser.add_argument("--install-deps", action="store_true", help="Use pip if a required import is missing")
    parser.add_argument("--json", action="store_true", help="One JSON report for preflight or doctor")
    a = parser.parse_args()
    if a.command in ("preflight", "doctor"):
        if a.install_deps or a.upgrade or (a.no_rule and a.command != "preflight"):
            parser.error("Checks are read-only. Only preflight accepts --no-rule.")
        try:
            report = diagnostics(Path.home().resolve(), a.command, not a.no_rule)
        except Exception:
            if not a.json:
                raise
            report = dict(schema_version=1, version=VERSION, command=a.command, state="blocked",
                          next_action="inspect_environment", ok=False, review_required=True,
                          installation="unknown", resume_rule="unknown", live_access="not_tested",
                          pairing="not_checked", checks=[dict(id="environment", status="fail",
                          hint="Check the package and interpreter. Run the text command locally for details.")])
        return show_report(report, a.json)
    if a.json:
        parser.error("--json is only available for preflight and doctor")
    check(os.name == "nt" and sys.version_info >= (3, 10), "Requires Windows and Python 3.10+")
    home = Path.home().resolve()
    default_homes(home)
    if a.command == "uninstall":
        uninstall(home)
        return
    check(checked(home, ".dsh/profiles/desktop").is_dir(),
          "Open DSH Desktop once and sign in before installing.")
    info = worker.desktop()
    print("codex-DSH-bridge", VERSION, "/ DSH Desktop", info["version"])
    if info["version"] != TESTED_DESKTOP:
        print("Warning: desktop integration tested on " + TESTED_DESKTOP + ". Recheck compatibility.")
    dependencies(a.install_deps)
    install(home, a.upgrade, not a.no_rule)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, ImportError, subprocess.SubprocessError) as exc:
        sys.exit("codex-DSH-bridge: " + str(exc))
