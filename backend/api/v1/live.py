"""Local monitoring API, separate from persistent session read/write routes."""
import asyncio

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import StreamingResponse

from backend.schemas.live import LiveStart, LiveState, LiveSources
from backend.services.live_monitor import (
    ACTIVE_STATES, LiveBusy, LiveNotFound, InvalidSource,
)

router = APIRouter(prefix="/live", tags=["Live Monitoring"])


def manager(request: Request):
    return request.app.state.live_monitor


@router.get("/sources", response_model=LiveSources)
def sources(request: Request):
    return manager(request).sources()


@router.get("/status", response_model=LiveState)
def status(request: Request):
    return manager(request).snapshot()


@router.post("/start", status_code=202, response_model=LiveState)
def start(payload: LiveStart, request: Request):
    try:
        return manager(request).start(payload)
    except LiveBusy as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except InvalidSource as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.post("/{session_id}/stop", response_model=LiveState)
def stop(session_id: str, request: Request):
    try:
        return manager(request).stop(session_id)
    except LiveNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None


@router.get("/{session_id}/frame")
def frame(session_id: str, request: Request):
    try:
        _, jpeg, _ = manager(request).frame_snapshot(session_id)
    except LiveNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    if jpeg is None:
        raise HTTPException(status_code=404, detail="No annotated frame is available yet")
    return Response(content=jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get("/{session_id}/stream")
async def stream(session_id: str, request: Request):
    live = manager(request)
    try:
        live.snapshot(session_id)
    except LiveNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None

    async def frames():
        last_sequence = -1
        while not await request.is_disconnected():
            try:
                sequence, jpeg, current_status = live.frame_snapshot(session_id)
            except LiveNotFound:
                break
            if jpeg is not None and sequence != last_sequence:
                last_sequence = sequence
                yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                       + str(len(jpeg)).encode("ascii") + b"\r\n\r\n"
                       + jpeg + b"\r\n")
            if current_status not in ACTIVE_STATES:
                yield b"--frame--\r\n"
                break
            await asyncio.sleep(0.03)

    return StreamingResponse(
        frames(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
