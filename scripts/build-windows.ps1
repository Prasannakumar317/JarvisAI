$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
if (!(Test-Path ".venv/Scripts/python.exe")) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
$python = ".venv/Scripts/python.exe"
& $python -m pip install -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m pytest -q --basetemp .pytest-tmp
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m PyInstaller --noconfirm --clean jarvis.spec
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Created dist\Jarvis\Jarvis.exe. Distribute the whole dist\Jarvis folder."
