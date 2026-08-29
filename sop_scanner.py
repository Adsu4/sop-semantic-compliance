import cv2
import requests
import base64
import time
import json
import re

VIDEO_PATH = "uploads/057402917e20.mp4"     # bearing ring hot forging video
SCAN_INTERVAL_SEC = 1.5
TRIM_END_SEC = 0                    # scan the full video — Step 5 happens in the final seconds
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5vl:7b"
REQUEST_TIMEOUT = 30
CONFIDENCE_THRESHOLD = 3             # below this (out of 5), flag for manual review
CONTEXT_WINDOW = 3                   # how many recent steps to feed back as a hint

SOP_STEPS = [
    "Phase 1: Initial Upsetting (Geometric Transformation: Cylinder to Disk) - Scene Composition: The environment is an industrial factory setting with dirt/ash floors. In the foreground is a large, dark-grey hydraulic forging press consisting of a lower flat anvil and a vertically moving upper hammer. Object State: The primary object is a metallic billet in an incandescent state (glowing bright orange/yellow, indicating extreme heat). Its initial geometry is a solid cylinder. Action Sequence: Human operators, using long metal tongs suspended by overhead chains, maneuver the glowing cylinder onto the lower anvil. The upper hammer translates downward repeatedly, applying immense compressive force to the top of the cylinder. Resulting State: The metal undergoes plastic deformation. Its vertical height significantly decreases while its radial diameter expands, transforming the geometry from a tall cylinder into a shorter, wider, solid disk.",
    "Phase 2: Piercing (Geometric Transformation: Solid Disk to Hollow Ring) - Scene Composition: The flattened, glowing disk remains positioned centrally on the anvil. Action Sequence: The operators use tongs to position a separate object—a dark, unheated metal conical punch—directly onto the top center of the glowing disk. The upper hammer descends, striking the punch and driving it completely through the vertical axis of the hot metal. Visual Artifacts: Concurrently, an operator sprays a liquid onto the impact zone. This results in the rapid generation of localized sparks and plumes of white steam due to rapid vaporization. Resulting State: The central mass of the disk is displaced, creating a through-hole. The geometry is now a thick-walled, hollow ring (torus-like or \"donut\" shape).",
    "Phase 3: Mid-Air Transportation (Spatial Translation) - Action Sequence: An operator inserts a long metal pole with a hooked end through the newly formed central hole of the glowing ring. Movement: The heavy ring is hoisted vertically off the anvil, suspended entirely mid-air by the chained pole. The operator physically traverses the factory floor, manually guiding the suspended, incandescent ring to a separate workstation in the background.",
    "Phase 4: Ring Rolling (Geometric Transformation: Expansion and Thinning) - Scene Composition: The new workstation is a large ring rolling machine featuring rotating mechanical components, specifically an inner mandrel and outer circular pressure rollers. Action Sequence: The glowing ring is disengaged from the transport pole and mounted onto the rolling machine, slotting the inner mandrel through its center. The machine activates, and the circular rollers begin to rotate rapidly, continuously squeezing the glowing metal. Visual Artifacts: A continuous stream of coolant liquid is sprayed onto the active rolling area. The interaction between the liquid and the extreme heat of the metal generates massive, billowing clouds of dense white steam that partially obscure the machine and the workpiece. Resulting State: Continuous rotational compression causes the hot metal ring to stretch outward. Its overall outer diameter increases significantly, while its wall thickness decreases. The object maintains its glowing orange state throughout.",
    "Phase 5: Discharge THE RED HOT IRON RING LIKE STRUCTURE forward, rolling INTO A TRACK TOWARDS an open, outdoor dirt yard in the background."
]
NONE_LABEL = "None of the above"

def build_prompt(current_step_text: str, next_step_text: str, frame_history: list, recent_steps: list) -> str:
    """
    Focused binary prompt: does the current frame match the CURRENT step?
    Shows current + next step only — avoids the model drifting to other steps.
    """
    history_text = ""
    if frame_history:
        history_text = "CONTEXT FROM PREVIOUS FRAMES:\n"
        for item in frame_history[-3:]:
            history_text += f"- t-{item['time_diff']}s ago: {item.get('step', 'None')} | {item.get('description', '')}\n"

    recent_line = ""
    if recent_steps:
        recent_line = f"RECENTLY CONFIRMED STEPS: {', '.join(recent_steps[-CONTEXT_WINDOW:])}\n"

    next_hint = f'\nUPCOMING NEXT STEP (for context only, do NOT match this yet):\n"{next_step_text}"' if next_step_text else ""

    prompt = (
        "You are an expert industrial Quality Assurance AI inspecting a factory video frame by frame.\n\n"
        f"{history_text}\n"
        f"{recent_line}\n"
        f'TARGET SOP STEP TO VERIFY:\n"{current_step_text}"\n'
        f"{next_hint}\n\n"
        "INSTRUCTIONS:\n"
        "1. DESCRIPTION: Write a concise description (around 20 words) describing exactly what is visually happening in this frame. "
        "Include machinery state, metal workpiece appearance (glowing, shape, position), worker actions, "
        "tools being used, and any sparks, steam, or liquid spray visible.\n"
        "2. MATCH: Does this frame show the TARGET SOP STEP happening — fully, partially, or any core "
        "sub-action/tool/process of that step actively occurring? Answer YES or NO.\n"
        "3. CONFIDENCE: Rate your confidence 1-5 (5=certain).\n\n"
        "Respond in EXACTLY this format:\n"
        "DESCRIPTION: <~20 word detailed visual analysis>\n"
        "MATCH: <YES or NO>\n"
        "CONFIDENCE: <1-5>"
    )
    return prompt

