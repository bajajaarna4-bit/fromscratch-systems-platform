import json
from typing import Dict, List, Any
from fastapi import WebSocket

class ConnectionManager:
    def __init__(self):
        # Maps run_id to list of active WebSockets
        self.active_connections: Dict[str, List[WebSocket]] = {}
        # Global listeners for telemetry/approvals
        self.global_listeners: List[WebSocket] = []

    async def connect(self, websocket: WebSocket, run_id: str = "global"):
        await websocket.accept()
        if run_id == "global":
            self.global_listeners.append(websocket)
        else:
            if run_id not in self.active_connections:
                self.active_connections[run_id] = []
            self.active_connections[run_id].append(websocket)

    def disconnect(self, websocket: WebSocket, run_id: str = "global"):
        if run_id == "global":
            if websocket in self.global_listeners:
                self.global_listeners.remove(websocket)
        else:
            if run_id in self.active_connections and websocket in self.active_connections[run_id]:
                self.active_connections[run_id].remove(websocket)

    async def broadcast_to_run(self, run_id: str, message: Dict[str, Any]):
        data_text = json.dumps(message)
        # Send to specific run listeners
        if run_id in self.active_connections:
            for connection in list(self.active_connections[run_id]):
                try:
                    await connection.send_text(data_text)
                except Exception:
                    self.disconnect(connection, run_id)
        # Also broadcast to global observers
        for connection in list(self.global_listeners):
            try:
                await connection.send_text(data_text)
            except Exception:
                self.disconnect(connection, "global")

ws_manager = ConnectionManager()
