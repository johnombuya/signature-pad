# AMREF Signature Bridge - Flask Cloud API

Python Flask service for managing signature bridge devices with plug-and-play device discovery.

## Features

-   WebSocket connections for device communication (Flask-SocketIO)
-   REST API for Power Apps
-   Automatic device discovery based on network proximity
-   Device connection management with heartbeat monitoring
-   CORS support for Power Apps integration

## Installation

### Prerequisites

-   Python 3.11 or higher
-   pip package manager

### Setup

1. **Create virtual environment:**

    ```bash
    python -m venv venv
    ```

2. **Activate virtual environment:**

    - Windows: `venv\Scripts\activate`
    - Linux/Mac: `source venv/bin/activate`

3. **Install dependencies:**

    ```bash
    pip install -r requirements.txt
    ```

4. **Configure environment:**
    ```bash
    cp .env.example .env
    # Edit .env with your settings
    ```

## Running the Server

### Development Mode

```bash
python app.py
```

### Production Mode

```bash
# Set ENVIRONMENT=production in .env
python app.py
```

Or use a production WSGI server:

```bash
gunicorn -k eventlet -w 1 --bind 0.0.0.0:5000 app:app
```

## Configuration

Edit `.env` file:

```env
PORT=5000
HOST=0.0.0.0
ENVIRONMENT=development
SECRET_KEY=your-secret-key-here
```

-   `PORT` - Server port (default: 5000)
-   `HOST` - Server host (0.0.0.0 allows connections from other computers)
-   `ENVIRONMENT` - development or production
-   `SECRET_KEY` - Flask secret key for sessions

## API Endpoints

### WebSocket

-   Connect: `ws://your-api-host:5000/?device_id=DEVICE-ID&device_name=DeviceName`

### REST (for Power Apps)

-   `GET /health` - Health check with connected device count
-   `GET /devices` - List all connected devices
-   `POST /api/signature/open` - Open signature page (auto-finds device)
-   `POST /api/signature/get` - Get signature image (auto-finds device)
-   `POST /api/signature/resign` - Request re-signature (auto-finds device)

## Testing

### Test Health Endpoint

```bash
curl http://localhost:5000/health
```

### Test Device List

```bash
curl http://localhost:5000/devices
```

### Test Signature Open

```bash
curl -X POST http://localhost:5000/api/signature/open \
  -H "Content-Type: application/json" \
  -d '{"language": 1}'
```

## Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for detailed deployment instructions, including PythonAnywhere setup.

### Windows Service (using NSSM)

1. Download NSSM: https://nssm.cc/download
2. Install service:
    ```powershell
    nssm install AMREFSignatureAPI "C:\path\to\python.exe" "C:\path\to\CloudAPI\app.py"
    nssm set AMREFSignatureAPI AppDirectory "C:\path\to\CloudAPI"
    nssm start AMREFSignatureAPI
    ```

### Linux (systemd)

Create `/etc/systemd/system/amref-signature-api.service`:

```ini
[Unit]
Description=AMREF Signature Bridge Cloud API
After=network.target

[Service]
Type=simple
User=youruser
WorkingDirectory=/path/to/CloudAPI
Environment="PATH=/path/to/venv/bin"
ExecStart=/path/to/venv/bin/python app.py
Restart=always

[Install]
WantedBy=multi-user.target
```

Then:

```bash
sudo systemctl daemon-reload
sudo systemctl enable amref-signature-api
sudo systemctl start amref-signature-api
```

## Firewall Configuration

### Windows

```powershell
New-NetFirewallRule -DisplayName "AMREF Signature API" -Direction Inbound -LocalPort 5000 -Protocol TCP -Action Allow
```

### Linux

```bash
sudo ufw allow 5000/tcp
```

## Troubleshooting

-   **Port already in use**: Change PORT in .env file
-   **Can't connect from other computers**: Verify HOST=0.0.0.0 and firewall allows port 5000
-   **WebSocket connection fails**: Check that Flask-SocketIO is properly installed
-   **Devices not connecting**: Verify BridgeHost is configured with correct CloudApiUrl
