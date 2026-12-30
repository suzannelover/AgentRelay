# AgentRelay

**Project-scoped collaboration and resumable handoffs between Codex and DeepSeek Harness (DSH).**

[简体中文](README.md)

AgentRelay is a lightweight local collaboration protocol and skill workflow. It pairs separate workspaces for the same logical project, dispatches approved work using DSH's native headless CLI, and preserves progress in durable task records. It is not a model provider, persistent RPC/MCP server, or chat synchronization service.

## Core design

| Mechanism | Behavior |
| --- | --- |
| Either side initiates pairing | Codex or DSH can initiate the initial handshake. Each project pair has its own shared directory. |
| Switchable task leadership | Codex leads by default. The user can let DSH take over independently and hand leadership back to Codex later. |
| One-way automatic invocation | Codex → DSH headless CLI only. DSH does not invoke or launch Codex through this mechanism. |
| Durable handoff | The DSH project maintains task records with authorization, goals, progress, evidence, blockers and next steps. No shared chat memory is required. |
| Authorization boundaries | Pairing alone does not authorize work or model calls. A task approval carries across agents within its scope; new scope, cost or runtime permissions require separate approval. |

Switching leadership is user-triggered, not automatic failover. The goal is to reduce repeated exploration, manual relay and maintenance overhead, not to guarantee quota savings on every task.

## Prerequisite: create matching projects in both clients

Create or open the same logical project in both clients, with separate actual workspaces. Names need not match; names alone do not prove pairing. Each pair requires an independent shared directory outside both workspaces, not reused by another pair.

On first use, whichever agent initiates must ask the user to specify a communication directory and may recommend a suitable path. For example:

| Purpose | Example path |
| --- | --- |
| Codex workspace | `D:\Projects\Codex-Demo` |
| DSH workspace | `D:\Projects\DSH-Demo` |
| Recommended shared directory | `D:\AgentRelay-Shared\Demo` |

These are examples, not mandatory paths. Verify that the shared directory is neither identical to, inside, nor a parent of either workspace, is accessible from both sides, and is not assigned to another pair. Create or reuse it only after the user approves the location and planned changes. Do not overwrite unrelated existing contents. The receiving agent verifies the same address rather than selecting another directory.

**Codex starts an independent DSH headless process, not an interactive session in the DSH client.** This does not create a visible project or chat, or automatically refresh an existing conversation. Outputs and task records remain on the filesystem. Create the corresponding DSH project in advance for manual continuation.

## Installation and prerequisites

The provided launcher targets Windows and PowerShell. Install and configure Codex and the DeepSeek Harness CLI, including the DSH headless profile, separately. Both agents need access to the shared directory. No additional HTTP/MCP server is required.

1. Clone this repository or download and extract its ZIP.

```powershell
git clone https://github.com/suzannelover/AgentRelay.git
Set-Location AgentRelay
```

2. Copy `agent-pair/` into the Codex user skills directory. The internal skill name and record paths remain unchanged for compatibility. Check and back up an existing installation rather than overwriting it.

```powershell
$src = (Resolve-Path -LiteralPath ".\agent-pair").Path
$dst = Join-Path $env:USERPROFILE ".codex\skills\agent-pair"
if (Test-Path -LiteralPath $dst) { throw "Already installed: $dst" }
New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent) | Out-Null
Copy-Item -LiteralPath $src -Destination $dst -Recurse
```

3. Use the same `SKILL.md` on the DSH side. If your DSH version supports user skills, check its actual skills directory before copying the same skill. If the skill is unavailable, the onboarding prompt can guide project registration. Reopen the corresponding project sessions. In Codex, invoke `$agent-pair`; in DSH, request pairing in natural language.
4. Check `Get-Command dsh` and `dsh --profile headless --help`. These checks establish command availability, not a successful model invocation. Separately authorize a minimal task for live execution validation.

## Quick start

### 1. Either agent can initiate the handshake

In either project's session, ask:

> Use AgentRelay (agent-pair) to pair this project with the corresponding project in the other agent. Identify this workspace, propose an independent shared directory and the files to update, then generate the peer onboarding prompt after my approval.

