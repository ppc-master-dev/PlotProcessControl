@echo off
rem Structural class diagrams (inheritance, composition, aggregation) per subsystem via pyreverse.
rem Windows counterpart of generate_uml.sh - see there for what each option does and why.
rem Signal/slot connections are runtime wiring (.connect() calls), not structure, and do not
rem appear in these diagrams.
rem
rem Requires: pyreverse (ships with pylint) and Graphviz dot on PATH.
rem Usage:    set PYREVERSE=C:\path\to\pyreverse.exe
rem           scripts\generate_uml.bat   (callable from any directory)
rem           PYREVERSE defaults to pyreverse on PATH.
rem Output:   docs\uml\ (created if missing)
setlocal
if not defined PYREVERSE set "PYREVERSE=pyreverse"

rem pushd also switches the drive and, with popd, restores the caller's directory.
pushd "%~dp0.." || exit /b 1
set "OUT=%CD%\docs\uml"
if not exist "%OUT%" mkdir "%OUT%" || goto :fail

for %%s in (managers connectors processors ui) do (
    "%PYREVERSE%" -o dot -f ALL -k -p %%s -d "%OUT%" ppc\%%s || goto :fail
    "%PYREVERSE%" -o dot -f ALL    -p %%s_detail -d "%OUT%" ppc\%%s || goto :fail
)

for %%f in ("%OUT%\classes_*.dot") do (
    dot -Tsvg "%%f" -o "%%~dpnf.svg" || goto :fail
    dot -Tpng "%%f" -o "%%~dpnf.png" || goto :fail
)

rem pyreverse always writes a package diagram as well; not used.
del /q "%OUT%\packages_*.dot" 2>nul
popd
exit /b 0

:fail
popd
exit /b 1
