"""
SOP Semantic Compliance Engine
Single-Feed Semantic Sequence Verification powered by qwen2.5vl:7b
Checks one step at a time, in strict order.
"""

import os
import cv2
import base64
import json
import time
import asyncio
import uuid
import shutil
import numpy as np
import requests
import torch
import re
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

app = FastAPI(title="SOP Semantic Compliance Dashboard")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
UPLOADS_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOADS_DIR, exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ──────── Config ────────
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_TAGS_URL = "http://localhost:11434/api/tags"
MODEL_NAME = "qwen2.5vl:3b"

OLLAMA_OPTIONS = {
    "num_predict": 300,
    "temperature": 0.05,
    "top_p": 0.2,
    "num_ctx": 2048,  # Optimized for 6GB VRAM
    "repeat_penalty": 1.1,
    "num_gpu": 99,
}

VLM_WIDTH = 768  # Optimized for 6GB VRAM (downscaled for lower token count)
DISPLAY_WIDTH = 1920  # Ultra-HD Display Resolution
JPEG_QUALITY_VLM = 85  # Optimized for 6GB VRAM
JPEG_QUALITY_DISPLAY = 92  # High-fidelity display quality
FRAME_DIFF_THRESHOLD = 1.5  # Lower = fewer frames silently dropped; only skip truly frozen/static frames
MAX_MISSES_BEFORE_SKIP = 50  # Auto-skip only after 50 consecutive misses (~1.5-2 mins)

DEFAULT_SOP_STEPS = [
    "Phase 1: Initial Upsetting (Geometric Transformation: Cylinder to Disk) - Scene Composition: The environment is an industrial factory setting with dirt/ash floors. In the foreground is a large, dark-grey hydraulic forging press consisting of a lower flat anvil and a vertically moving upper hammer. Object State: The primary object is a metallic billet in an incandescent state (glowing bright orange/yellow, indicating extreme heat). Its initial geometry is a solid cylinder. Action Sequence: Human operators, using long metal tongs suspended by overhead chains, maneuver the glowing cylinder onto the lower anvil. The upper hammer translates downward repeatedly, applying immense compressive force to the top of the cylinder. Resulting State: The metal undergoes plastic deformation. Its vertical height significantly decreases while its radial diameter expands, transforming the geometry from a tall cylinder into a shorter, wider, solid disk.",
    "Phase 2: Piercing (Geometric Transformation: Solid Disk to Hollow Ring) - Scene Composition: The flattened, glowing disk remains positioned centrally on the anvil. Action Sequence: The operators use tongs to position a separate object—a dark, unheated metal conical punch—directly onto the top center of the glowing disk. The upper hammer descends, striking the punch and driving it completely through the vertical axis of the hot metal. Visual Artifacts: Concurrently, an operator sprays a liquid onto the impact zone. This results in the rapid generation of localized sparks and plumes of white steam due to rapid vaporization. Resulting State: The central mass of the disk is displaced, creating a through-hole. The geometry is now a thick-walled, hollow ring (torus-like or \"donut\" shape).",
    "Phase 3: Mid-Air Transportation (Spatial Translation) - Action Sequence: An operator inserts a long metal pole with a hooked end through the newly formed central hole of the glowing ring. Movement: The heavy ring is hoisted vertically off the anvil, suspended entirely mid-air by the chained pole. The operator physically traverses the factory floor, manually guiding the suspended, incandescent ring to a separate workstation in the background.",
    "Phase 4: Ring Rolling (Geometric Transformation: Expansion and Thinning) - Scene Composition: The new workstation is a large ring rolling machine featuring rotating mechanical components, specifically an inner mandrel and outer circular pressure rollers. Action Sequence: The glowing ring is disengaged from the transport pole and mounted onto the rolling machine, slotting the inner mandrel through its center. The machine activates, and the circular rollers begin to rotate rapidly, continuously squeezing the glowing metal. Visual Artifacts: A continuous stream of coolant liquid is sprayed onto the active rolling area. The interaction between the liquid and the extreme heat of the metal generates massive, billowing clouds of dense white steam that partially obscure the machine and the workpiece. Resulting State: Continuous rotational compression causes the hot metal ring to stretch outward. Its overall outer diameter increases significantly, while its wall thickness decreases. The object maintains its glowing orange state throughout.",
    "Phase 5: Discharge THE RED HOT IRON RING LIKE STRUCTURE forward, rolling INTO A TRACK TOWARDS an open, outdoor dirt yard in the background."
]

