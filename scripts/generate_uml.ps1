# Structural class diagrams (inheritance, composition, aggregation) per subsystem via pyreverse.
# Windows counterpart of generate_uml.sh - see there for what each option does and why.
# Signal/slot connections are runtime wiring (.connect() calls), not structure, and do not
# appear in these diagrams.
#
# Requires: pyreverse (ships with pylint, e.g. via "python startup.py --dev") and Graphviz dot
#           on PATH.
# Usage:    powershell -ExecutionPolicy Bypass -File scripts\generate_uml.ps1
#           pyreverse is taken from $env:PYREVERSE if set, else from the project's .venv,
#           else from PATH.
# Output:   docs\uml\ (created if missing)

$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path $PSScriptRoot -Parent
$Out        = Join-Path $ProjectDir "docs\uml"
$VenvTool   = Join-Path $ProjectDir ".venv\Scripts\pyreverse.exe"
$Pyreverse  = if ($env:PYREVERSE) { $env:PYREVERSE }
              elseif (Test-Path $VenvTool) { $VenvTool }
              else { "pyreverse" }

# Native tools don't throw on failure; $ErrorActionPreference only covers cmdlets.
function Invoke-Checked {
    & $args[0] $args[1..($args.Count - 1)]
    if ($LASTEXITCODE -ne 0) { throw "$($args[0]) failed with exit code $LASTEXITCODE" }
}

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
        Invoke-Checked dot -Tsvg $f.FullName -o "$base.svg"
        Invoke-Checked dot -Tpng $f.FullName -o "$base.png"
    }

    # pyreverse always writes a package diagram as well; not used.
    Remove-Item -Path (Join-Path $Out "packages_*.dot") -ErrorAction SilentlyContinue
}
finally {
    Pop-Location
}
