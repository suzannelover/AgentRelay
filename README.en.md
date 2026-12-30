# AgentRelay

**Project-scoped, resumable handoffs between Codex and DeepSeek Harness (DSH).**

[简体中文](README.md)

AgentRelay is a local collaboration workflow and skill for two coding agents, not a model provider or a persistent RPC/MCP server. Codex leads and verifies; DSH executes explicitly approved tasks through its native headless CLI. A shared project-pair registration and a durable task record make the handoff resumable without sharing chat history.

## Important prerequisite: create the matching project in both clients

AgentRelay invokes DSH's headless CLI, not an interactive session in the DSH client. **A headless dispatch does not automatically create a project or a visible chat session in the DSH client.** Its task records, outputs and evidence reside on the local filesystem.

Before pairing, create or open the same logical project in both the Codex and DSH clients, with separate actual workspaces. Matching names alone are not a pairing. For example, a Demo project in Codex corresponds to a Demo project in DSH.

The first connection requires an explicit handshake: Codex prepares the shared pairing registration and onboarding prompt; the user pastes that prompt into the intended DSH project session; DSH verifies and records its actual workspace; both projects register the pairing entry in their own AGENTS.md; Codex verifies the confirmation. Only then may Codex dispatch a separately authorized task. Reuse the completed pairing on later tasks.

To continue manually in the DSH client, open the corresponding project created earlier and resume from the on-disk task record; do not look for an automatically created headless chat session.

## Requirements

Windows with PowerShell, working Codex and DeepSeek Harness CLI installations, configured DSH headless profile, two separate project folders and a shared folder outside them. The user must authorize task scope, resource use and changes.

## Quick start

1. Copy the `agent-pair/` folder into the Codex user skills directory as `agent-pair`. Do not overwrite an existing skill without checking it first. Reopen Codex and invoke `$agent-pair`.
2. Ask Codex to pair its current project with your DSH project. Review and approve the paths and files to be created. Copy the generated handshake prompt into the intended DSH project. Both agents register the shared `pair.json` in their project rules. Pairing is not permission to run a model.
3. Review Codex's task proposal (inputs, write scope, model/account label, cost, risks and acceptance tests). On approval it prepares a prompt and launches the worker via `agent-pair/scripts/launch-worker.ps1` from the registered DSH workspace; the default permission mode is workspace-write.
4. DSH updates a task record at `agent-pair/tasks/<task-id>.md` inside its project, with original authorization, progress, evidence, blockers and next steps. Codex independently validates the actual artifacts; an exit code is not task acceptance.
5. To resume, first confirm the previous worker has stopped. Ask DSH to continue from the same task record within the approved scope. New scope or permissions require separate approval. When Codex resumes, it reads the same record and verifies the work.

See the [Chinese README](README.md) for a sample launch command and detailed architecture, and the [task record template](examples/task-record.md).

## Repository layout

- `agent-pair/`: the active v2 skill and Windows launcher. The original skill name and on-disk protocol are preserved for compatibility.
- `examples/`: generic task record template.
- `legacy-v1/`: earlier file-protocol CLI and migration helpers, retained for reference, with isolated tests. Do not initialize a v2 project with the legacy CLI.

## Limits

AgentRelay is an orchestration contract, not a security sandbox. Pairing does not prove a live connection. Task records must be explicitly maintained and can become stale. The DSH headless runner cannot automatically forward an interactive permission prompt to Codex. Stop and escalate to the user when blocked; do not bypass permissions. No secrets, customer data or private project evidence are included. CLI changes may require a small, explicitly authorized smoke test after upgrades.

## Release validation

- Isolated mock of the Windows launcher: working directory, arguments and default permission verified.
- Legacy v1: 33 isolated tests passed with UTF-8 enabled. No live model call was made.
- This is not a claim of live compatibility with every Codex / DSH version or a security audit.
