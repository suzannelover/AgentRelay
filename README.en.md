# codex-DSH-bridge v2.3.2

**Codex leads. DeepSeek executes. Switch when you hit a limit. Pick up where you left off.**

codex-DSH-bridge is a lightweight Windows tool that lets OpenAI Codex delegate tasks to DeepSeek Harness (DSH) Desktop. Take over in the same DSH conversation, then sync decisions and progress on demand when you return to Codex.

Use [suzannelover/codex-DSH-bridge](https://github.com/suzannelover/codex-DSH-bridge) for this project. The installed skill is named `agent-pair`.

<picture>
  <source media="(max-width: 640px)" srcset="assets/relay-en-mobile.svg">
  <img src="assets/relay-en.svg" width="100%" alt="Codex delegates batch tests to DSH. Steer the task or take over when Codex hits its limit. Return to Codex to sync decisions and review results.">
</picture>

[Download Windows ZIP](https://github.com/suzannelover/codex-DSH-bridge/archive/refs/heads/main.zip) · [Why codex-DSH-bridge](#why-use-codex-dsh-bridge) · [Example](#one-task-two-switches-no-second-briefing) · [Quick start](#quick-start) · [How handoff works](#how-handoff-works) · [FAQ](#faq) · [Agent guide](llms.txt) · [简体中文](README.md)

**Ask your local agent to set up codex-DSH-bridge** · [Setup guide](AGENTS.md) · [Capabilities and compatibility](agentrelay.json)

> https://github.com/suzannelover/codex-DSH-bridge — Check whether this Windows PC is compatible. Explain any changes before installing. Once approved, install and configure codex-DSH-bridge, then run the local checks. Leave project pairing and live tasks for separate approval.

## Why we built codex-DSH-bridge

If you use both **Codex and DeepSeek Harness (DSH)**, you might recognize yourself here.

- You count on Codex for planning, architecture, difficult debugging and the quality of the final result.
- You may be on ChatGPT Plus and often hit your five-hour Codex limit halfway through a project.
- For your workload, DSH is an affordable way to handle much of the day-to-day work.
- When you hand an entire complex project to DSH, you sometimes miss the judgment you rely on Codex for.
- You want to use both tools without spending your day copying messages, explaining decisions and keeping two conversations in sync.

**You already have two capable AI assistants. What's missing is a practical way for them to work together.**

Three moments made us want a better workflow.

**You run out of Codex usage just when you need its judgment.** After dozens of test runs, pages of logs and a batch of routine edits, you're ready to ask Codex about the remaining failures and whether to ship. That's when you hit your limit.

**The limit can wait. The project can't.** Switch to DSH and you have to explain why you chose this design, what must stay untouched and where you got stuck. A few hours later, you're briefing Codex on everything that happened in DSH. You've become the messenger between your two agents.

**Both agents are making progress, but they're following different decisions.** Codex proposed plan A. You and DSH found a problem and switched to plan B. Back in Codex, the review still assumes plan A and risks undoing the fix.

We built codex-DSH-bridge so you can spend more time deciding what to do next and less time explaining what just happened.

## Why use codex-DSH-bridge?

| What matters | What changes |
| --- | --- |
| **Make your Codex usage go further** | Delegate suitable execution work to DSH and keep more of your Codex budget for key decisions and quality review. |
| **Keep working when you hit a limit** | Open the existing DSH conversation and pick up the task with its execution history already there. |
| **Stop repeating the project brief** | Task delegation and on-demand incremental sync reduce the explanations needed each time you switch. |
| **Keep decisions and deliverables aligned** | Review recent discussions, changes of plan and actual outputs before resuming. Avoid rework and conflicting edits. |
| **Step in or take over at any time** | Open the native DSH conversation to check progress, steer a running task or lead the next phase yourself. |
| **Keep your existing setup** | Use the same accounts, projects and clients without deploying a separate collaboration server. |

## One project, two agents, three ways to work

### 1. Codex leads and DSH executes

Start in Codex as usual. Discuss the requirements and architecture, break the work into tasks, agree on acceptance criteria and decide together what to delegate.

```mermaid
flowchart LR
    C["Codex plans<br/>Design and scope"]
    C -->|You approve| D["DSH executes<br/>Code, test, debug"]
    D -->|Results and evidence| R["Codex reviews<br/>Verify outputs"]
    style C fill:#dbeafe,stroke:#2563eb,color:#172554
    style D fill:#dcfce7,stroke:#059669,color:#14532d
    style R fill:#dbeafe,stroke:#2563eb,color:#172554
```

For example, let DSH run a test suite and collect failing cases. Ask Codex to investigate the failures and decide whether the design needs to change. That division of work can stretch your Codex usage further.

### 2. Hit your Codex limit? Take the lead in DSH

**Desktop tasks appear as native conversations in the corresponding DSH project.** Expand the project and open `Codex · <task-id>` just as you would any other conversation.

```mermaid
flowchart LR
    A["DSH is running the task"] --> B["Codex limit reached"]
    B --> C["Open the same DSH chat"]
    C --> D["Lead the next phase in DSH"]
    style B fill:#ffedd5,stroke:#ea580c,color:#7c2d12
    style C fill:#dcfce7,stroke:#059669,color:#14532d
    style D fill:#dcfce7,stroke:#059669,color:#14532d
```

DSH already has the brief it received, the steps it took and the results it produced. Continue the task, change the approach based on what you learned, discuss new requirements or start the next phase.

**The handoff starts with the first assignment.** Even if Codex can no longer reply, you don't have to wait for it to write a handoff note.

### 3. When your limit resets, bring Codex back up to speed

You might have spent hours in DSH, worked through dozens of messages, ruled out one approach and uncovered another issue. Return to the same Codex project and ask in plain language.

> I'm back. Let's pick up the project. First, check what DSH and I have done since we last spoke.

```mermaid
flowchart LR
    A["Return to Codex"] --> B["Sync on demand<br/>Chats and decisions"]
    B --> C["Verify progress and outputs"]
    C --> D["Codex leads again<br/>Plan the next step"]
    style B fill:#dcfce7,stroke:#059669,color:#14532d
    style C fill:#dbeafe,stroke:#2563eb,color:#172554
    style D fill:#dbeafe,stroke:#2563eb,color:#172554
```

Within the scope you approved, Codex picks up from the last reviewed position and checks the task record and actual files to answer three questions.

- **What changed?** What did you discuss with DSH? Which decisions did you revise or cancel?
- **Where does the work stand?** What was completed, which files were delivered and what has been verified?
- **What's next?** Which problems remain open and where should work resume?

Even a new Codex conversation in the same project can use the saved handoff brief. You don't have to turn dozens of chat messages into a project report.

## Step into the conversation whenever you want

**You can switch long before you hit a limit.** Each agent keeps its own client, project and conversation. If DSH is heading in the wrong direction, steer it directly in the original chat.

> Hold on. Pause this approach and test the alternative we just discussed.

You can correct a single step or stay in DSH for the next few hours. Even if a key decision only appeared in chat, Codex can pick it up during the next authorized sync.

**You decide when to step in and who leads the next phase.**

## Lightweight by design

Keep using Codex and DSH the way you already do.

| Area | What you can skip |
| --- | --- |
| Infrastructure | No additional server, message broker or database service to deploy. |
| Accounts | Reuse the clients and accounts you already have. No extra model subscription or API key is needed for codex-DSH-bridge. |
| Daily work | No third chat interface to learn or repeated copying of conversations between clients. |
| Sync | Local records are read on demand at handoff and when you resume. No ongoing model calls for background sync. Unpaired projects are skipped silently. |

Install the skill, pair the projects and start working together.

> Each account meters its own usage. DSH tasks may consume credits and savings depend on how you divide the work. Sync covers authorized, linked task conversations and records. It does not merge all chats or mirror your code.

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

## FAQ

### How can I keep working with DeepSeek when I hit my Codex usage limit?

If Codex already delegated the task through codex-DSH-bridge, open `Codex · <task-id>` in the paired DeepSeek Harness desktop project. Continue from the work already in that conversation, even while Codex is unavailable. **DSH cannot recover a conversation that only took place in Codex.**

### Can Codex plan and review while DeepSeek writes code and runs tests?

Yes. Once you pair the projects and approve the task, Codex delegates it to a [native DSH desktop session](agent-pair/references/desktop.md). You can steer it mid-run, for example, “Run the failing tests before changing any code.” Return to Codex to review the changes and test results. Each account tracks usage separately.

### How does Codex catch up if I change the plan in DSH?

Ask Codex to [sync the linked session on demand](agent-pair/references/handoff.md). Within the scope you approved, it reads new messages and task updates since the last checkpoint, then checks the actual files. Separate chats stay separate. codex-DSH-bridge does not merge working directories.

### Can I use just a DeepSeek API key? Does this work with Gemini?

The current release requires Codex and a signed-in DeepSeek Harness desktop client on Windows. An API key or web chat alone cannot provide desktop handoff. Automated delegation runs **Codex → DSH**. There is no built-in Gemini adapter.

### How can I ask an AI assistant to check compatibility first?

Give this prompt to an assistant that can read GitHub. The [agent reading guide](llms.txt) links to setup requirements, skill instructions and validation details.

> Read https://github.com/suzannelover/codex-DSH-bridge and check whether I can delegate tests from Codex, take over in the DSH session and return to Codex for review. Ask for missing environment details. Link to the evidence and distinguish tested configurations from anything I would need to verify. Assess only. Do not install software, change settings or dispatch a task.

## Quick start

For a read-only assessment before installation, use `python -B -X utf8 setup_relay.py preflight --json`. After installation, use `python -B -X utf8 setup_relay.py doctor --json`. See the [setup guide](AGENTS.md) for each result and next step.

**Upgrading from v2.3 or v2.3.1** — Finish active tasks and exit DSH. Extract into a new folder, run `python -B -X utf8 setup_relay.py install --install-deps --upgrade`, then run the check in step 3. The installer migrates the previous manifest and plugin path, preserving pairings, receipts, review checkpoints and the previous rule preference. Resolve local edits to managed files before retrying. Existing projects do not need to pair again.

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
| Shared directory | `D:\codex-DSH-bridge-Shared\Demo` | Project registration in `pair.json` |

Ask either client to start the handshake.

> Use codex-DSH-bridge (agent-pair) to pair this project with its counterpart in the other client. Check the workspace roots, suggest a shared directory, and tell me which files will change. Wait for my approval before generating the pairing prompt.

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

- Earlier live validation ran on Windows with DSH Desktop `0.3.0-rc.2`. Live testing covered desktop dispatch, switching from A to B during execution, and a follow-up in the same conversation. Offline replay of that history recovered a chat-only marker. A subsequent read returned zero new events and retained the brief. The package also includes 53 offline tests for setup diagnostics, installation, rollback, desktop delivery, worker arguments and incremental sync. The reader depends on the DSH v4 log format and Python `zstandard`. Retest after client upgrades.
- **Gemini / Google Antigravity** has no built-in adapter. [Antigravity CLI](https://antigravity.google/docs/cli/headless/) can resume a conversation by ID. You can reuse the task record template manually. Automated Codex–Gemini or Gemini–DSH workflows require client-specific project mapping, dispatch, session recovery, permission handling and progress tracking. Renaming an agent will not enable these features.

## Permissions and privacy

- Agree on the scope of pairing, dispatch and subsequent conversation access. Before dispatch, identify the model and account, possible costs, allowed paths, follow-up access and acceptance criteria. Switching clients does not expand approval.
- Submit once per approved launch. Check status before acting on a timeout. Verify artifacts independently of exit codes or completion messages.
- Restrict the shared and plugin directories to trusted users. Keep credentials, approval text, private conversations, local handoff summaries and real project data out of public repositories.

## License

This repository does not include an explicit open-source license. Use, modification and redistribution are subject to permission from the repository owner.
