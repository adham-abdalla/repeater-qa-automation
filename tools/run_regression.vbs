' run_regression.vbs - Windows launcher for the regression suite.
' Double-click it (or run: cscript //nologo tools\run_regression.vbs) to build the DLL,
' run the C and Python tests, and write a timestamped result file in build\.
Option Explicit
Dim shell, fso, root, stamp, logFile, rc
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
shell.CurrentDirectory = root
If Not fso.FolderExists("build") Then fso.CreateFolder("build")

stamp = Year(Now) & Right("0" & Month(Now), 2) & Right("0" & Day(Now), 2) & "-" & Right("0" & Hour(Now), 2) & Right("0" & Minute(Now), 2)
logFile = "build\regression-" & stamp & ".txt"

rc = Run("gcc -std=c11 -O2 -Wall -Wextra -shared -o build\repeater.dll src\repeater.c")
If rc = 0 Then rc = Run("gcc -std=c11 -O2 -Wall -Wextra -Isrc -o build\test_repeater.exe tests\test_repeater.c src\repeater.c")
If rc = 0 Then rc = Run("build\test_repeater.exe")
If rc = 0 Then rc = Run("python -m pytest -q --junitxml=build\results.xml")
If rc = 0 Then rc = Run("python tools\traceability.py build\results.xml docs\TRACEABILITY.md")

If rc = 0 Then
  WScript.Echo "PASSED - details in " & logFile
Else
  WScript.Echo "FAILED (exit code " & rc & ") - see " & logFile
End If
WScript.Quit rc

Function Run(cmd)
  ' Runs a command through cmd.exe, appending its output to the log file.
  Run = shell.Run("cmd /c " & cmd & " >> """ & logFile & """ 2>&1", 0, True)
End Function
