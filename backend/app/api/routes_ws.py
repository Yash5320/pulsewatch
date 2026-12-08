import json 

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.metrics_engine import compute_live_snapshot
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["websocket"])

@router.websocket("/ws/metrics")
async def metrics_websocket(websocket: WebSocket) -> None:
    await ws_manager.connect(websocket)
    try: 
        # Send snapshot to browser immediately instead of waiting
        initial = await compute_live_snapshot()
        initial["alerts"] = []
        await websocket.send_text(json.dumps(initial))

        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


