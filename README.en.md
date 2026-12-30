# AgentRelay

[简体中文](README.md) · [Quick start](#quick-start) · [Task record template](examples/task-record.md) · [Skill](agent-pair/SKILL.md)

**Delegate from Codex, take over in DeepSeek Harness (DSH), and bring the latest decisions back to Codex.**

Suppose Codex hands a test to DSH. Halfway through, you cancel plan A in DSH, switch to plan B, and ask for one more check. The next morning you tell Codex to pick up where you left off. AgentRelay helps Codex recover that change of direction before it resumes work.

> [!IMPORTANT]
> **This repository ships the v2 base workflow.** You can pair projects, dispatch work through the headless DSH CLI, and resume from task records. The **full v2.3 workflow** described below has been tested locally. The desktop plugin, `desktop.py` and `handoff.py` are not included in this repository. Installing the public skill alone does not enable desktop takeover or incremental conversation sync.

## Which workflow is available?

| Capability | v2 in this repository | Full v2.3 local build |
| --- | --- | --- |
| Start pairing from Codex or DSH | Yes | Yes, reuses v2 registration |
| Approved dispatch from Codex to DSH | Separate headless process | Desktop project by default, headless path retained |
| Find a task in DSH | Locate its record by task ID | Open `Codex · <task-id>` in the project sidebar |
| Change direction | Resume from the record after the worker stops | Steer a running turn or continue in the same conversation |
| Return to Codex | Read the record and verify artifacts | Also review new messages, execution state, and the previous handoff brief |
| Automatic calls from DSH to Codex | No | No |

The project is called **AgentRelay**. Invoke the skill as `$agent-pair`. You decide which client leads each phase. Automated dispatch currently runs in one direction, **Codex → DSH**.

## Quick start

These steps apply to **v2 in this repository**. Start with Windows, PowerShell, Codex, and the DSH CLI with a working `headless` profile. Check authentication for that profile separately, even if you are signed in to the desktop app. Model calls may consume account credits.

### 1. Install the skill

```powershell
git clone https://github.com/suzannelover/AgentRelay.git
Set-Location AgentRelay
$src = (Resolve-Path -LiteralPath '.\agent-pair').Path
$dst = Join-Path $HOME '.codex\skills\agent-pair'
if (Test-Path -LiteralPath $dst) { throw "Already installed: $dst" }
New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent) | Out-Null
Copy-Item -LiteralPath $src -Destination $dst -Recurse
Get-Command dsh
```

Compare and back up an existing installation before replacing it. If your DSH version supports user skills, copy the same directory into its configured skills location. Otherwise, use the pairing prompt in step 2 to register the project. Reopen the project sessions. Finding the `dsh` executable only confirms command discovery. Use a separately approved task with synthetic inputs for a first live test.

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

Give Codex the inputs, scope and acceptance criteria.

> Delegate demo-check to DSH. Read only samples/demo.csv in the DSH workspace. Count the data rows, write the result to results/count.txt, and track progress in agent-pair/tasks/demo-check.md. Leave the input unchanged. Explain the account, cost, permissions and verification plan. Wait for my approval before starting.

After approval, Codex runs the [PowerShell launcher](agent-pair/scripts/launch-worker.ps1) from the registered DSH root. The default is `workspace-write`. DSH runs in a separate process and records the goal, approved scope, progress, evidence, blockers and next steps in `agent-pair/tasks/<task-id>.md`. Start with the [task record template](examples/task-record.md).

### 4. Switch clients

- **In DSH**, first confirm that the headless worker has stopped. Ask “Resume demo-check from its task record. Preserve completed results and append new decisions and progress to the same record.”
- **Back in Codex**, ask “Continue demo-check. Read the latest record, independently check the input row count and output file, then tell me what remains.”

The base workflow relies on files. Add decisions made only in chat to the record before switching. Headless permission prompts do not automatically appear in the desktop app. If blocked, record the stopping point and check the worker state before resuming.

## How takeover works in the full v2.3 build

The local v2.2 build added desktop conversations. Local v2.3 adds on-demand incremental sync for the same conversation.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Codex
    participant D as DSH desktop project
    participant R as Local history and task record
    U->>C: Approve dispatch and follow-up scope
    C->>D: Create a task conversation in the paired project
    U->>D: Cancel A in flight and switch to B
    D->>R: Save messages, progress and artifact paths
    U->>D: Request another check in the same conversation
    D->>R: Update history and task record
    U->>C: Resume yesterday's test
    C->>R: Read unreviewed changes for this task
    R-->>C: New messages, status and record changes
    C->>C: Verify artifacts and save brief and cursor
    C-->>U: Report current decision, evidence and next step
```

**Desktop dispatch.** A local plugin receives approved tasks through files without opening a network port. Each new task gets a regular desktop conversation using the signed-in DeepSeek account. The plugin submits only the initial message. You continue directly in DSH. The original dispatch receipt covers only that first turn.

**On-demand sync.** When resuming, Codex checks the current project's pairing markers and silently skips unrelated work. Within the approved scope, `handoff.py read` returns the previous brief, new user text, visible replies, turn status and task record changes in pages. It does not poll in the background or send messages to DSH. Unrelated conversations, hidden reasoning and attachment bodies are excluded.

**Review before advancing.** Codex checks changes of direction and actual files, then uses `ack` to save a cumulative brief and cursor. It reads again until caught up. State lives under `.agent-pair/<pair-id>/handoff-v23/<task-id>.json` in the Codex project. Unacknowledged content remains available after interruptions. Resolve rewritten history, project mismatches or possible concurrent writes before continuing affected work.

## Validation and other agents

- The **public Windows launcher** was tested with a simulated DSH command for working directory, arguments and default permissions. Verify CLI compatibility and authentication in your own environment.
- The **full local build** was tested on Windows with DSH Desktop `0.3.0-rc.2`. Live testing covered desktop dispatch, switching from A to B during execution, and a follow-up in the same conversation. Offline replay of that history recovered a chat-only marker. A subsequent read returned zero new events and retained the brief. The same 28 automated tests passed on both installations. The reader depends on the DSH v4 log format and Python `zstandard`. Retest after client upgrades.
- **Gemini / Google Antigravity** has no built-in adapter. [Antigravity CLI](https://antigravity.google/docs/cli/headless/) can resume a conversation by ID. You can reuse the task record template manually. Automated Codex–Gemini or Gemini–DSH workflows require client-specific project mapping, dispatch, session recovery, permission handling and progress tracking. Renaming an agent will not enable these features.

## Permissions and privacy

- Agree on the scope of pairing, dispatch and subsequent conversation access. Before dispatch, identify the model and account, possible costs, allowed paths, follow-up access and acceptance criteria. Switching clients does not expand approval.
- Submit once per approved launch. Check status before acting on a timeout. Verify artifacts independently of exit codes or completion messages.
- Restrict the shared and plugin directories to trusted users. Keep credentials, approval text, private conversations, local handoff summaries and real project data out of public repositories.

## License

This repository does not include an explicit open-source license. Use, modification and redistribution are subject to permission from the repository owner.
