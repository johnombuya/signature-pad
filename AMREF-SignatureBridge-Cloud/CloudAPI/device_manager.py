import asyncio
import logging
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, List
from models import DeviceInfo

logger = logging.getLogger(__name__)


class DeviceConnection:
    """Represents a connected device with network context"""

    def __init__(self, device_id: str, device_name: str, websocket, client_ip: Optional[str] = None, connection_type: str = "standard"):
        self.device_id = device_id
        self.device_name = device_name
        self.websocket = websocket
        self.connection_type = connection_type  # "standard" or "socketio"
        self.socket_id: Optional[str] = None  # For Socket.IO connections
        self.connected_at = datetime.now(timezone.utc)
        self.last_heartbeat = datetime.now(timezone.utc)
        self.client_ip = client_ip
        self.network_segment = self._extract_network_segment(client_ip)
        self._send_lock = threading.Lock() if connection_type == "standard" else None
        self._pending_requests: Dict[str, asyncio.Future] = {}

    def _extract_network_segment(self, ip: Optional[str]) -> Optional[str]:
        """Extract network segment from IP"""
        if not ip:
            return None
        try:
            parts = ip.split('.')
            if len(parts) >= 3:
                return f"{parts[0]}.{parts[1]}.{parts[2]}.0/24"
        except:
            pass
        return None

    @property
    def is_active(self) -> bool:
        """Check if device connection is active"""
        if self.connection_type == "socketio":
            # For Socket.IO, check if socket_id exists
            return hasattr(self, 'socket_id') and self.socket_id is not None
        else:
            # For standard WebSocket, check if websocket is open
            try:
                if self.websocket is None:
                    return False
                # websockets library WebSocket object
                # Check if connection is closed
                if hasattr(self.websocket, 'closed'):
                    if not self.websocket.closed:
                        return True
                # Fallback: if we can't determine, check last heartbeat
                # If heartbeat was recent (within last 2 minutes), consider active
                time_since_heartbeat = datetime.now(timezone.utc) - self.last_heartbeat
                return time_since_heartbeat < timedelta(minutes=2)
            except Exception as e:
                logger.debug(f"Error checking connection status: {e}")
                # Fallback to heartbeat check
                time_since_heartbeat = datetime.now(timezone.utc) - self.last_heartbeat
                return time_since_heartbeat < timedelta(minutes=2)

    async def send(self, message: dict):
        """Send message to device"""
        if not self.is_active:
            raise ConnectionError("WebSocket is not open")

        import json
        message_json = json.dumps(message)

        if self.connection_type == "standard":
            # Standard WebSocket - send directly
            await self.websocket.send(message_json)
        else:
            # Socket.IO - handled by Flask-SocketIO in app.py
            # This method shouldn't be called for Socket.IO connections
            pass

    async def send_request(self, request_id: str, action: str, payload: dict) -> dict:
        """Send request and wait for response"""
        future = asyncio.Future()
        self._pending_requests[request_id] = future

        try:
            request = {
                "requestId": request_id,
                "action": action,
                "payload": payload
            }
            await self.send(request)

            response = await asyncio.wait_for(future, timeout=60.0)
            return response
        except asyncio.TimeoutError:
            self._pending_requests.pop(request_id, None)
            raise TimeoutError(f"Request {request_id} timed out")
        finally:
            self._pending_requests.pop(request_id, None)

    def complete_request(self, request_id: str, response: dict):
        """Complete a pending request"""
        if request_id in self._pending_requests:
            # Set result in a thread-safe way
            loop = None
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                # No event loop in current thread, create new one
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

            if loop and not loop.is_closed():
                if loop.is_running():
                    # If loop is running, schedule the result
                    loop.call_soon_threadsafe(
                        lambda: self._pending_requests[request_id].set_result(response) if request_id in self._pending_requests else None
                    )
                else:
                    # If loop is not running, set result directly
                    self._pending_requests[request_id].set_result(response)

    def update_heartbeat(self):
        """Update last heartbeat timestamp"""
        self.last_heartbeat = datetime.now(timezone.utc)

    def to_info(self) -> DeviceInfo:
        """Convert to DeviceInfo model"""
        return DeviceInfo(
            device_id=self.device_id,
            device_name=self.device_name,
            connected_at=self.connected_at,
            last_heartbeat=self.last_heartbeat
        )


