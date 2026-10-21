# Structural class diagrams (inheritance, composition, aggregation) per subsystem via pyreverse.
# Windows counterpart of generate_uml.sh - see there for what each option does and why.
# Signal/slot connections are runtime wiring (.connect() calls), not structure, and do not
# appear in these diagrams.
#
# Requires: pyreverse (ships with pylint, e.g. via "python startup.py --dev") and Graphviz dot.
# Usage:    powershell -ExecutionPolicy Bypass -File scripts\generate_uml.ps1
#           pyreverse is taken from $env:PYREVERSE if set, else from the project's .venv,
#           else from PATH.
#           dot is taken from $env:DOT if set, else from PATH, else from the usual Graphviz
#           install locations (see Find-Dot) - winget and per-user installs do not add it to PATH.
# Output:   docs\uml\ (created if missing)

$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path $PSScriptRoot -Parent
$Out        = Join-Path $ProjectDir "docs\uml"
$VenvTool   = Join-Path $ProjectDir ".venv\Scripts\pyreverse.exe"
$Pyreverse  = if ($env:PYREVERSE) { $env:PYREVERSE }
              elseif (Test-Path $VenvTool) { $VenvTool }
              else { "pyreverse" }

# Graphviz installers often leave PATH alone, so a plain "dot" fails on a machine that has it.
# Order: $env:DOT, PATH, well-known install folders (newest version wins), the Uninstall
# registry entry. Returns $null if nothing is found.
function Find-Dot {
    if ($env:DOT) { return $env:DOT }

    $onPath = Get-Command dot -CommandType Application -ErrorAction SilentlyContinue |
              Select-Object -First 1
    if ($onPath) { return $onPath.Source }

    $patterns = @(
        "$env:ProgramFiles\Graphviz*\bin\dot.exe"
        "${env:ProgramFiles(x86)}\Graphviz*\bin\dot.exe"
        "$env:LOCALAPPDATA\Programs\Graphviz*\bin\dot.exe"
        "$env:LOCALAPPDATA\Microsoft\WinGet\Links\dot.exe"
        "$env:USERPROFILE\scoop\apps\graphviz\current\bin\dot.exe"
        "$env:ChocolateyInstall\bin\dot.exe"
    )
    # An unset variable leaves a pattern starting with "\" - skip those.
    $hit = $patterns | Where-Object { $_ -notmatch '^\\' } |
           ForEach-Object { Get-ChildItem -Path $_ -ErrorAction SilentlyContinue } |
           Sort-Object FullName -Descending | Select-Object -First 1
    if ($hit) { return $hit.FullName }

    # Custom install folder: ask the installer's own registry entry. The NSIS installer used by
    # winget leaves InstallLocation empty, but DisplayIcon points at <install dir>\Uninstall.exe.
    $uninstall = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*",
                 "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*",
                 "HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*"
    foreach ($entry in Get-ItemProperty -Path $uninstall -ErrorAction SilentlyContinue) {
        if ($entry.DisplayName -notlike "Graphviz*") { continue }
        $dir = if ($entry.InstallLocation) { $entry.InstallLocation }
               elseif ($entry.DisplayIcon) { Split-Path ($entry.DisplayIcon -replace ',\d+$', '') -Parent }
        if (-not $dir) { continue }
        $candidate = Join-Path $dir "bin\dot.exe"
        if (Test-Path $candidate) { return $candidate }
    }
    return $null
}

$Dot = Find-Dot
if (-not $Dot) { $Dot = "dot" }  # not found: Invoke-Checked reports it inside the try block

# Native tools don't throw on failure; $ErrorActionPreference only covers cmdlets.
function Invoke-Checked {
    if (-not (Get-Command $args[0] -ErrorAction SilentlyContinue)) {
        throw "$($args[0]) not found - see 'Requires' at the top of this script"
    }
    & $args[0] $args[1..($args.Count - 1)]
    if ($LASTEXITCODE -ne 0) { throw "$($args[0]) failed with exit code $LASTEXITCODE" }
}

# Started via "Run with PowerShell" the window closes on exit; keep it open so the result
# stays readable.
function Wait-AnyKey {
    Write-Host "Press any key to close..."
    # ReadKey is not available in every host (e.g. ISE); fall back to Enter.
    try   { $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown") | Out-Null }
    catch { Read-Host | Out-Null }
}

$Failed = $false
New-Item -ItemType Directory -Force -Path $Out | Out-Null
# Push/Pop instead of Set-Location: the caller's session keeps its working directory.
Push-Location $ProjectDir
try {
    foreach ($sub in "managers", "connectors", "processors", "ui") {
        Invoke-Checked $Pyreverse -o dot -f ALL -k -p $sub -d $Out "ppc\$sub"
        Invoke-Checked $Pyreverse -o dot -f ALL -p "${sub}_detail" -d $Out "ppc\$sub"
    }

    foreach ($f in Get-ChildItem -Path $Out -Filter "classes_*.dot") {
        $base = Join-Path $f.DirectoryName $f.BaseName
        Invoke-Checked $Dot -Tsvg $f.FullName -o "$base.svg"
        Invoke-Checked $Dot -Tpng $f.FullName -o "$base.png"
    }

    # pyreverse always writes a package diagram as well; not used.
    Remove-Item -Path (Join-Path $Out "packages_*.dot") -ErrorAction SilentlyContinue

    Write-Host "Diagrams written to $Out" -ForegroundColor Green
}
catch {
    $Failed = $true
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
}
finally {
    Pop-Location
    Wait-AnyKey
}

if ($Failed) { exit 1 }