def safe_print(msg: str):
    """Safely print messages to stdout without crashing on Windows Unicode encoding errors."""
    try:
        print(msg, flush=True)
    except Exception:
        try:
            cleaned = msg.encode("ascii", errors="replace").decode("ascii")
            print(cleaned, flush=True)
        except Exception:
            pass

# ──── AI-Based Semantic Verification ────
# We rely entirely on the LLM for step evaluation and semantic matching, 
# removing previously hardcoded keyword gates.


def parse_ai_json(text: str) -> dict:
    """Robustly parse JSON from Qwen's response even if wrapped in markdown or truncated."""
    import re
    text = re.sub(r'```[a-zA-Z]*\n?', '', text)
    text = text.replace('```', '').strip()
    
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start:end+1])
        except Exception:
            pass
            
    result = {}
    
    inf_match = re.search(r'"frame_inference"\s*:\s*"([^"]*)"', text, re.IGNORECASE)
    if inf_match:
        result['frame_inference'] = inf_match.group(1)
        
    sop_match = re.search(r'"current_sop"\s*:\s*"([^"]*)"', text, re.IGNORECASE)
    if sop_match:
        result['current_sop'] = sop_match.group(1)
        
    comp_match = re.search(r'"comparison_result"\s*:\s*"([^"]*)"', text, re.IGNORECASE)
    if comp_match:
        result['comparison_result'] = comp_match.group(1)

    match_bool = re.search(r'"is_match"\s*:\s*(true|false)', text, re.IGNORECASE)
    if match_bool:
        result['is_match'] = match_bool.group(1).lower() == 'true'

    step_match = re.search(r'"matched_step_number"\s*:\s*(\d+|null)', text, re.IGNORECASE)
    if step_match:
        val = step_match.group(1)
        result['matched_step_number'] = None if val.lower() == 'null' else int(val)

    return result

http_session = requests.Session()
http_session.headers.update({"Connection": "keep-alive"})

# Per-session state
sessions: dict = {}

# ──────── Pre-warm Model ────────
@app.on_event("startup")
async def prewarm_model():
    safe_print(f"[Warmup] Initializing {MODEL_NAME} Semantic Engine into VRAM...")
    try:
        tiny = np.ones((8, 8, 3), dtype=np.uint8) * 200
        _, buf = cv2.imencode(".jpg", tiny)
        b64 = base64.b64encode(buf).decode("utf-8")
        resp = http_session.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "prompt": "Describe this image briefly.",
                "images": [b64],
                "stream": False,
                "options": {"num_predict": 10, "num_gpu": 99},
                "keep_alive": "30m",
            },
            timeout=60,
        )
        if resp.status_code == 200:
            safe_print(f"[Warmup] Pure Vision-Language Semantic Engine Ready.")
    except Exception as e:
        safe_print(f"[Warmup] Ollama pre-warm note: {e}")

def encode_frame(frame, width: int = None, quality: int = 95) -> str:
    """Encode video frame at maximum native resolution or target width with high visual fidelity."""
    if width is not None and width > 0:
        h, w = frame.shape[:2]
        if w > width:
            new_h = int(width * h / w)
            frame = cv2.resize(frame, (width, new_h), interpolation=cv2.INTER_AREA)
    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return base64.b64encode(buf).decode("utf-8")

def frame_diff_score(frame_a, frame_b) -> float:
    if frame_a is None or frame_b is None:
        return 999.0
    a = cv2.resize(frame_a, (64, 36))
    b = cv2.resize(frame_b, (64, 36))
    diff = cv2.absdiff(a, b)
    return float(np.mean(diff))

# ──────── REST Endpoints ────────
@app.get("/")
async def get_index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

@app.get("/api/status")
async def get_system_status():
    ollama_online = False
    try:
        r = http_session.get(OLLAMA_TAGS_URL, timeout=2)
        if r.status_code == 200:
            ollama_online = True
    except Exception:
        pass
    return {
        "ollama_online": ollama_online,
        "model": MODEL_NAME,
        "cuda_available": torch.cuda.is_available()
    }

