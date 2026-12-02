Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "C:\Users\Hoang\dev\student-ai-workbench"

' Chay Streamlit ngam (tham so 0 = an cua so den CMD)
WshShell.Run "cmd /c .venv\Scripts\streamlit.exe run app.py --server.port 8501 --server.headless true", 0, False

' Doi 3 giay cho server khoi dong roi mo nhu App doc lap (doi msedge thanh chrome/brave neu thich)
WScript.Sleep 3000
WshShell.Run "msedge --app=http://localhost:8501", 1, False