"""AgentRelay installer. Only fixed files under the current user's home are managed."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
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


def install(home, upgrade=False, rule=True):
    marker = checked(home, META)
    snapshot, baseline = {}, {}
    if marker.exists():
        previous = manifest(home)
        if previous.get("version") == VERSION:
            verify(home)
            print("Already installed. Files verified. Uninstall first to change rule options.")
            return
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
    print("Installed AgentRelay v" + VERSION + ". Backups:", vault)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("command", choices=["install", "doctor", "uninstall"])
    parser.add_argument("--upgrade", action="store_true", help="Migrate the previous installation or back up unmanaged files")
    parser.add_argument("--no-rule", action="store_true", help="Leave global Codex instructions unchanged")
    parser.add_argument("--install-deps", action="store_true", help="Use pip if a required import is missing")
    a = parser.parse_args()
    check(os.name == "nt" and sys.version_info >= (3, 10), "Requires Windows and Python 3.10+")
    home = Path.home().resolve()
    for key, default in (("CODEX_HOME", ".codex"), ("DSH_HOME", ".dsh")):
        check(not os.getenv(key) or Path(os.environ[key]).resolve() == home / default,
              key + " must use the default home for this release")
    if a.command == "uninstall":
        uninstall(home)
        return
    check(checked(home, ".dsh/profiles/desktop").is_dir(),
          "Open DSH Desktop once and sign in before installing.")
    info = worker.desktop()
    print("AgentRelay", VERSION, "/ DSH Desktop", info["version"])
    if info["version"] != "0.3.0-rc.2":
        print("Warning: desktop integration tested on 0.3.0-rc.2. Recheck compatibility.")
    dependencies(a.install_deps)
    if a.command == "install":
        install(home, a.upgrade, not a.no_rule)
        return
    meta = verify(home)
    print("OK: both skills, local desktop plugin, profile, Python dependencies.")
    print("Conditional Codex rule:", "installed" if RULES in meta["blocks"] else "skipped")
    if (home / ".codex/AGENTS.override.md").is_file():
        print("Check AGENTS.override.md for precedence over AGENTS.md.")
    import desktop
    check((home / PLUGIN / "ready.json").is_file(), "Plugin not ready. Open or restart DSH Desktop.")
    ready = desktop.connected()
    pid = int(ready["pid"])
    ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    check(subprocess.run([str(ps), "-NoProfile", "-NonInteractive", "-Command",
                          "if(!(Get-Process -Id " + str(pid) + " -ErrorAction SilentlyContinue)){exit 1}"]).returncode == 0,
          "Stale plugin receipt. Check DSH Desktop.")
    print("OK: plugin ready marker and process found. Login and model access require a separate live test.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, ImportError, subprocess.SubprocessError) as exc:
        sys.exit("AgentRelay: " + str(exc))
