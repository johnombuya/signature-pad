# Deployment Guide

## PythonAnywhere Deployment

### Prerequisites
- **PythonAnywhere paid account** (required for WebSocket support)
- Python 3.10+ (PythonAnywhere supports Python 3.10, 3.11, 3.12)
- Git access to your repository

### Important Notes

⚠️ **WebSocket Limitations:**
- **Free accounts**: WebSocket connections are NOT supported
- **Paid accounts**: WebSocket support available but may require special configuration
- Consider using Flask-SocketIO only if standard WebSocket doesn't work

### Deployment Steps

#### 1. Clone Repository

```bash
cd ~
git clone <your-repo-url> AMREF-SignatureBridge-Cloud
cd AMREF-SignatureBridge-Cloud/CloudAPI
```

#### 2. Create Virtual Environment

```bash
# PythonAnywhere uses mkvirtualenv
mkvirtualenv --python=/usr/bin/python3.10 amref-signature-bridge
# Or if using venv
python3.10 -m venv venv
source venv/bin/activate
```

#### 3. Install Dependencies

```bash
pip install --user -r requirements.txt
```

#### 4. Configure Environment Variables

```bash
# Copy example file
cp .env.example .env

# Edit .env file
nano .env
```

Update the following:
- `SECRET_KEY`: Generate a secure random key
- `HOST`: Use `0.0.0.0` (required for PythonAnywhere)
- `PORT`: Use your assigned port (check PythonAnywhere dashboard)
- `WS_PORT`: WebSocket port (if using standard WebSocket)
- `ENVIRONMENT`: Set to `production`
- `CORS_ORIGINS`: Set your allowed origins

#### 5. Configure WSGI File

Create/edit `~/AMREF-SignatureBridge-Cloud/CloudAPI/app.wsgi`:

```python
import sys
import os

# Add your project directory to the path
path = '/home/yourusername/AMREF-SignatureBridge-Cloud/CloudAPI'
if path not in sys.path:
    sys.path.insert(0, path)

# Activate virtual environment
activate_this = '/home/yourusername/.virtualenvs/amref-signature-bridge/bin/activate_this.py'
with open(activate_this) as f:
    exec(f.read(), {'__file__': activate_this})

# Import the Flask app
from app import app as application

if __name__ == "__main__":
    application.run()
```

#### 6. Configure Web Server

In PythonAnywhere dashboard:
1. Go to **Web** tab
2. Set **WSGI configuration file** to: `/home/yourusername/AMREF-SignatureBridge-Cloud/CloudAPI/app.wsgi`
3. Set **Source code** to: `/home/yourusername/AMREF-SignatureBridge-Cloud/CloudAPI`
4. Click **Reload**

#### 7. Configure WebSocket (if using standard WebSocket)

⚠️ **Note**: Standard WebSocket may not work on PythonAnywhere. Consider using Flask-SocketIO only.

If you need standard WebSocket:
1. Check PythonAnywhere documentation for WebSocket support
2. Configure WebSocket endpoint in Web tab
3. Update `WS_PORT` in `.env` if needed

#### 8. Set Up Scheduled Tasks (Optional)

If you need periodic cleanup or maintenance:

1. Go to **Tasks** tab in PythonAnywhere
2. Add a scheduled task to run cleanup scripts if needed

### Environment Variables Reference

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `SECRET_KEY` | Flask secret key for sessions | `amref-signature-bridge-secret-key` | Yes (change in production) |
| `HOST` | Host to bind to | `0.0.0.0` | No |
| `PORT` | Flask REST API port | `5000` | No |
| `WS_PORT` | WebSocket server port | `5001` | No |
| `ENVIRONMENT` | Environment mode | `production` | No |
| `CORS_ORIGINS` | Allowed CORS origins | `*` | No |

### Testing Deployment

1. **Health Check:**
   ```bash
   curl https://yourusername.pythonanywhere.com/health
   ```

2. **List Devices:**
   ```bash
   curl https://yourusername.pythonanywhere.com/devices
   ```

3. **Test Signature Endpoint:**
   ```bash
   curl -X POST https://yourusername.pythonanywhere.com/api/signature/open \
     -H "Content-Type: application/json" \
     -d '{"language": 1}'
   ```

### Troubleshooting

#### WebSocket Not Working
- **Solution 1**: Use Flask-SocketIO only (remove standard WebSocket server)
- **Solution 2**: Deploy WebSocket server separately on a VPS
- **Solution 3**: Upgrade to PythonAnywhere paid account with WebSocket support

#### Port Issues
- PythonAnywhere assigns specific ports
- Check your dashboard for assigned ports
- Update `.env` file accordingly

#### Import Errors
- Ensure virtual environment is activated
- Check that all dependencies are installed: `pip list`
- Verify Python version matches requirements

#### CORS Issues
- Update `CORS_ORIGINS` in `.env` with your actual domain
- Don't use `*` in production for security

### Alternative: Deploy WebSocket Separately

If WebSocket doesn't work on PythonAnywhere:

1. Deploy Flask REST API on PythonAnywhere
2. Deploy WebSocket server on a VPS (DigitalOcean, AWS, etc.)
3. Update BridgeHost `CloudApiUrl` to point to VPS WebSocket server
4. Keep REST API on PythonAnywhere for Power Apps

### Security Checklist

- [ ] Change `SECRET_KEY` to a secure random value
- [ ] Set `CORS_ORIGINS` to specific domains (not `*`)
- [ ] Use HTTPS in production
- [ ] Keep dependencies updated
- [ ] Don't commit `.env` file to Git
- [ ] Use environment variables for sensitive data

### Monitoring

- Check PythonAnywhere error logs: **Web** tab → **Error log**
- Check application logs in your code
- Monitor device connections via `/devices` endpoint
- Set up alerts for connection failures

