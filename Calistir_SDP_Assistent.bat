@echo off
title SDP Assistent - LUNA Autonomous SLR Panel
cd /d "%~dp0"
echo [LUNA SDP Assistent] Bagimliliklar kontrol ediliyor...
pip install -r requirements.txt --quiet
echo [LUNA SDP Assistent] Panel baslatiliyor...
streamlit run app.py
pause
