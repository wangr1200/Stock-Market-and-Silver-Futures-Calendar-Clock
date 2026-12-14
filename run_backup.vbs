Option Explicit
' Hidden launcher for rili backup: starts the bat in a console window of style 0 (hidden).
' The bat still redirects stdout/stderr to backup.log; no black window appears.
Dim ws
Set ws = CreateObject("WScript.Shell")
ws.CurrentDirectory = "D:\rili"
ws.Run "cmd /c ""D:\rili\run_backup.bat""", 0, False
