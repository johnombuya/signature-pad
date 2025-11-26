from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel


class DeviceInfo(BaseModel):
    device_id: str
    device_name: str
    connected_at: datetime
    last_heartbeat: datetime

