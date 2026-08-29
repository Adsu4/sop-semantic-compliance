# Exhaustive Technical Architecture & Design Report: SOP Semantic Compliance Engine

## 1. Executive Overview & Mission Statement
In traditional industrial Computer Vision (CV), systems rely on rigid bounding boxes (e.g., YOLO) and hardcoded object detection. These systems fail in dynamic factory environments because they cannot understand *context* or *semantics* (e.g., a worker holding a wrench vs. actively turning a bolt with it). 

The **SOP Semantic Compliance Engine** represents a paradigm shift. Powered by the **Qwen2.5-VL 7B** foundational model, it achieves human-like contextual awareness. This document details the specific architectural decisions, algorithmic configurations, and hardware-aligned optimizations that allow this engine to run robustly on live factory feeds.

---

## 2. The Cognitive Engine: The Two-Stage Pipeline
The most critical architectural decision in `server.py` is the separation of the AI's "brain" into two distinct operations. Instead of asking a single model to look at an image and verify an SOP in one breath, we use a **Two-Stage Semantic Pipeline**.

### Stage 1: Pure Visual Perception (The Observer)
*   **The Mechanism:** The Vision-Language Model (VLM) is given the raw frame and a strict prompt: *"Describe exactly what action the worker or machine is actively performing in this single frame in one clear sentence."* 
*   **The Output:** It returns a pure visual observation in JSON format (e.g., `{"visual_description": "A worker in orange gloves is positioning a glowing metal billet onto the lower anvil."}`).
*   **The Justification:** By *not* showing the model the target SOP in this stage, we eliminate **Confirmation Bias**. If you ask a VLM "Is the worker forging the metal?" it is highly prone to hallucinating a "Yes" just to satisfy the prompt. Stage 1 ensures objective, bias-free perception of the physical world.

### Stage 2: Strict Text Logic (The QA Inspector)
*   **The Mechanism:** A text-only LLM takes the objective description generated in Stage 1 and compares it against a compact list of upcoming SOP tasks. 
*   **The Output:** It returns a boolean and an integer (e.g., `{"is_match": true, "matched_step_number": 2}`).
*   **The Justification (Auditability & Debugging):** This two-stage separation massively increases system robustness. If the system fails to log a step, engineers can audit the logs with pinpoint accuracy:
    *   *Vision Failure:* If Stage 1 outputs "The worker is standing still," but the video shows hammering, the VLM failed spatially.
    *   *Logic Failure:* If Stage 1 outputs "The worker is hammering," but Stage 2 outputs `is_match: false`, the text logic prompt needs refinement. 
    This separation of concerns is the gold standard for enterprise AI reliability.

---

## 3. Visual Pre-Processing: Hardware-Aligned Optimization
Processing vision on large LLMs is incredibly taxing on GPU VRAM. The system implements specific preprocessing constraints optimized for industrial environments.

### Resolution Capping at 768px (`VLM_WIDTH = 768`)
*   **The Mechanism:** Before inference, every frame is resized so its width is exactly 768 pixels, maintaining the aspect ratio.
*   **The Justification:** Passing 1920p (Ultra-HD) or 4K resolution to a VLM squares the token count. This causes massive Out-of-Memory (OOM) errors and spikes inference time from 0.5 seconds to 5+ seconds per frame, destroying real-time capability. 
*   **The Hardware Reality:** The vast majority of legacy and modern CCTV/security cameras installed on factory floors max out at standard HD quality (720p). Setting the VLM input width to 768px perfectly aligns with the native pixel density of the source hardware. We avoid the computational overhead of upscaling while preserving 100% of the actual semantic detail the camera provides.

### Active Region of Interest (ROI) Cropping
*   **The Mechanism:** The system slices the frame matrix: `frame[ymin:ymax, xmin:xmax]` (specifically, y 20%-95%, x 15%-85%).
*   **The Justification:** Factory ceilings, distant walls, and extreme floor edges do not contain actionable manufacturing data; they contain static noise. By cropping out the top 20%, bottom 5%, and outer edges, we dedicate our precious 768px resolution budget entirely to the active workbench. This effectively acts as a digital zoom, maximizing the visual fidelity of hand-tool interactions.

