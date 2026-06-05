# Compiles all .ts files in translations/ to .qm files.

$ProjectDir = Split-Path $PSScriptRoot -Parent
$lrelease   = "$ProjectDir\.qtcreator\Python_3_12_3venv\Scripts\pyside6-lrelease.exe"

Set-Location $ProjectDir
foreach ($ts in Get-ChildItem "translations\*.ts") {
    & $lrelease $ts.FullName
}
