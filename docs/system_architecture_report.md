# SOP Semantic Compliance Engine: System Architecture Report

This report outlines the complete end-to-end architecture and operational flow of the Grounded Semantic Engine, detailing how video feeds are analyzed to strictly verify Standard Operating Procedure (SOP) compliance.

---

## 1. High-Level Overview
The system is designed to monitor a live webcam or recorded video feed of an industrial process. It uses a **Decoupled Perception-Reasoning Pipeline** powered by `Qwen2.5-VL:7B` to analyze the video frame-by-frame, understand the temporal flow of actions, and robustly verify whether a worker is successfully following a strict sequence of SOP tasks.

The system consists of:
- **Frontend Dashboard:** A web UI that displays the live feed, the SOP progress checklist, and a real-time semantic logging feed.
- **FastAPI Backend:** A Python server running `uvicorn` that manages video ingestion, AI inference, and state machine logic via WebSockets.
- **Ollama AI Engine:** A local inference server running `Qwen2.5-VL:7B` for both Vision-Language (VLM) and pure Large Language Model (LLM) tasks.

---

## 2. The Core Processing Loop

When a scan is initiated, the backend launches an asynchronous processing loop (`run_semantic_scan`). The loop operates on a set interval (e.g., every 1.5 seconds) and performs the following sequential pipeline for each frame:

### A. Frame Ingestion & Optimization
1. **Extraction:** A frame is captured from the video source using OpenCV.
2. **Deduplication:** To save expensive GPU processing time, the system computes a difference score between the current frame and the previous frame. If the frame is visually identical (below a threshold), it skips AI processing and immediately moves to the next interval.
3. **Encoding:** The frame is resized to a lower resolution optimized for VLM inference (768px width) and encoded to base64.

### B. Context & State Construction
Before asking the AI to analyze the frame, the engine builds the necessary context:
1. **SOP Lookahead:** The engine identifies the `current_step_index`. To prevent the system from stalling if a single step is visually ambiguous or physically skipped by the worker, it grabs the current step and the next 2 steps (a 3-step lookahead window).
2. **Temporal Memory:** The engine retrieves the `recent_history`—a rolling list of the 1-sentence visual summaries generated from the last 3 processed frames. This gives the AI crucial "short-term memory" so it understands the continuous flow of action rather than treating each frame as an isolated, amnesiac image.

---

## 3. The Two-Step Decoupled AI Pipeline
To prevent the small 7B model from suffering from "Confirmation Bias" (hallucinating visual evidence to match the text it is told to look for) and "Reasoning Collapse" (failing to simultaneously do heavy vision processing and complex logic), the inference is split into two distinct, decoupled calls:

### Step 1: Pure Vision Perception (The "Eyes")
- **Input:** The base64 encoded image, the Temporal Memory (recent context), and a strict prompt.
- **Prompt:** *"You are an industrial monitor... Describe exactly what action the worker or machine is actively performing in this single frame in one clear sentence."*
- **Crucial Detail:** This step has **zero knowledge** of the SOP tasks. It is impossible for it to hallucinate an SOP action because it doesn't know what the SOP is.
- **Output:** A raw, unbiased text string (e.g., *"A worker uses tongs to hold and move a glowing yellow metal ring."*)

### Step 2: Pure Text Logic (The "Brain")
- **Input:** The unbiased visual description generated in Step 1, and the 3 Candidate SOP tasks. (The image is explicitly **discarded** and not sent in this call).
- **Prompt:** *"Based ONLY on the visual description above, answer: Is at least one of these exact candidate tasks actively taking place? If true, which step number is it?"*
- **Output:** A strict JSON boolean response `{"is_match": true/false, "matched_step_number": <int>}`. 

By separating these concerns, the AI's logic engine is not distracted by pixels, and its vision engine is not biased by expectations.

---

## 4. The State Machine & UI Updates
Once the logic step returns a decision, the state machine evaluates the result:

1. **Wait State:** If `is_match` is false, the engine does nothing and waits for the next frame.
2. **Verification & Progression:** If `is_match` is true, the engine reads the `matched_step_number`. 
3. **Skipping Logic:** If the matched step is ahead of the `current_step_index`, the engine realizes the worker skipped steps. It marks the intermediate steps as `[Skipped]` and verifies the matched step.
4. **History Update:** The visual description from Step 1 is appended to the `recent_history` queue.
5. **WebSocket Broadcast:** The backend fires a WebSocket message to the frontend containing the image, the visual description, the decision, and any UI updates for the checklist.

The loop repeats until all steps in the SOP are verified or the video ends.