class DeviceConnectionManager:
    """Manages all device connections with smart routing"""

    def __init__(self):
        self._devices: Dict[str, DeviceConnection] = {}
        self._cleanup_task: Optional[asyncio.Task] = None
        self._lock = threading.Lock()

    def register_device(self, connection: DeviceConnection):
        """Register a new device connection"""
        with self._lock:
            if connection.device_id in self._devices:
                old_conn = self._devices[connection.device_id]
                # Old connection will be replaced

            self._devices[connection.device_id] = connection
            logger.info(
                f"Device registered: {connection.device_id} ({connection.device_name}) "
                f"on network {connection.network_segment}. Total devices: {len(self._devices)}"
            )

            # Start cleanup task if not running (only for async context)
            try:
                if self._cleanup_task is None or self._cleanup_task.done():
                    loop = asyncio.get_event_loop()
                    if loop and not loop.is_closed():
                        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
            except RuntimeError:
                # No event loop available, cleanup will be handled differently
                pass

    def unregister_device(self, device_id: str):
        """Unregister a device"""
        with self._lock:
            if device_id in self._devices:
                del self._devices[device_id]
                logger.info(f"Device unregistered: {device_id}. Remaining devices: {len(self._devices)}")

    def get_device(self, device_id: str) -> Optional[DeviceConnection]:
        """Get device connection if active"""
        with self._lock:
            device = self._devices.get(device_id)
            if device and device.is_active:
                return device
            return None

    def get_all_devices(self) -> List[DeviceConnection]:
        """Get all active devices"""
        with self._lock:
            return [d for d in self._devices.values() if d.is_active]

    def find_best_device(self, client_ip: Optional[str] = None) -> Optional[DeviceConnection]:
        """Automatically find the best device based on network proximity"""
        active_devices = self.get_all_devices()

        if not active_devices:
            return None

        if len(active_devices) == 1:
            return active_devices[0]

        if client_ip:
            client_segment = self._extract_network_segment(client_ip)

            for device in active_devices:
                if device.network_segment == client_segment:
                    logger.info(f"Found device on same network segment: {device.device_id}")
                    return device

            client_subnet = self._extract_subnet(client_ip)
            for device in active_devices:
                device_subnet = self._extract_subnet(device.client_ip) if device.client_ip else None
                if device_subnet == client_subnet:
                    logger.info(f"Found device on same subnet: {device.device_id}")
                    return device

        most_recent = max(active_devices, key=lambda d: d.connected_at)
        logger.info(f"Using most recently connected device: {most_recent.device_id}")
        return most_recent

    def _extract_network_segment(self, ip: Optional[str]) -> Optional[str]:
        """Extract network segment from IP"""
        if not ip:
            return None
        try:
            parts = ip.split('.')
            if len(parts) >= 3:
                return f"{parts[0]}.{parts[1]}.{parts[2]}.0/24"
        except:
            pass
        return None

    def _extract_subnet(self, ip: Optional[str]) -> Optional[str]:
        """Extract subnet from IP"""
        if not ip:
            return None
        try:
            parts = ip.split('.')
            if len(parts) >= 2:
                return f"{parts[0]}.{parts[1]}"
        except:
            pass
        return None

    async def _cleanup_loop(self):
        """Periodically cleanup inactive devices"""
        while True:
            try:
                await asyncio.sleep(60)
                self.cleanup_inactive_devices(timedelta(minutes=2))
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")

    def cleanup_inactive_devices(self, timeout: timedelta):
        """Remove inactive devices"""
        cutoff = datetime.now(timezone.utc) - timeout
        with self._lock:
            inactive = [
                d for d in self._devices.values()
                if not d.is_active or d.last_heartbeat < cutoff
            ]

            for device in inactive:
                logger.warning(
                    f"Removing inactive device: {device.device_id} "
                    f"(Last heartbeat: {device.last_heartbeat})"
                )
                self.unregister_device(device.device_id)