The initiating agent checks paths and roles, asks the user to specify a shared directory (and may recommend one), obtains approval, creates `pair.json` with the unique pair ID, workspaces, initiator and pending state, and provides a prompt for the other agent. Paste it into the intended peer project's session. The receiving agent checks the pair ID and paths, registers its `AGENTS.md` entry, records its actual workspace and confirms the shared registration. Return to the initiating agent and say the peer has joined; it reads back the confirmation and registers its own `AGENTS.md`.

Either side can initiate; the initiator does not determine the leader. Codex is the default leader. Reuse an already verified pairing when the paths match. The file handshake does not prove a live connection or authorize a model invocation.

### 2. Codex leads and dispatches approved work

Codex scopes the task, inputs, write locations, model/account label, costs, risks and acceptance criteria. After explicit approval, it starts DSH from the registered workspace using the native headless CLI. DSH uses the same approved task scope.

```powershell
# Replace example paths with the real approved locations.
Set-Location -LiteralPath "C:\Projects\DSH-Demo"
& "$env:USERPROFILE\.codex\skills\agent-pair\scripts\launch-worker.ps1" `
  -PromptPath "C:\Projects\Codex-Demo\handoff\task-001.md" `
  -Workspace "C:\Projects\DSH-Demo" `
  -PermissionMode workspace-write
```

The launcher checks the working directory, reads the UTF-8 prompt and calls `dsh --profile headless`. Each run is an independent process, with `workspace-write` as the default. Do not automatically elevate permissions or launch a task twice under the same approval.

### 3. Record progress and evidence

DSH maintains a durable record in its workspace at `agent-pair/tasks/<task-id>.md`. See the [task record template](examples/task-record.md). The record captures authorization, scope, progress, evidence, blockers and next steps. Update it at milestones and before exit. Codex reads the record and independently verifies artifacts in proportion to task risk. An exit code is not acceptance.

### 4. DSH takes the lead; Codex resumes later

If Codex runs out of quota:

1. Confirm the previous headless worker has stopped; avoid duplicate concurrent edits.
2. Open the already paired DSH client project and ask it to resume task-001 from the task record. It continues within the original authorization. The user may also explicitly authorize new work and let DSH lead independently.
3. DSH updates the record with new progress, artifacts, evidence, blockers and next steps.
4. When Codex becomes available, ask it in the corresponding Codex project to read the task-001 record, verify the latest artifacts and resume leadership.

DSH never launches Codex in reverse or automatically updates its chat. For new work, leave a discoverable task record in the DSH workspace before handoff. Changing leadership does not expand authorization.

## Permission and failure boundaries

Headless permission prompts are not automatically forwarded to either interactive client. If blocked, record the operation, path, reason and checkpoint; ask the user to decide which interactive session should reattempt it and handle the runtime approval. Do not bypass permission checks. Keep source artifacts in their own workspaces, do not write into the other workspace without authorization, and do not put credentials in shared records. Confirm the previous process has stopped and verify artifacts before resuming, because records can become stale.

AgentRelay is not a security sandbox, automatic process monitor, real-time bidirectional chat or shared model-quota system.

## Repository layout

- `agent-pair/`: AgentRelay's active skill and Windows launcher.
- examples/: generic task record template.

Historical protocol material in this repository is not required for the daily AgentRelay workflow; do not install or run it for new pairings.

## Validation and limits

- The Windows launcher has been verified with an isolated mock DSH command for cwd, arguments and default permissions.
- Two-sided handshake initiation and user-triggered leadership handoff are workflow conventions; this is not evidence that both directions have completed live end-to-end tests on this release.
- No claim of universal Codex/DSH version compatibility or security audit. Revalidate with a minimal explicitly approved task after CLI upgrades.
- No actual business records, media, models, account credentials or business authorizations are included.

## License

The repository is publicly viewable and downloadable, but currently has no explicit open-source license. Rights to use, modify or redistribute the code depend on the repository owner's permission.
