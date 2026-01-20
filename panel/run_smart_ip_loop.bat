@echo off
echo Loading environment variables from vmos.env...
for /f "tokens=1,2 delims==" %%a in (vmos.env) do (
    set %%a=%%b
)

echo Starting smart IP loop test...
python test_smart_ip_loop.py
