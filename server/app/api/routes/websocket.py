"""WebSocket endpoint for real-time voice sessions."""

import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from loguru import logger

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """
    WebSocket for real-time voice interaction.

    Client sends:
      {"type": "start_session", "child_id": "..."}
      {"type": "text", "content": "..."}
      {"type": "audio_chunk", "data": "<base64>"}
      {"type": "end_session"}

    Server sends:
      {"type": "state_change", "state": "listening|thinking|speaking"}
      {"type": "text", "role": "assistant", "content": "...", "is_partial": false}
      {"type": "audio_chunk", "data": "<base64>"}
      {"type": "error", "message": "..."}
    """
    await websocket.accept()
    session_id = None

    try:
        from app.main import get_orchestrator, get_tts

        orchestrator = get_orchestrator()
        tts = get_tts()

        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            msg_type = msg.get("type")

            if msg_type == "start_session":
                child_id = msg["child_id"]
                session_id = await orchestrator.start_session(child_id)
                await websocket.send_json({
                    "type": "session_started",
                    "session_id": session_id,
                })

            elif msg_type == "text" and session_id:
                child_id = orchestrator.active_sessions[session_id]["child_id"]

                # Notify: thinking
                await websocket.send_json({
                    "type": "state_change",
                    "state": "thinking",
                })

                # Stream LLM response
                full_reply = []
                async for chunk in orchestrator.process_message_stream(
                    session_id=session_id,
                    child_id=child_id,
                    user_text=msg["content"],
                ):
                    full_reply.append(chunk)
                    await websocket.send_json({
                        "type": "text",
                        "role": "assistant",
                        "content": chunk,
                        "is_partial": True,
                    })

                complete_reply = "".join(full_reply)

                # Send complete message
                await websocket.send_json({
                    "type": "text",
                    "role": "assistant",
                    "content": complete_reply,
                    "is_partial": False,
                })

                # Notify: speaking
                await websocket.send_json({
                    "type": "state_change",
                    "state": "speaking",
                })

                # Generate and send TTS audio
                try:
                    audio_bytes = await tts.synthesize(complete_reply)
                    import base64
                    audio_b64 = base64.b64encode(audio_bytes).decode()
                    await websocket.send_json({
                        "type": "audio",
                        "data": audio_b64,
                        "format": "mp3",
                    })
                except Exception as e:
                    logger.warning(f"TTS failed: {e}")

                # Notify: idle
                await websocket.send_json({
                    "type": "state_change",
                    "state": "idle",
                })

            elif msg_type == "end_session" and session_id:
                await orchestrator.end_session(session_id)
                await websocket.send_json({
                    "type": "session_ended",
                    "session_id": session_id,
                })
                session_id = None

    except WebSocketDisconnect:
        if session_id:
            from app.main import get_orchestrator
            orchestrator = get_orchestrator()
            await orchestrator.end_session(session_id)
        logger.info(f"WebSocket disconnected, session {session_id} ended")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await websocket.close(code=1011, reason=str(e))
