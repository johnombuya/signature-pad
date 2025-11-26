"""
Standard WebSocket server for device connections
This runs alongside Flask to support .NET ClientWebSocket connections
"""
import asyncio
import json
import logging
import os
import threading
import socket
from urllib.parse import parse_qs, urlparse
import websockets
from websockets.server import WebSocketServerProtocol

from device_manager import DeviceConnection, DeviceConnectionManager

logger = logging.getLogger(__name__)

# Global flag to track if server is running
_websocket_server_running = False
_websocket_server_lock = threading.Lock()


async def handle_websocket_connection(websocket: WebSocketServerProtocol, path: str, device_manager: DeviceConnectionManager):
    """Handle a standard WebSocket connection from a device"""
    device_id = None
    try:
        # Parse query parameters
        parsed_path = urlparse(path)
        query_params = parse_qs(parsed_path.query)

        device_id = query_params.get('device_id', [None])[0]
        device_name = query_params.get('device_name', [None])[0] or f"Device-{device_id}"

        if not device_id:
            logger.warning("WebSocket connection without device_id")
            await websocket.close(code=4000, reason="device_id is required")
            return

        # Get client IP
        client_ip = websocket.remote_address[0] if websocket.remote_address else None

        # Create device connection
        connection = DeviceConnection(
            device_id=device_id,
            device_name=device_name,
            websocket=websocket,
            client_ip=client_ip,
            connection_type="standard"
        )

        # Register device
        device_manager.register_device(connection)
        logger.info(f"Device connected via standard WebSocket: {device_id} from {client_ip}")

        try:
            # Send initial acknowledgment
            await websocket.send(json.dumps({
                "type": "connected",
                "device_id": device_id,
                "message": "Connection established"
            }))

            # Listen for messages
            async for message in websocket:
                try:
                    data = json.loads(message)
                    message_type = data.get("type")

                    if message_type == "heartbeat":
                        connection.update_heartbeat()
                        # Send heartbeat response with current UTC timestamp
                        from datetime import datetime, timezone
                        await websocket.send(json.dumps({
                            "type": "heartbeat",
                            "timestamp": datetime.now(timezone.utc).isoformat()
                        }))
                        continue

                    # Handle response to a pending request
                    if "requestId" in data:
                        request_id = data["requestId"]
                        connection.complete_request(request_id, data)
                        continue

                    logger.debug(f"Received message from {device_id}: {data}")

                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON from {device_id}: {message}")
                except Exception as e:
                    logger.error(f"Error processing message from {device_id}: {e}")

        except websockets.exceptions.ConnectionClosed:
            logger.info(f"WebSocket connection closed for {device_id}")
        except Exception as e:
            logger.error(f"Error in WebSocket connection for {device_id}: {e}", exc_info=True)
        finally:
            if device_id:
                device_manager.unregister_device(device_id)
                logger.info(f"Device disconnected: {device_id}")

    except Exception as e:
        logger.error(f"Error handling WebSocket connection: {e}", exc_info=True)
        try:
            await websocket.close(code=1011, reason="Internal server error")
        except:
            pass


def is_port_in_use(host: str, port: int) -> bool:
    """Check if a port is already in use"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
            return False
        except OSError:
            return True


async def start_websocket_server(device_manager: DeviceConnectionManager, host: str = "0.0.0.0", port: int = 5001):
    """Start the standard WebSocket server"""
    logger.info(f"Starting standard WebSocket server on {host}:{port}")

    async def handler(websocket, *args):
        # Support multiple websockets API versions
        path = '/'
        if args and len(args) > 0:
            # Old API (v9 and below): path is passed as second argument
            path = args[0]
        else:
            # Try to get path from websocket object (v10-13)
            path = getattr(websocket, 'path', None)
            if path is None:
                # v14+: try to get from request object
                request = getattr(websocket, 'request', None)
                if request:
                    path = getattr(request, 'path', '/')
                else:
                    # Fallback: use default
                    path = '/'

        await handle_websocket_connection(websocket, path, device_manager)

    try:
        async with websockets.serve(handler, host, port):
            logger.info(f"Standard WebSocket server running on ws://{host}:{port}")
            await asyncio.Future()  # Run forever
    except OSError as e:
        if "address already in use" in str(e).lower() or e.errno == 10048:
            logger.warning(f"Port {port} is already in use. WebSocket server may already be running.")
        else:
            raise


def run_websocket_server(device_manager: DeviceConnectionManager, host: str = "0.0.0.0", port: int = 5001):
    """Run WebSocket server in a separate thread (only once)"""
    global _websocket_server_running

    with _websocket_server_lock:
        if _websocket_server_running:
            logger.info("WebSocket server is already running, skipping startup")
            return None

        # Check if port is already in use
        if is_port_in_use(host, port):
            logger.warning(f"Port {port} is already in use. WebSocket server may already be running.")
            _websocket_server_running = True  # Assume it's running
            return None

        _websocket_server_running = True

    def run_server():
        try:
            asyncio.run(start_websocket_server(device_manager, host, port))
        except Exception as e:
            logger.error(f"WebSocket server error: {e}")
            global _websocket_server_running
            _websocket_server_running = False

    thread = threading.Thread(target=run_server, daemon=True)
    thread.start()
    return thread
