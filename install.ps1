<#
.SYNOPSIS
Windows PowerShell installer for Docware skills, L1 multi-entrypoint bridges, and fail-closed L2/L3 Git/CI gates.

.EXAMPLE
.\install.ps1
.\install.ps1 -Agent "agy,claude,codex,trae-cn,codebuddy,qoder"
.\install.ps1 -Project "C:\workspace\my-app" -Agent "agy,claude,codex,cursor,copilot" -Lang zh
.\install.ps1 -Project "C:\workspace\my-app" -Agent "agy,claude,codex" -Lang zh -InstallGates
.\install.ps1 -Uninstall
#>

[CmdletBinding()]
param(
    [string]$Agent = "",
    [switch]$All,
    [string]$Skill = "",
    [string]$Project = "",
    [string]$BlueprintRoot = "",
    [string]$HomeDir = "",
    [switch]$NoPathProbe,
    [switch]$Copy,
    [switch]$Symlink,
    [switch]$Uninstall,
    [switch]$List,
    [switch]$Status,
    [switch]$DryRun,
    [switch]$NoAgentsMd,
    [switch]$InstallGates,
    [switch]$RunGates,
    [switch]$Force,
    [switch]$Json,
    [ValidateSet("en", "zh")]
    [string]$Lang = "en"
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
if ($Agent)         { $ArgsList += @("--agent", $Agent) }
if ($All)           { $ArgsList += "--all" }
if ($Skill)         { $ArgsList += @("--skill", $Skill) }
if ($Project)       { $ArgsList += @("--project", $Project) }
if ($BlueprintRoot) { $ArgsList += @("--blueprint-root", $BlueprintRoot) }
if ($HomeDir)       { $ArgsList += @("--home", $HomeDir) }
if ($NoPathProbe)   { $ArgsList += "--no-path-probe" }
if ($Copy)          { $ArgsList += "--copy" }
if ($Symlink)       { $ArgsList += "--symlink" }
if ($Uninstall)     { $ArgsList += "--uninstall" }
if ($List)          { $ArgsList += "--list" }
if ($Status)        { $ArgsList += "--status" }
if ($DryRun)        { $ArgsList += "--dry-run" }
if ($NoAgentsMd)    { $ArgsList += "--no-agents-md" }
if ($InstallGates)  { $ArgsList += "--install-gates" }
if ($RunGates)      { $ArgsList += "--run-gates" }
if ($Force)         { $ArgsList += "--force" }
if ($Json)          { $ArgsList += "--json" }
if ($Project)       { $ArgsList += @("--lang", $Lang) }

& $PythonCmd @ArgsList
exit $LASTEXITCODE
