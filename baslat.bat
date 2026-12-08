@echo off
title Sistem ve Ag Saglik Izleme Araci
echo Gerekli kutuphaneler kontrol ediliyor...
pip install -r requirements.txt >nul 2>&1
echo Izleme araci baslatiliyor... (Kisayol: Ctrl + Alt + M)
python monitor.py
pause