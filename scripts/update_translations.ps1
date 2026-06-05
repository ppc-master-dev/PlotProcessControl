# Extracts translatable strings from source files and updates .ts files.

$ProjectDir = Split-Path $PSScriptRoot -Parent
$lupdate    = "$ProjectDir\.qtcreator\Python_3_12_3venv\Scripts\pyside6-lupdate.exe"
$python     = "$ProjectDir\.qtcreator\Python_3_12_3venv\Scripts\python.exe"

Set-Location $ProjectDir

$files = & $python -c @"
import tomllib
with open('pyproject.toml', 'rb') as f:
    data = tomllib.load(f)
print(' '.join(data['tool']['pyside6-project']['files']))
"@

$fileList = $files -split ' '
& $lupdate @fileList -ts translations\de.ts translations\en.ts translations\nl.ts
