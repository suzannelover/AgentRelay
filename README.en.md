# AgentRelay v2.3.1

**Codex leads. DeepSeek runs the tasks. Hit your limit? Keep working in DSH and come back without starting over.**

<picture>
  <source media="(max-width: 640px)" srcset="assets/relay-en-mobile.svg">
  <img src="assets/relay-en.svg" width="100%" alt="Codex delegates batch tests to DSH. Steer the task or take over when Codex hits its limit. Return to Codex to sync decisions and review results.">
</picture>

[Download Windows ZIP](https://github.com/suzannelover/AgentRelay/archive/refs/heads/main.zip) · [Quick start](#quick-start) · [How handoff works](#how-handoff-works) · [简体中文](README.md)

If you rely on **Codex to lead a project** and regularly use **DeepSeek Harness (DSH)**, you may know this trade-off.

On ChatGPT Plus, you can hit your five-hour Codex limit halfway through a test run. You could move the whole project to DSH, but you still want Codex to weigh design decisions and review the result.

Keep both windows open and you become the messenger. First you explain the plan to DSH. Later you tell Codex what changed, why it changed and where the results went. Miss one decision and the next review can send you back to square one.

**AgentRelay pairs the two workspaces for one project.** Plan the work and agree on acceptance criteria in Codex. Once you approve a task, it appears as a conversation in the right DSH project. Step in whenever you want. When you return to Codex, it can catch up on the authorized conversation, check the artifacts and take the lead again.

## One task, two switches, no second briefing

Imagine you are shipping a CSV order importer. Importing the same file twice should never duplicate an order or lose a legitimate one.

**1. Set the direction in Codex and delegate the batch tests**

> Define the release criteria. Have DSH run the existing import samples and save the failures and output files. I want you to review the results before we ship.

After you approve the scope, Codex creates `Codex · order-import` in the paired DSH project. You can reserve more of your Codex usage for design decisions, investigating failures and final review.

**2. Steer the work directly in DSH**

You notice DSH is about to flag duplicates by phone number. Open that conversation and step in.

> Hold on. One customer can place two orders. Match on order ID and add a case with two different orders from the same phone number.

You can correct the approach without routing a message through Codex. Even a decision that only appears in chat can come back with the next sync.

**3. Hit your Codex limit? Keep leading the work in DSH**

> Keep the new rule. List the failing samples separately. Import the same file twice and record how many orders each pass adds.

The original task, samples and discussion are already in that workspace and conversation. You can keep investigating, change direction or request another check without waiting for Codex to become available.

**4. Return to Codex for the release decision**

> Pick up order-import. Check what we changed in DSH, verify the results and tell me what's still blocking release.

Codex reads the last handoff brief and the new conversation and progress entries, then checks the samples and output files. The review now asks **whether both orders from the same phone number survived and whether the second import added any duplicates**. The decision you made mid-run becomes part of the review without you having to reconstruct the chat.

## What you save

| What gets expensive | How AgentRelay helps |
| --- | --- |
| **Codex usage** | Hand batch tests, log analysis and well-defined edits to DSH. Keep design decisions and quality review in Codex. |
| **Time spent waiting** | The task opens in a native DSH conversation. Watch, steer or take over at any time, even before you hit a limit. |
| **Repeated explanations** | Sync each task from the last reviewed position. A new Codex conversation can pick up the brief saved in the project. |
| **Rework after a decision changes** | Check the latest discussion against the task record and actual files. Pause when the evidence conflicts or another writer may still be active. |

**Keep your existing tools.** Use the Codex and DSH clients you already have and the DeepSeek account signed in to DSH. AgentRelay needs no separate API key, server, database or third chat interface. Conversation sync runs on demand at handoff and when you resume. Unrelated projects stay quiet.

> You decide when to switch. Each account meters its own usage. DSH tasks may consume credits and savings depend on how you divide the work. Sync covers authorized, linked task conversations and records. It does not merge all chats or mirror your code.

## Quick start

**Upgrading from v2.3** — Finish active tasks and exit DSH. Extract into a new folder, run `python -B -X utf8 setup_relay.py install --install-deps --upgrade`, then run the check in step 3. The installer migrates the previous manifest and plugin path, preserving pairings, receipts, review checkpoints and the previous rule preference. Resolve local edits to managed files before retrying. Existing projects do not need to pair again.

### 1. Install and check

Use Windows 10/11, 64-bit Python 3.10–3.13 available as `python`, Codex, and DSH Desktop under one Windows account with the default `~/.codex` and `~/.dsh` directories. Desktop was tested with `0.3.0-rc.2`. Retest other versions. Open DSH Desktop once, sign in to DeepSeek, check that `deepseek-flash` is available, let running tasks finish and fully exit DSH.

1. Download and extract the ZIP or clone this repository. Find the folder containing `install.cmd`.
2. Review the changes below. Double-click `install.cmd` and press Y to confirm. No administrator privileges are required. Missing [zstandard and PyYAML dependencies](requirements.txt) are installed with pip. Alternatively, run `python -B -X utf8 setup_relay.py install --install-deps` from this folder in PowerShell.
3. Reopen DSH Desktop and Codex. Run `python -B -X utf8 setup_relay.py doctor` from the extracted folder. This checks installed files, the desktop ready marker and its process. Neither command submits work. Checking account and model access requires a separately approved live task.

<details>
<summary>Install locations, upgrades, removal and troubleshooting</summary>

- Both `~/.codex/skills/agent-pair` and `~/.dsh/skills/agent-pair` receive the skill. The plugin goes in `~/.codex/agent-pair-desktop`. The installer appends its registration to `~/.dsh/profiles/desktop/cordis.patch.yml`. It runs inside Desktop with your local user privileges and watches a local queue without opening network ports. Install only trusted code.
- A [conditional rule](integrations/codex/resume-rule.md) is appended to `~/.codex/AGENTS.md`. Unpaired and unrelated work is skipped silently. Add `--no-rule` on first install to opt out, then explicitly request sync using `$agent-pair`. The installer leaves project registrations, credentials and model defaults alone.
- Existing unmanaged skills stop installation by default. Back them up, compare changes and run `python -B -X utf8 setup_relay.py install --install-deps --upgrade` to replace overlapping distribution files. Backups under `~/.codex/agent-relay-install/v2.3` may contain personal settings. Keep them private. Repeating the same managed install checks the installed files.
- To uninstall, finish active work, exit DSH and run `python -B -X utf8 setup_relay.py uninstall` from the same distribution. Sessions, project data, backups and Python packages remain. Overwritten files are restored. Inspect modified managed files or conflicting markers before retrying.
- If shortcut discovery fails, set `$env:DSH_DESKTOP_EXE = 'D:\Apps\DeepSeek Harness\DeepSeek Harness.exe'` to your actual path in PowerShell. Install and check from that terminal. Ensure Codex inherits this setting for later dispatch. Use the desktop CLI bundled with the app.
- If the plugin is missing, check Desktop compatibility, restart the app fully and check profile loading. Inspect timeouts before taking further action. Do not resubmit. Use the same Python environment in Codex.
- No standalone Node installation is required for normal use. Run `python -B -X utf8 tests/run.py` in a writable checkout for offline tests. The optional mock desktop test needs Node.js 18+ and is skipped without Node.

</details>

### 2. Pair two projects

Open separate workspaces for the same project in each client. Pick a shared directory accessible to both clients and dedicated to this pair. Keep all three directories separate, with none nested inside another.

| Location | Example | Contents |
| --- | --- | --- |
| Codex project | `D:\Projects\Demo-Codex` | Plan, approval evidence and dispatch records |
| DSH project | `D:\Projects\Demo-DSH` | Task records, test results and other artifacts |
| Shared directory | `D:\AgentRelay-Shared\Demo` | Project registration in `pair.json` |

Ask either client to start the handshake.

> Use AgentRelay (agent-pair) to pair this project with its counterpart in the other client. Check the workspace roots, suggest a shared directory, and tell me which files will change. Wait for my approval before generating the pairing prompt.

After approval, the initiating client creates a pending `pair.json`. Paste the generated prompt into the other project's session. That client checks the paths, registers the project in `AGENTS.md`, and confirms the pair. Return to the first client and say “Pairing complete.” It verifies the registration and saves its own project entry. Reuse the pair when the ID and paths match.

Pairing associates workspaces. It does not copy code, mirror directories, share accounts, or authorize model calls.

### 3. Delegate a verifiable task

Create a small synthetic `samples/demo.csv` in the DSH workspace. Specify the boundaries in Codex.

> Delegate demo-check to DSH. Read only samples/demo.csv in the DSH workspace. Exclude the header, count the data rows, write the result to results/count.txt, and track progress in agent-pair/tasks/demo-check.md. Leave the input unchanged. Explain the account, cost, permissions, follow-up access, local summary storage and verification plan. Wait for my approval before starting.

After approval, the plugin creates a regular conversation in the registered DSH project. Creating a new desktop project requires specific approval. DSH records scope, progress, evidence, blockers and next steps in `agent-pair/tasks/<task-id>.md`. See the [task record template](examples/task-record.md).

### 4. Switch clients

- **In DSH**, open `Codex · demo-check`. Steer the current turn or continue in that conversation. Try “Preserve the input, explain whether you excluded the header, and update the record.”
- **Back in Codex**, ask “Continue demo-check. Sync this conversation, check the input count and output independently, then tell me what remains.” Reading follow-ups requires approval. Check for concurrent changes before acting on the last saved status.
- **In headless mode**, wait for the worker to stop and resume from the record. Desktop sync requires a separately approved attachment of the previous session.

## How handoff works

| Goal | Entry point |
| --- | --- |
| Steer a running task or take over in DSH | [Desktop dispatch](agent-pair/references/desktop.md) by default. Open `Codex · <task-id>` in the paired project |
| Catch up on decisions and progress in the same conversation | [On-demand incremental sync](agent-pair/references/handoff.md) with a review checkpoint |
| Explicitly run in the background or resume a task that has not moved to Desktop | [Headless mode](agent-pair/references/headless.md) using the CLI bundled with Desktop |

Either client can initiate pairing. Automated dispatch runs **Codex → DSH**. You decide which client leads each phase. The skill name remains [`$agent-pair`](agent-pair/SKILL.md). The registration format stays at v2 and the desktop protocol at v2.2.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Codex
    participant D as DSH desktop project
    participant R as Local history and task record
    U->>C: Agree on release criteria and approve the task
    C->>D: Open order-import and delegate batch tests
    U->>D: Switch to order ID for duplicate detection
    D->>R: Save the decision and test progress
    Note over U,D: Codex limit reached. Continue in DSH.
    U->>D: Import the same file twice
    D->>R: Update conversation, task record and results
    Note over U,C: Codex available again. Return for review.
    U->>C: Resume order-import and check release criteria
    C->>R: Read changes since the last review
    R-->>C: New messages, progress and output paths
    C->>C: Check artifacts against the new rule and save a brief
    C-->>U: Report verified results and remaining blockers
```

**Desktop dispatch.** A local plugin receives approved tasks through files without opening a network port. Each new task gets a regular desktop conversation using the signed-in DeepSeek account. The plugin submits only the initial message. You continue directly in DSH. The original dispatch receipt covers only that first turn.

**On-demand sync.** When resuming, Codex checks the current project's pairing markers and silently skips unrelated work. Within the approved scope, `handoff.py read` returns the previous brief, new user text, visible replies, turn status and task record changes in pages. It does not poll in the background or send messages to DSH. Unrelated conversations, hidden reasoning and attachment bodies are excluded.

**Review before advancing.** Codex checks changes of direction and actual files, then uses `ack` to save a cumulative brief and cursor. It reads again until caught up. State lives under `.agent-pair/<pair-id>/handoff-v23/<task-id>.json` in the Codex project. Unacknowledged content remains available after interruptions. Resolve rewritten history, project mismatches or possible concurrent writes before continuing affected work.

## Repository layout

| Path | Contents |
| --- | --- |
| [VERSION](VERSION) | Release number, also available with `python setup_relay.py --version` |
| [agent-pair](agent-pair/SKILL.md) | Shared skill, instructions, dispatch, headless execution and handoff scripts |
| [integrations/codex](integrations/codex/resume-rule.md) | Conditional resume instructions for Codex |
| [integrations/dsh](integrations/dsh/desktop-plugin.mjs) | DSH desktop plugin |
| [examples](examples/task-record.md) · [tests](tests/run.py) | Task record template and offline tests |

## Validation and other agents

- Earlier live validation ran on Windows with DSH Desktop `0.3.0-rc.2`. Live testing covered desktop dispatch, switching from A to B during execution, and a follow-up in the same conversation. Offline replay of that history recovered a chat-only marker. A subsequent read returned zero new events and retained the brief. The package also includes 41 offline tests for installation, rollback, desktop delivery, worker arguments and incremental sync. The reader depends on the DSH v4 log format and Python `zstandard`. Retest after client upgrades.
- **Gemini / Google Antigravity** has no built-in adapter. [Antigravity CLI](https://antigravity.google/docs/cli/headless/) can resume a conversation by ID. You can reuse the task record template manually. Automated Codex–Gemini or Gemini–DSH workflows require client-specific project mapping, dispatch, session recovery, permission handling and progress tracking. Renaming an agent will not enable these features.

## Permissions and privacy

- Agree on the scope of pairing, dispatch and subsequent conversation access. Before dispatch, identify the model and account, possible costs, allowed paths, follow-up access and acceptance criteria. Switching clients does not expand approval.
- Submit once per approved launch. Check status before acting on a timeout. Verify artifacts independently of exit codes or completion messages.
- Restrict the shared and plugin directories to trusted users. Keep credentials, approval text, private conversations, local handoff summaries and real project data out of public repositories.

## License

This repository does not include an explicit open-source license. Use, modification and redistribution are subject to permission from the repository owner.
