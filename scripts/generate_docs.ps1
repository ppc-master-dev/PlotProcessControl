# Clears and regenerates Doxygen documentation into docs\Doxygen\html.

$ProjectDir = Split-Path $PSScriptRoot -Parent

Remove-Item -Recurse -Force "$ProjectDir\docs\Doxygen\html" -ErrorAction SilentlyContinue
Set-Location $ProjectDir
doxygen Doxyfile
