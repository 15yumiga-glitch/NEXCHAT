Option Explicit
Dim fso, shell, baseDir, desktop, shortcut, link
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
desktop = shell.SpecialFolders("Desktop")
shortcut = fso.BuildPath(desktop, "NEX DIVE.lnk")
Set link = shell.CreateShortcut(shortcut)
link.TargetPath = fso.BuildPath(baseDir, "NEX DIVE.vbs")
link.WorkingDirectory = baseDir
link.Description = "NEX DIVE 독립형 로컬 AI 실행"
link.Save
MsgBox "바탕화면에 NEX DIVE 바로가기를 만들었어.", vbInformation, "NEX DIVE"
