[CmdletBinding()]
param(
    [string]$VaultPath = "",
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

if (-not (Test-Path (Join-Path $ProjectRoot "pyproject.toml"))) {
    throw "Could not identify repository root from $PSScriptRoot"
}

Push-Location $ProjectRoot
try {
    $Arguments = @("scripts/bootstrap.py")
    if ($VaultPath) { $Arguments += @("--vault-path", $VaultPath) }
    if ($CheckOnly) { $Arguments += "--check-only" }
    & python @Arguments
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}
