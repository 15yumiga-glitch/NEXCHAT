Option Explicit

Dim fso, shell, baseDir, localAppData, programFiles, candidates, pathEntry, item, pythonw, rc, launcher
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
launcher = fso.BuildPath(baseDir, "app_launcher.py")
localAppData = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
programFiles = shell.ExpandEnvironmentStrings("%ProgramFiles%")

pythonw = ""
candidates = Array( _
    fso.BuildPath(baseDir, ".venv\Scripts\pythonw.exe"), _
    fso.BuildPath(localAppData, "Programs\Python\Python312\pythonw.exe"), _
    fso.BuildPath(localAppData, "Programs\Python\Python311\pythonw.exe"), _
    fso.BuildPath(programFiles, "Python312\pythonw.exe"), _
    "C:\Python312\pythonw.exe", _
    "C:\Python311\pythonw.exe" _
)

For Each item In candidates
    If fso.FileExists(item) Then
        rc = shell.Run("""" & item & """ -c ""import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)""", 0, True)
        If rc = 0 Then
            pythonw = item
            Exit For
        End If
    End If
Next

If pythonw = "" Then
    For Each pathEntry In Split(shell.ExpandEnvironmentStrings("%PATH%"), ";")
        pathEntry = Replace(pathEntry, """", "")
        If Len(pathEntry) > 0 Then
            item = fso.BuildPath(pathEntry, "pythonw.exe")
            If fso.FileExists(item) Then
                rc = shell.Run("""" & item & """ -c ""import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)""", 0, True)
                If rc = 0 Then
                    pythonw = item
                    Exit For
                End If
            End If
        End If
    Next
End If

If pythonw = "" Then
    MsgBox "NEX DIVE를 실행하려면 Python 3.11 이상이 필요해." & vbCrLf & _
           "Python을 설치한 뒤 다시 실행해 줘.", vbExclamation, "NEX DIVE"
    WScript.Quit 1
End If

shell.CurrentDirectory = baseDir
shell.Run """" & pythonw & """ """ & launcher & """", 0, False
