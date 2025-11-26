# Adding Cloud API to Existing GitHub Repository

## Quick Steps

### 1. Navigate to Your Repository Root

```bash
cd "C:\Users\John.Ombuya\OneDrive - AMREF HEALTH AFRICA\Desktop\Demo_WebServer"
```

### 2. Check Current Git Status

```bash
git status
```

### 3. Add Cloud API Files (Excluding venv and cache)

```bash
# Add the CloudAPI folder (git will respect .gitignore)
git add AMREF-SignatureBridge-Cloud/CloudAPI/

# Verify what will be committed (should NOT include venv/, __pycache__, .env)
git status
```

### 4. Commit the Changes

```bash
git commit -m "Add Flask Cloud API with WebSocket support

- Add Flask Cloud API service for device management
- Implement standard WebSocket server for BridgeHost connections
- Add automatic device discovery with network-aware routing
- Include deployment documentation for PythonAnywhere
- Fix datetime deprecation warnings
- Add .gitignore and .env.example for configuration"
```

### 5. Push to GitHub

```bash
git push origin main
# Or if your default branch is 'master':
# git push origin master
```

## Files That Will Be Committed

✅ **Will be committed:**
- `app.py` - Main Flask application
- `device_manager.py` - Device connection management
- `websocket_server.py` - Standard WebSocket server
- `models.py` - Pydantic models
- `requirements.txt` - Python dependencies
- `README.md` - Documentation
- `DEPLOYMENT.md` - Deployment guide
- `TESTING-LOCAL.md` - Local testing guide
- `.gitignore` - Git ignore rules
- `.env.example` - Environment variable template

❌ **Will NOT be committed** (excluded by .gitignore):
- `venv/` - Virtual environment
- `__pycache__/` - Python cache files
- `.env` - Environment variables (if exists)
- `*.log` - Log files
- `*.pyc` - Compiled Python files

## Verify Before Pushing

Before pushing, verify that sensitive files are NOT included:

```bash
# Check what files are staged
git status

# If you see venv/ or .env in the output, remove them:
git reset HEAD AMREF-SignatureBridge-Cloud/CloudAPI/venv/
git reset HEAD AMREF-SignatureBridge-Cloud/CloudAPI/.env
```

## If You Need to Update Root .gitignore

If your repository root has a `.gitignore`, you might want to add these patterns:

```gitignore
# Python
__pycache__/
*.py[cod]
venv/
.env

# CloudAPI specific
AMREF-SignatureBridge-Cloud/CloudAPI/venv/
AMREF-SignatureBridge-Cloud/CloudAPI/.env
```

## Troubleshooting

### If venv/ is being tracked:

```bash
# Remove from git cache (but keep local files)
git rm -r --cached AMREF-SignatureBridge-Cloud/CloudAPI/venv/

# Add to .gitignore (already done, but verify)
# Then commit the removal
git commit -m "Remove venv from tracking"
```

### If you see "nothing to commit":

```bash
# Check if files are already tracked
git ls-files | grep CloudAPI

# If files are already tracked, they might be in a different location
# Check your repository structure
```

## After Pushing

1. **Verify on GitHub**: Check that the `AMREF-SignatureBridge-Cloud/CloudAPI/` folder appears
2. **Check file sizes**: Ensure `venv/` folder is NOT visible (it's large and shouldn't be committed)
3. **Verify .env.example**: Should be visible but `.env` should NOT be visible

## Next Steps After Pushing

1. Update your repository README to mention the Cloud API
2. Add deployment instructions if needed
3. Set up PythonAnywhere deployment using `DEPLOYMENT.md`

