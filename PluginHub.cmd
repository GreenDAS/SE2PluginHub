@echo off
rem Double-click to open the SE2 Plugin Hub (PluginHub.pyw next to this file).
rem It needs Python 3 from https://www.python.org/downloads/ (tkinter is included).
rem Tries the "py" launcher first, then pythonw on the PATH. pyw/pythonw run without a console window.
where pyw >nul 2>nul && (start "" pyw "%~dp0PluginHub.pyw" & exit /b 0)
where pythonw >nul 2>nul && (start "" pythonw "%~dp0PluginHub.pyw" & exit /b 0)
echo Python 3 was not found.
echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then try again.
pause
