Set fso = CreateObject("Scripting.FileSystemObject")
Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = fso.GetParentFolderName(WScript.ScriptFullName)

isRunning = WshShell.Run("cmd /c netstat -ano | findstr :8501 | findstr LISTENING", 0, True)
If isRunning <> 0 Then
    WshShell.Run "cmd /c .venv\Scripts\streamlit.exe run app.py --server.port 8501 --server.headless true", 0, False
    WScript.Sleep 3000
End If

bravePath = "C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
chromePath = "C:\Program Files\Google\Chrome\Application\chrome.exe"
If fso.FileExists(bravePath) Then
    WshShell.Run """" & bravePath & """ --app=http://localhost:8501", 1, False
ElseIf fso.FileExists(chromePath) Then
    WshShell.Run """" & chromePath & """ --app=http://localhost:8501", 1, False
Else
    WshShell.Run "msedge --app=http://localhost:8501", 1, False
End If