@app.post("/api/upload-video")
async def upload_video(video: UploadFile = File(...)):
    session_id = uuid.uuid4().hex[:12]
    ext = os.path.splitext(video.filename)[1] or ".mp4"
    dest = os.path.join(UPLOADS_DIR, f"{session_id}{ext}")
    with open(dest, "wb") as f:
        shutil.copyfileobj(video.file, f)
    
    sessions[session_id] = {
        "source_type": "video",
        "video_path": dest,
        "video_name": video.filename,
        "sop_steps": DEFAULT_SOP_STEPS.copy(),
    }
    return {"session_id": session_id, "filename": video.filename}

@app.post("/api/use-webcam")
async def use_webcam():
    session_id = uuid.uuid4().hex[:12]
    sessions[session_id] = {
        "source_type": "webcam",
        "video_path": 0,
        "sop_steps": DEFAULT_SOP_STEPS.copy(),
    }
    return {"session_id": session_id}

@app.post("/api/set-sop")
async def set_sop(session_id: str = Form(...), steps: str = Form(...)):
    if session_id not in sessions:
        return JSONResponse({"error": "Invalid session"}, 400)
    
    raw_lines = [l.strip() for l in steps.replace("\r", "").split("\n") if l.strip()]
    cleaned = []
    for line in raw_lines:
        # Only strip bare leading numbers (e.g. "1. Do X"), preserve "Step N:" format intact
        stripped = re.sub(r"^\d+[.\)\-]\s+", "", line).strip()
        cleaned.append(stripped)
    
    sessions[session_id]["sop_steps"] = [c for c in cleaned if len(c) > 0]
    return {"session_id": session_id, "count": len(sessions[session_id]["sop_steps"])}

# ──────── Semantic Engine WebSocket ────────
@app.websocket("/ws/scan")
async def websocket_scan_endpoint(websocket: WebSocket):
    await websocket.accept()
    
    scan_state = {
        "session_id": None,
        "is_scanning": False,
        "is_paused": False,
        "interval": 1.5
    }

    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            action = data.get("action")

            if action == "start":
                scan_state["session_id"] = data.get("session_id")
                scan_state["interval"] = data.get("interval", 1.5)
                scan_state["is_scanning"] = True
                scan_state["is_paused"] = False
                asyncio.create_task(run_semantic_scan(websocket, scan_state))
                
            elif action == "pause":
                scan_state["is_paused"] = True
            elif action == "resume":
                scan_state["is_paused"] = False
            elif action == "stop":
                scan_state["is_scanning"] = False

    except WebSocketDisconnect:
        scan_state["is_scanning"] = False


