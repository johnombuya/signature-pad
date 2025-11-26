# Local Testing Guide - Flask Cloud API

## Quick Start

### 1. Install Dependencies

```powershell
cd AMREF-SignatureBridge-Cloud\CloudAPI
venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Start Flask API

```powershell
python app.py
```

You should see:
```
INFO: Starting standard WebSocket server on port 5001
INFO: Starting Flask Cloud API on 0.0.0.0:5000
INFO: Standard WebSocket endpoint available at: ws://0.0.0.0:5001/ws/device
```

### 3. Test REST Endpoints

**Health Check:**
```powershell
curl http://localhost:5000/health
```

**List Devices:**
```powershell
curl http://localhost:5000/devices
```

### 4. Configure BridgeHost

Edit `AMREF-SignatureBridge/BridgeHost/appsettings.json`:

```json
{
  "BridgeHost": {
    "EnableCloudMode": true,
    "CloudApiUrl": "ws://localhost:5001"
  }
}
```

### 5. Start BridgeHost Service

1. Open Service Control app
2. Click "Start Service"
3. Check Flask API console - should see device connection

### 6. Verify Connection

```powershell
curl http://localhost:5000/devices
```

Should show your device:
```json
[
  {
    "device_id": "DESKTOP-ABC123-A1B2C3",
    "device_name": "DESKTOP-ABC123",
    "connected_at": "2025-01-15T10:30:00",
    "last_heartbeat": "2025-01-15T10:30:30"
  }
]
```

### 7. Test Signature Endpoints

**Open Signature:**
```powershell
curl -X POST http://localhost:5000/api/signature/open -H "Content-Type: application/json" -d '{"language": 1}'
```

**Get Signature:**
```powershell
curl -X POST http://localhost:5000/api/signature/get -H "Content-Type: application/json" -d '{}'
```

## Ports

- **Port 5000**: Flask REST API (for Power Apps)
- **Port 5001**: Standard WebSocket server (for BridgeHost connections)

## Troubleshooting

**Device not connecting:**
- Verify `CloudApiUrl` is `ws://localhost:5001` (not 5000)
- Check Flask API console for connection attempts
- Check BridgeHost logs for errors

**Connection refused:**
- Ensure Flask API is running
- Check firewall allows port 5001
- Verify URL format: `ws://localhost:5001` (not `http://`)

**Request timeout:**
- Verify signature pad is connected
- Check vendor API server is running
- Check BridgeHost logs for device communication errors

