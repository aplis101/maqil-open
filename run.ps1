# تشغيل «مقيل» محلياً ثم افتح http://127.0.0.1:8770
Set-Location $PSScriptRoot
& C:\Python314\python.exe -m uvicorn app.server:app --host 127.0.0.1 --port 8770
