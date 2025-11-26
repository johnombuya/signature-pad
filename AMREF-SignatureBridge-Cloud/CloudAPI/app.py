import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Optional, Dict

from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO, emit, disconnect
from dotenv import load_dotenv

from models import DeviceInfo
from device_manager import DeviceConnection, DeviceConnectionManager
from websocket_server import run_websocket_server

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'amref-signature-bridge-secret-key')

# CORS configuration
CORS(app, resources={r"/*": {"origins": "*"}})

# Initialize SocketIO
# Use threading mode for better Windows compatibility (no additional dependencies needed)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Global device manager
device_manager = DeviceConnectionManager()

# Store socket ID to device mapping
socket_to_device: Dict[str, DeviceConnection] = {}


@socketio.on('connect')
def handle_connect(auth):
    """Handle WebSocket connection"""
    device_id = request.args.get('device_id')
    device_name = request.args.get('device_name', f"Device-{device_id}")

    if not device_id:
        logger.warning("Connection attempt without device_id")
        disconnect()
        return False

    # Get client IP
    client_ip = request.remote_addr

    # Create device connection
    connection = DeviceConnection(
        device_id=device_id,
        device_name=device_name,
        websocket=socketio,  # Store socketio instance
        client_ip=client_ip
    )

    # Store socket ID reference
    connection.socket_id = request.sid
    socket_to_device[request.sid] = connection

    device_manager.register_device(connection)
    logger.info(f"Device connected: {device_id} from {client_ip}")

    return True


@socketio.on('disconnect')
def handle_disconnect():
    """Handle WebSocket disconnection"""
    socket_id = request.sid
    if socket_id in socket_to_device:
        device = socket_to_device[socket_id]
        device_manager.unregister_device(device.device_id)
        del socket_to_device[socket_id]
        logger.info(f"Device disconnected: {device.device_id}")


@socketio.on('message')
def handle_message(data):
    """Handle messages from devices"""
    socket_id = request.sid
    if socket_id not in socket_to_device:
        return

    device = socket_to_device[socket_id]

    try:
        if isinstance(data, str):
            data = json.loads(data)

        message_type = data.get("type")

        if message_type == "heartbeat":
            device.update_heartbeat()
            return

        # Handle response to a pending request
        if "requestId" in data:
            request_id = data["requestId"]
            device.complete_request(request_id, data)
            return

        logger.debug(f"Received message from {device.device_id}: {data}")

    except json.JSONDecodeError:
        logger.warning(f"Invalid JSON from {device.device_id}: {data}")
    except Exception as e:
        logger.error(f"Error processing message from {device.device_id}: {e}")


# REST Endpoints

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "connected_devices": len(device_manager.get_all_devices())
    })


@app.route('/devices', methods=['GET'])
def list_devices():
    """List all connected devices"""
    devices = [d.to_info().dict() for d in device_manager.get_all_devices()]
    return jsonify(devices)