def describe_frame(frame, current_step_text: str, next_step_text: str, frame_history: list, recent_steps: list):
    """Send a single current frame to Qwen with a focused binary match prompt."""
    ok, buf = cv2.imencode(".jpg", frame)
    image_b64 = base64.b64encode(buf).decode("utf-8")

    prompt = build_prompt(current_step_text, next_step_text, frame_history, recent_steps)

    resp = requests.post(OLLAMA_URL, json={
        "model": MODEL,
        "prompt": prompt,
        "images": [image_b64],
        "stream": False,
        "options": {
            "temperature": 0.05,
            "num_predict": 500
        }
    }, timeout=REQUEST_TIMEOUT)

    return resp.json().get("response", "").strip()

def parse_response(raw_text: str):
    """Parse binary MATCH/NO format response."""
    desc_match = re.search(r"DESCRIPTION:\s*(.*?)(?=MATCH:|$)", raw_text, re.IGNORECASE | re.DOTALL)
    match_match = re.search(r"MATCH:\s*(YES|NO)", raw_text, re.IGNORECASE)
    conf_match = re.search(r"CONFIDENCE:\s*(\d+)", raw_text, re.IGNORECASE)

    description = desc_match.group(1).strip().replace('\n', ' ') if desc_match else raw_text.split('\n')[0]
    is_match = match_match.group(1).strip().upper() == "YES" if match_match else False
    confidence = int(conf_match.group(1)) if conf_match else None

    return description, is_match, confidence

def main():
    cap = cv2.VideoCapture(VIDEO_PATH)
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration_sec = total_frames / fps
    end_sec = duration_sec - TRIM_END_SEC  # TRIM_END_SEC=0 scans the full video

    print(f"Video duration: {duration_sec:.1f}s, scanning up to {end_sec:.1f}s")

    completed_steps = []
    recent_steps = []
    flagged_for_review = []
    log = []

    frame_history = []   # last N frames of metadata for context

    # ── State machine: evaluate one step at a time in order ──
    current_step_index = 0
    total_steps = len(SOP_STEPS)

    t = 0.0
    while t < end_sec and current_step_index < total_steps:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(fps * t))
        ok, frame = cap.read()
        if not ok:
            break

        current_step_text = SOP_STEPS[current_step_index]
        next_step_text = SOP_STEPS[current_step_index + 1] if current_step_index + 1 < total_steps else ""

        start = time.time()
        try:
            raw = describe_frame(frame, current_step_text, next_step_text, frame_history, recent_steps)
        except Exception as e:
            print(f"[{t:.0f}s] ERROR: {e}")
            t += SCAN_INTERVAL_SEC
            continue
        elapsed = time.time() - start

        description, is_match, confidence = parse_response(raw)

        # Update frame history for context
        time_diff = SCAN_INTERVAL_SEC if frame_history else 0
        frame_history.append({
            "t": t,
            "time_diff": time_diff,
            "step": current_step_text[:60],
            "description": description[:200]
        })
        if len(frame_history) > 5:
            frame_history.pop(0)

        status = ""
        if is_match:
            if confidence is not None and confidence < CONFIDENCE_THRESHOLD:
                flagged_for_review.append({"time": t, "step": current_step_text, "confidence": confidence, "description": description, "raw": raw})
                status = f" -> LOW CONFIDENCE ({confidence}/5) — not advancing"
            else:
                completed_steps.append(current_step_text)
                recent_steps.append(current_step_text)
                status = f" -> MATCHED Step {current_step_index+1}! (conf {confidence}/5) Advancing to Step {current_step_index+2}."
                print(f"[{t:5.0f}s] ({elapsed:.1f}s) STEP {current_step_index+1}: MATCH (conf {confidence}) | {description[:80]}")
                print(f"         {status}")
                log.append({"time": t, "step": current_step_text, "is_match": True, "confidence": confidence, "description": description})
                current_step_index += 1
                t += SCAN_INTERVAL_SEC
                continue
        else:
            status = f" -> no match for Step {current_step_index+1} (conf {confidence}/5)"

        print(f"[{t:5.0f}s] ({elapsed:.1f}s) Step {current_step_index+1} WAIT | {description[:80]}{status}")
        log.append({"time": t, "step": current_step_text, "is_match": False, "confidence": confidence, "description": description})

        t += SCAN_INTERVAL_SEC

    cap.release()

    print("\n=== SUMMARY ===")
    total = len(SOP_STEPS)
    done = len(completed_steps)
    print(f"Steps completed: {done}/{total} ({done/total*100:.0f}%)")
    for step_name in SOP_STEPS:
        mark = "\u2713" if step_name in completed_steps else "\u2717"
        print(f"  [{mark}] {step_name[:100]}")

    if flagged_for_review:
        print(f"\n=== FLAGGED FOR MANUAL REVIEW ({len(flagged_for_review)} frames) ===")
        for item in flagged_for_review:
            print(f"  [{item['time']:.0f}s] {item['step'][:60]} (confidence {item['confidence']}/5)")

    with open("scan_log.json", "w") as f:
        json.dump({
            "completed_steps": completed_steps,
            "flagged_for_review": flagged_for_review,
            "full_log": log
        }, f, indent=2)
    print("\nFull log saved to scan_log.json")

if __name__ == "__main__":
    main()