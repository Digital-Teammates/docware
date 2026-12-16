<#
.SYNOPSIS
Windows PowerShell installer for Docware skills, unified `docware` CLI, Cross-Agent Memory Takeover bridges, and L2/L3 gates.

.EXAMPLE
.\install.ps1
.\install.ps1 "C:\workspace\my-app"
.\install.ps1 "C:\workspace\my-app" -Init
.\install.ps1 "C:\workspace\my-app" -Init -InstallGates
.\install.ps1 -Uninstall
#>

[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$ProjectPath = "",
    [string]$Agent = "",
    [switch]$All,
    [string]$Skill = "",
    [string]$Project = "",
    [switch]$Init,
    [string]$BlueprintRoot = "",
    [string]$HomeDir = "",
    [switch]$NoPathProbe,
    [switch]$NoCli,
    [switch]$Copy,
    [switch]$Symlink,
    [switch]$Uninstall,
    [switch]$List,
    [switch]$Status,
    [switch]$DryRun,
    [switch]$NoAgentsMd,
    [switch]$NoMemory,
    [switch]$SyncHostMemory,
    [switch]$NoSyncHostMemory,
    [switch]$InstallGates,
    [switch]$RunGates,
    [switch]$Force,
    [switch]$Json,
    [ValidateSet("", "en", "zh")]
    [string]$Lang = ""
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$InstallerPy = Join-Path $ScriptDir "scripts\install_skills.py"

$PythonCmd = $null
foreach ($Candidate in @("python3", "python", "py")) {
    if (Get-Command $Candidate -ErrorAction SilentlyContinue) {
        $PythonCmd = $Candidate
        break
    }
}

if (-not $PythonCmd) {
    Write-Error "Python 3 is required to run install.ps1."
    exit 1
}

$ArgsList = @($InstallerPy)
if ($ProjectPath)      { $ArgsList += $ProjectPath }
if ($Agent)            { $ArgsList += @("--agent", $Agent) }
if ($All)              { $ArgsList += "--all" }
if ($Skill)            { $ArgsList += @("--skill", $Skill) }
if ($Project)          { $ArgsList += @("--project", $Project) }
if ($Init)             { $ArgsList += "--init" }
if ($BlueprintRoot)    { $ArgsList += @("--blueprint-root", $BlueprintRoot) }
if ($HomeDir)          { $ArgsList += @("--home", $HomeDir) }
if ($NoPathProbe)      { $ArgsList += "--no-path-probe" }
if ($NoCli)            { $ArgsList += "--no-cli" }
if ($Copy)             { $ArgsList += "--copy" }
if ($Symlink)          { $ArgsList += "--symlink" }
if ($Uninstall)        { $ArgsList += "--uninstall" }
if ($List)             { $ArgsList += "--list" }
if ($Status)           { $ArgsList += "--status" }
if ($DryRun)           { $ArgsList += "--dry-run" }
if ($NoAgentsMd)       { $ArgsList += "--no-agents-md" }
if ($NoMemory)         { $ArgsList += "--no-memory" }
if ($SyncHostMemory)   { $ArgsList += "--sync-host-memory" }
if ($NoSyncHostMemory) { $ArgsList += "--no-sync-host-memory" }
if ($InstallGates)     { $ArgsList += "--install-gates" }
if ($RunGates)         { $ArgsList += "--run-gates" }
if ($Force)            { $ArgsList += "--force" }
if ($Json)             { $ArgsList += "--json" }
if ($Lang)             { $ArgsList += @("--lang", $Lang) }

& $PythonCmd @ArgsList
exit $LASTEXITCODE