@app.route('/api/signature/open', methods=['POST'])
def signature_open():
    """Open signature page - automatically finds the right device"""
    data = request.get_json() or {}

    client_ip = request.remote_addr
    device_id = data.get("device_id")

    if device_id:
        device = device_manager.get_device(device_id)
    else:
        device = device_manager.find_best_device(client_ip)

    if not device:
        return jsonify({"error": "No signature devices are currently connected."}), 503

    language = data.get("language", 1)

    try:
        payload = {
            "FuncName": "FiveInch_SwitchLanguage",
            "data": {"language": language}
        }

        request_id = f"req_{datetime.now(timezone.utc).timestamp()}"

        # Send command based on connection type
        if device.connection_type == "socketio":
            # Socket.IO connection
            socketio.emit('command', {
                "requestId": request_id,
                "action": "signature/open",
                "payload": payload
            }, room=device.socket_id)
        else:
            # Standard WebSocket connection - run async in thread
            import asyncio
            import concurrent.futures

            def send_async():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(device.send({
                        "requestId": request_id,
                        "action": "signature/open",
                        "payload": payload
                    }))
                finally:
                    loop.close()

            with concurrent.futures.ThreadPoolExecutor() as executor:
                executor.submit(send_async)

        # Wait for response
        timeout = 60
        start_time = time.time()

        while time.time() - start_time < timeout:
            if request_id in device._pending_requests:
                future = device._pending_requests[request_id]
                if future.done():
                    response = future.result()
                    logger.info(f"Signature opened on device {device.device_id} for client {client_ip}")
                    return jsonify(response.get("response", response))
            time.sleep(0.1)

        return jsonify({"error": "Request timed out"}), 504

    except Exception as e:
        logger.error(f"Error in signature/open: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/signature/get', methods=['POST'])
def signature_get():
    """Get signature - automatically finds the right device"""
    data = request.get_json() or {}
    client_ip = request.remote_addr

    device_id = data.get("device_id")

    if device_id:
        device = device_manager.get_device(device_id)
    else:
        device = device_manager.find_best_device(client_ip)

    if not device:
        return jsonify({"error": "No signature devices are currently connected."}), 503

    try:
        payload = {"FuncName": "FiveInch_GetImage"}

        request_id = f"req_{datetime.now(timezone.utc).timestamp()}"

        # Send command based on connection type
        if device.connection_type == "socketio":
            socketio.emit('command', {
                "requestId": request_id,
                "action": "signature/get",
                "payload": payload
            }, room=device.socket_id)
        else:
            # Standard WebSocket connection - run async in thread
            import asyncio
            import concurrent.futures

            def send_async():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(device.send({
                        "requestId": request_id,
                        "action": "signature/get",
                        "payload": payload
                    }))
                finally:
                    loop.close()

            with concurrent.futures.ThreadPoolExecutor() as executor:
                executor.submit(send_async)

        timeout = 60
        start_time = time.time()

        while time.time() - start_time < timeout:
            if request_id in device._pending_requests:
                future = device._pending_requests[request_id]
                if future.done():
                    response = future.result()
                    result = response.get("response", response)

                    # Process response to add dataUrl
                    if isinstance(result, dict):
                        if (result.get("message") == "success" and
                            "data" in result and
                            "signimage" in result.get("data", {})):

                            img_b64 = result["data"]["signimage"]
                            if img_b64:
                                result["dataUrl"] = f"data:image/bmp;base64,{img_b64}"

                    logger.info(f"Signature retrieved from device {device.device_id}")
                    return jsonify(result)
            time.sleep(0.1)

        return jsonify({"error": "Request timed out"}), 504

    except Exception as e:
        logger.error(f"Error in signature/get: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/signature/resign', methods=['POST'])
def signature_resign():
    """Request re-signature"""
    data = request.get_json() or {}
    client_ip = request.remote_addr

    device_id = data.get("device_id")

    if device_id:
        device = device_manager.get_device(device_id)
    else:
        device = device_manager.find_best_device(client_ip)

    if not device:
        return jsonify({"error": "No signature devices are currently connected."}), 503

    try:
        payload = {"FuncName": "FiveInch_ReSign"}

        request_id = f"req_{datetime.now(timezone.utc).timestamp()}"

        # Send command based on connection type
        if device.connection_type == "socketio":
            socketio.emit('command', {
                "requestId": request_id,
                "action": "signature/resign",
                "payload": payload
            }, room=device.socket_id)
        else:
            # Standard WebSocket connection - run async in thread
            import asyncio
            import concurrent.futures

            def send_async():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(device.send({
                        "requestId": request_id,
                        "action": "signature/resign",
                        "payload": payload
                    }))
                finally:
                    loop.close()

            with concurrent.futures.ThreadPoolExecutor() as executor:
                executor.submit(send_async)

        timeout = 60
        start_time = time.time()

        while time.time() - start_time < timeout:
            if request_id in device._pending_requests:
                future = device._pending_requests[request_id]
                if future.done():
                    response = future.result()
                    return jsonify(response.get("response", response))
            time.sleep(0.1)

        return jsonify({"error": "Request timed out"}), 504

    except Exception as e:
        logger.error(f"Error in signature/resign: {e}")
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    port = int(os.getenv("PORT", "5000"))
    ws_port = int(os.getenv("WS_PORT", "5001"))  # Separate port for standard WebSocket
    host = os.getenv("HOST", "0.0.0.0")

    # Start standard WebSocket server in background thread
    # The run_websocket_server function handles preventing multiple starts internally
    logger.info(f"Starting standard WebSocket server on port {ws_port}")
    run_websocket_server(device_manager, host, ws_port)
    logger.info(f"Standard WebSocket endpoint available at: ws://{host}:{ws_port}/ws/device")

    logger.info(f"Starting Flask Cloud API on {host}:{port}")
    # Disable reloader to prevent WebSocket server restart issues
    socketio.run(app, host=host, port=port, debug=os.getenv("ENVIRONMENT") == "development", use_reloader=False)