async def run_semantic_scan(ws: WebSocket, state: dict):
    """
    Core scan loop: checks ONE step at a time in strict order.
    For each frame, Qwen 2.5-VL 7B:
    1. Infers factory frame scene & activity
    2. States target SOP step
    3. Compares visual evidence against SOP step and determines match status.
    """
    sess = sessions.get(state["session_id"])
    if not sess:
        try:
            await ws.send_json({"type": "ERROR", "text": "Session not found."})
        except Exception:
            pass
        return

    sop_steps = sess["sop_steps"]
    source = sess["video_path"]
    
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        try:
            await ws.send_json({"type": "ERROR", "text": "Error: unable to open feed."})
        except Exception:
            pass
        return

    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    interval = state["interval"]
    is_live = sess["source_type"] == "webcam"
    
    current_step_index = 0
    total_steps = len(sop_steps)
    prev_frame = None
    
    verified_steps = set()
    candidate_step_idx = None

    try:
        await ws.send_json({"type": "LOG_MESSAGE", "text": f"Started Qwen 2.5-VL Semantic Engine ({'Live WebCam' if is_live else 'Video'}). Evaluating factory SOP sequence..."})
    except Exception:
        cap.release()
        return

    prev_history = []  # last 2 frames history

    t = 0.0
    while state["is_scanning"] and current_step_index < total_steps:
        while state["is_paused"] and state["is_scanning"]:
            await asyncio.sleep(0.3)
        if not state["is_scanning"]:
            break
            
        if len(verified_steps) == total_steps:
            await ws.send_json({"type": "SCAN_COMPLETE"})
            break

        if not is_live:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(fps * t))
            
        ok, frame = cap.read()
        if not ok:
            if not is_live:
                break
            else:
                await asyncio.sleep(0.1)
                continue
                
        # Drop identical frames to save processing
        diff = frame_diff_score(prev_frame, frame)
        if diff < FRAME_DIFF_THRESHOLD and prev_frame is not None:
            if not is_live:
                t += interval
            await asyncio.sleep(0.1)
            continue
        prev_frame = frame.copy()

        # Encode full factory frame
        vlm_b64 = encode_frame(frame, VLM_WIDTH, JPEG_QUALITY_VLM)
        display_b64 = encode_frame(frame, DISPLAY_WIDTH, JPEG_QUALITY_DISPLAY)
        
        def clean_sop_text(s):
            return re.sub(r"^Step\s*\d+:\s*", "", s, flags=re.IGNORECASE).strip()

        raw_step_desc = clean_sop_text(sop_steps[current_step_index])
        current_sop_step_text = f"Step {current_step_index + 1}: {raw_step_desc}"
        end_idx = min(current_step_index + 3, total_steps)
        candidate_steps_list = [f"Step {i+1}: {clean_sop_text(sop_steps[i])}" for i in range(current_step_index, end_idx)]
        candidate_steps_text = "\n".join(candidate_steps_list)
        
        start_t = time.perf_counter()
        
        history_str = ""
        if prev_history:
            history_str = "CONTEXT FROM PREVIOUS FRAMES:\n"
            for idx, hist_item in enumerate(prev_history[-3:], 1):
                history_str += f"- Frame {idx} ago: {hist_item}\n"

        frame_inference = "Analyzing factory frame..."
        current_sop_text = current_sop_step_text
        comparison_result = "Evaluating visual scene against SOP..."
        is_match = False
        detected_step = None

        try:
            # ──── STEP 1: Pure Vision Perception ────
            vision_prompt = f"""You are an expert industrial Quality Assurance AI inspecting a factory environment.
{history_str}
Analyze the provided factory video frame step-by-step:
1. INFERENCE: Provide a concise description (around 20 words) analyzing what activity, machinery, tools, vehicle components, robotic actions, or worker operation is happening in this factory scene.

Return STRICTLY a JSON object with this exact key:
{{
  "frame_inference": "<~20 word concise visual description of factory scene>"
}}
"""
            vision_resp = await asyncio.to_thread(
                http_session.post,
                OLLAMA_URL,
                json={
                    "model": MODEL_NAME,
                    "prompt": vision_prompt,
                    "images": [vlm_b64],
                    "stream": False,
                    "options": {
                        "temperature": 0.05,
                        "num_predict": 100,
                        "num_gpu": 99,
                    },
                    "keep_alive": "30m"
                },
                timeout=30,
            )
            
            if vision_resp.status_code == 200:
                raw_vision_response = vision_resp.json().get("response", "").strip()
                ai_vision_resp = parse_ai_json(raw_vision_response)
                frame_inference = str(ai_vision_resp.get("frame_inference", raw_vision_response)).strip()
                
                # ──── STEP 2: Pure Text Logic ────
                logic_prompt = f"""You are an expert industrial Quality Assurance AI evaluating SOP compliance.

FACTORY INFERENCE (Visual Description of Scene):
"{frame_inference}"

TARGET EXPECTED SOP STEP:
"{current_sop_step_text}"

UPCOMING CANDIDATE SOP STEPS:
{candidate_steps_text}

Compare the factory frame inference against the target SOP step and upcoming steps.
CRITICAL MATCHING RULE: Determine whether the process described in the SOP step is happening in the scene based ONLY on the FACTORY INFERENCE text provided above. Mark it as a match (is_match: true) if the process described in the SOP is actively happening (whether fully occurring, partially underway, or if any core action/tool/sub-process involved in that SOP step is present in the inference description).

Return STRICTLY a JSON object with these exact keys:
{{
  "comparison_result": "<Detailed explanation comparing frame inference against target SOP step, evaluating whether the process or sub-process involved is happening>",
  "is_match": true or false,
  "matched_step_number": <int step number if matched (e.g. {current_step_index+1}) or null>
}}
"""
                logic_resp = await asyncio.to_thread(
                    http_session.post,
                    OLLAMA_URL,
                    json={
                        "model": MODEL_NAME,
                        "prompt": logic_prompt,
                        # NO IMAGES HERE! Pure text reasoning.
                        "stream": False,
                        "options": {
                            "temperature": 0.05,
                            "num_predict": 250,
                            "num_gpu": 99,
                        },
                        "keep_alive": "30m"
                    },
                    timeout=30,
                )

                if logic_resp.status_code == 200:
                    raw_logic_response = logic_resp.json().get("response", "").strip()
                    ai_logic_resp = parse_ai_json(raw_logic_response)
                    
                    comparison_result = str(ai_logic_resp.get("comparison_result", "Comparison completed.")).strip()
                    
                    raw_match = ai_logic_resp.get("is_match", False)
                    if isinstance(raw_match, str):
                        is_match = raw_match.lower().strip() == "true"
                    else:
                        is_match = bool(raw_match)
                        
                    raw_step = ai_logic_resp.get("matched_step_number")
                    if is_match:
                        if raw_step is not None:
                            try:
                                step_int = int(raw_step)
                                if (current_step_index + 1) <= step_int <= end_idx:
                                    detected_step = step_int
                                else:
                                    detected_step = current_step_index + 1
                            except (ValueError, TypeError):
                                detected_step = current_step_index + 1
                        else:
                            detected_step = current_step_index + 1
                    else:
                        detected_step = None

                prev_history.append(f"Inference: {frame_inference[:200]} | Match: {detected_step or 'None'}")
                if len(prev_history) > 5:
                    prev_history.pop(0)

                safe_print("=" * 70)
                safe_print(f"[1. FACTORY INFERENCE] : {frame_inference}")
                safe_print(f"[2. TARGET SOP STEP  ] : {current_sop_text}")
                safe_print(f"[3. COMPARISON RESULT] : {comparison_result}")
                safe_print(f"[RESULT STATUS       ] : {'✔ MATCH' if is_match else '⏸ NO MATCH'} | Detected Step: {detected_step}")
                safe_print("=" * 70)
            else:
                safe_print(f"[AI ERROR] Vision Call Failed: {vision_resp.status_code}")

        except Exception as e:
            safe_print(f"[AI ERROR] Inference exception: {e}")

        elapsed_ms = round((time.perf_counter() - start_t) * 1000)

        # State Machine Evaluation
        try:
            is_valid_work = detected_step is not None

            decision_text = f"⏸ NO MATCH: Waiting for Step {current_step_index+1}"
            
            if is_valid_work:
                candidate_step_idx = detected_step - 1
                decision_text = f"✔ MATCH: Step {candidate_step_idx+1} Verified!"
                safe_print(f"[STATE MACHINE] Verified Step {candidate_step_idx+1}")
            else:
                candidate_step_idx = None

            skipped_sops = [f"Step {s+1} (Skipped): {sop_steps[s]}" for s in range(current_step_index) if s not in verified_steps]
            next_sops = [f"Step {s+1}: {sop_steps[s]}" for s in range(current_step_index, end_idx)]
            sops_list = skipped_sops + next_sops
            
            # Broadcast WebSocket frame update
            await ws.send_json({
                "type": "FRAME_UPDATE",
                "image_b64": display_b64,
                "inference": frame_inference,
                "current_sop": current_sop_text,
                "comparison": comparison_result,
                "is_match": is_match,
                "decision": decision_text,
                "sops_under_consideration": sops_list,
                "elapsed_ms": elapsed_ms
            })

            # Process Verified Logic
            if is_valid_work:
                # Always advance to current step index when matched — simplified, unambiguous
                confirmed_step_idx = current_step_index if detected_step == current_step_index + 1 else candidate_step_idx
                
                if confirmed_step_idx > current_step_index:
                    skipped = [s for s in range(current_step_index, confirmed_step_idx) if s not in verified_steps]
                    if skipped:
                        await ws.send_json({
                            "type": "STEPS_SKIPPED",
                            "skipped_indices": skipped
                        })
                        safe_print(f"[SYSTEM] Skipped Steps: {[s+1 for s in skipped]}")

                await ws.send_json({
                    "type": "STEP_VERIFIED",
                    "step_index": confirmed_step_idx,
                    "step_name": sop_steps[confirmed_step_idx],
                    "image_b64": display_b64,
                    "summary": frame_inference
                })
                safe_print(f"[STATE VERIFIED] Step {confirmed_step_idx+1}: {sop_steps[confirmed_step_idx]}")
                
                verified_steps.add(confirmed_step_idx)
                current_step_index = max(current_step_index, confirmed_step_idx + 1)
                candidate_step_idx = None

        except Exception:
            break

        if not is_live:
            t += interval
        else:
            for _ in range(int(fps * interval)):
                cap.grab()
            await asyncio.sleep(interval)

    cap.release()
    try:
        await ws.send_json({"type": "SCAN_COMPLETE"})
    except Exception:
        pass

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

