# Contributing

Contributions are welcome, especially decoder fixtures, Home Assistant
compatibility improvements, and hardware validation.

The Home Assistant integration lives at `custom_components/ola_scooter/`;
the Python gateway is retained for developer/testing and legacy use.

## Safety requirements

This project is strictly read-only. Contributions must not add ADB, shell,
root, CAN-write, lock/unlock, vehicle-mode, or other vehicle-control paths.
The Python gateway, Android service, and Home Assistant integration must remain
consistent with the port `8765` HTTP contract.

## Before opening a pull request

```powershell
cd gateway
python -m compileall -q ola_gateway

cd ..
python -m compileall -q custom_components/ola_scooter

cd ..\scooter-service
.\gradlew.bat :app:assembleDebug
```

Do not commit API keys, `local.properties`, IDE metadata, build output, Python
virtual environments, generated `wifican_pb2*.py`, or captured scooter data.
