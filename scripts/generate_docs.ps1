# Clears and regenerates Doxygen documentation.

$ProjectDir = Split-Path $PSScriptRoot -Parent
$DoxyDir    = "$ProjectDir\docs\Doxygen"

Remove-Item -Recurse -Force "$DoxyDir\html", "$DoxyDir\latex" -ErrorAction SilentlyContinue
Set-Location $DoxyDir
doxygen Doxyfile
