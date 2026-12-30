param(
    [Parameter(Mandatory = $true)][string]$PromptPath,
    [Parameter(Mandatory = $true)][string]$Workspace,
    [ValidateSet('workspace-write', 'danger-full-access')][string]$PermissionMode = 'workspace-write'
)
$ErrorActionPreference = 'Stop'
try {
    $actualWorkspace = (Resolve-Path -LiteralPath $Workspace).Path
    if ((Get-Location).Path -ne $actualWorkspace) { throw 'Worker cwd mismatch' }
    $dshCommand = Get-Command dsh -CommandType Application,ExternalScript -ErrorAction Stop | Select-Object -First 1
    $workerPrompt = [System.IO.File]::ReadAllText($PromptPath, [System.Text.Encoding]::UTF8)
    # This script runs in a fresh child process. No parent/profile configuration is changed.
    # Explicit safe default also prevents ambient permission environment from escalating a run.
    $env:DSH_PERMISSION_MODE = $PermissionMode
    & $dshCommand.Source --profile headless $workerPrompt
    if ($null -eq $LASTEXITCODE) { exit 1 }
    exit $LASTEXITCODE
} catch {
    # Intentionally do not print exception details or model output.
    exit 1
}