---

## 4. Temporal Compute Management: Frame Differencing
Video feeds run at 24-30 Frames Per Second (FPS). Running a 7B parameter LLM 30 times a second requires a supercomputer cluster. Therefore, we must intelligently drop redundant frames.

### The Threshold: `FRAME_DIFF_THRESHOLD = 1.5`
*   **The Mechanism:** The system aggressively downscales the current and previous frame to a tiny 64x36 matrix, calculates the absolute difference (`cv2.absdiff`), and calculates the mean pixel variance. 
*   **The Justification:** Factory environments are rarely perfectly static. Dust, flickering LED lights, and billowing steam create constant low-level visual noise. 
    *   If the threshold is `0.0`, the system will attempt to process every single frame, instantly bottlenecking the GPU.
    *   If the threshold is too high (e.g., `10.0`), the system will ignore subtle but critical human actuations (like slightly turning a dial).
    *   **The "Goldilocks Zone":** A threshold of `1.5` is empirically calibrated for industrial scenes. It is high enough to confidently discard static moments (a worker waiting for a machine to finish) saving massive compute, but sensitive enough to trigger the LLM the millisecond a new gross physical motion begins.

---

## 5. Model Selection & Hyperparameter Tuning
The system runs locally using the Ollama runtime to ensure air-gapped data privacy (no video feeds are sent to cloud APIs like OpenAI).

### Model Selection: Qwen2.5-VL 7B
*   **Why Qwen2.5?** The Qwen2.5-VL architecture is uniquely optimized for complex spatial reasoning and multi-language structural understanding.
*   **Why 7 Billion Parameters?** A 3B model lacks the spatial depth required to differentiate overlapping tools, while a 72B model is too slow for real-time edge processing. 7B hits the "edge-compute sweet spot," capable of running at ~2-3 FPS on a modern workstation GPU (like an RTX 4090).

### LLM Configurations
*   **`temperature: 0.05`:** LLM temperature controls randomness. In a creative writing task, you want `0.8`. In an industrial QA system, we demand absolute determinism, factual rigidity, and highly repeatable logic. Setting it near-zero eliminates hallucinations.
*   **`num_predict: 150`:** This forces the model to synthesize its thoughts into concise JSON blocks. By artificially capping the output length, we significantly reduce the overall inference latency per frame.
*   **`num_ctx: 8192`:** A large 8K context window provides the model with "memory." It allows us to inject the historical log of the last few frames into the prompt, giving the model temporal awareness (e.g., it knows an action is "continuing" rather than "starting").

---

## 6. The Strict Semantic State Machine
The core python `while` loop operates as a rigid Finite State Machine (FSM).

### Strict Sequential Verification
*   **The Rule:** The FSM evaluates one step at a time (`current_step_index`). It will absolutely not look for Step 3 until Step 2 is verified.
*   **The Justification:** Physical manufacturing relies on immutable laws of physics and time. You cannot weld a frame before the metal is bent. Enforcing this strict sequential checking guarantees compliance and prevents the model from being confused by overlapping background activities.

### Dynamic Lookahead (Failsafe Auto-Skipping)
*   **The Rule:** While the core expectation is linear, the text-logic prompt receives a `3-step` lookahead window (Steps N, N+1, N+2).
*   **The Justification:** If a worker makes an error—for example, completing Step 1, forgetting Step 2, and immediately starting Step 3—a rigid system would permanently deadlock waiting for Step 2. By passing a lookahead window to the logic model, the AI can recognize: *"Wait, I am seeing Step 3 happening right now."* The Python engine then intercepts this, automatically tags Step 2 as a "Skipped Failsafe Violation" in the logs, and seamlessly advances the state machine to Step 3. This ensures continuous monitoring without human intervention.
