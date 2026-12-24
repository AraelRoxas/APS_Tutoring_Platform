@echo off
cd /d "%~dp0"

title APS Tutoring Platform

".venv\Scripts\python.exe" -m streamlit run app.py

pause