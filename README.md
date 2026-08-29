# 🏭 SOP Semantic Compliance Engine
> **Real-Time Industrial Sequence Verification & Standard Operating Procedure (SOP) Auditing Powered by Decoupled Vision-Language Reasoning.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.1%2B-EE4C2C.svg?logo=pytorch&logoColor=white)](https://pytorch.org)
[![Ollama](https://img.shields.io/badge/Ollama-Local%20VLM-black.svg?logo=ollama&logoColor=white)](https://ollama.com)
[![Qwen2.5-VL](https://img.shields.io/badge/Model-Qwen2.5--VL-8A2BE2.svg)](https://github.com/QwenLM/Qwen2.5-VL)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.9%2B-5C3EE8.svg?logo=opencv&logoColor=white)](https://opencv.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## 📌 Overview

The **SOP Semantic Compliance Engine** is a grounded, real-time computer vision system designed to monitor, verify, and audit complex industrial and manufacturing workflows. 

Traditional computer vision approaches (e.g. rigid bounding-box object detectors or heuristic action classifiers) struggle with diverse factory environments, complex hand-tool interactions, and multi-step temporal dependencies. Conversely, monolithic Vision-Language Models (VLMs) suffer from **Confirmation Bias** (hallucinating expected actions) and **Reasoning Collapse** when forced to process high-resolution frames and complex logic checklists simultaneously.

This project solves this with a **Decoupled Perception-Reasoning Pipeline** backed by **Temporal Short-Term Memory** and an **Adaptive Lookahead State Machine**, enabling robust zero-shot verification on local hardware (from 6GB RTX 3050 GPUs up to high-end enterprise rigs).

---

## 🚀 Key Architectural Innovations

`
                                  VIDEO STREAM / WEBCAM
                                            │
                                            ▼
                             ┌───────────────────────────────┐
                             │    OpenCV Ingestion Engine    │
                             │   - Frame Deduplication Score │
                             │   - Dynamic Token Scaling     │
                             └──────────────┬────────────────┘
                                            │
                                            ▼
                             ┌───────────────────────────────┐
                             │  Stage 1: Perception Agent    │  ◄── Injects Rolling 3-Frame
                             │  (Pure Vision VLM - Eyes)   │      Temporal History
                             │  Output: Objective Description│
                             └──────────────┬────────────────┘
                                            │
                                            ▼
                             ┌───────────────────────────────┐
                             │   Stage 2: Reasoning Agent    │  ◄── Candidate SOP Tasks
                             │  (Pure Logic LLM - Brain)   │      (3-Step Lookahead Window)
                             │  Output: Boolean Match + ID   │
                             └──────────────┬────────────────┘
                                            │
                                            ▼
                             ┌───────────────────────────────┐
                             │   Adaptive State Machine      │
                             │  - Skip Detection & Tol.      │
                             │  - Strict Sequence Auditing   │
                             └──────────────┬────────────────┘
                                            │
                                            ▼
                             ┌───────────────────────────────┐
                             │   FastAPI WebSocket Server    │
                             │  - Real-time Glassmorphic UI  │
                             │  - Live Step Checklist & Logs │
                             └───────────────────────────────┘
`

### 1. 👁️ Stage 1: Pure Visual Perception (The Eyes)
- The visual frame is passed to the VLM with **zero knowledge** of the SOP checklist.
- The model is prompted only to produce an objective, concise description of the physical actions, machinery, and workpiece states taking place in the factory scene.
- **Benefit:** Completely eliminates *Confirmation Bias* and prevents the VLM from hallucinating actions just because they appear in the SOP prompt.

### 2. 🧠 Stage 2: Pure Text Logic (The Brain)
- The objective description from Stage 1 is redirected to an LLM logic evaluator (with the video frame discarded).
- The reasoning agent evaluates whether the extracted action semantically matches the active candidate SOP step.
- **Benefit:** Decouples pixel processing from logical deduction, preventing small parameter models (e.g. 3B/7B) from suffering reasoning collapse.

### 3. ⏳ Sliding-Window Temporal Memory
- Maintains a rolling history of the last 3 inferences.
- Injected into subsequent frames to provide action continuity, preventing the system from treating continuous video as disconnected, amnesiac snapshot images.

### 4. 🔄 Adaptive Lookahead State Machine
- Utilizes a 3-step candidate lookahead window.
- If an operator safely executes steps out of order or bypasses an optional sub-task, the engine detects the advancement, marks skipped steps appropriately, and maintains workflow integrity without stalling.

### 5. ⚡ Edge GPU Memory Optimization
- Fine-tuned for consumer edge hardware (RTX 3050 6GB VRAM / 12GB RAM):
  - Clamped KV context cache (
um_ctx: 2048) to eliminate VRAM blowout.
  - Dynamic resolution normalization (VLM_WIDTH: 768px) reducing vision tokens by >50%.
  - High-efficiency JPEG compression streaming.

---

## 🖥️ User Interface & Dashboard

The dashboard provides a real-time command center:
- **Live Video Monitor:** Real-time stream with active frame inspection overlays.
- **Dynamic SOP Checklist:** Live visual progress indicator tracking Pending, In-Progress, Verified, and Skipped steps.
- **Grounded Semantic Log:** Live telemetry displaying Stage 1 Perception output, Target SOP step under consideration, and Stage 2 Reasoning decisions.
- **Custom SOP Editor:** Upload custom video recordings or stream directly from an industrial USB/RTSP webcam, with instant SOP definition editing.

---

## 📂 Repository Structure

`
├── server.py                        # Primary FastAPI server, WebSocket hub, & 2-Stage Engine
├── sop_scanner.py                   # Standalone CLI testing and video validation tool
├── requirements.txt                 # Production dependencies
├── .gitignore                       # Clean Git configuration for AI/media projects
├── static/                          # Frontend Dashboard
│   ├── index.html                   # Cyberpunk glassmorphic dashboard layout
│   ├── app.js                       # WebSocket client & dynamic state UI renderer
│   └── style.css                    # Industrial dark-mode UI styling
├── docs/                            # Whitepapers & Architectural Reports
│   ├── system_architecture_report.md# Complete end-to-end technical report
│   ├── industry_readiness_whitepaper.md # Industrial deployment analysis
│   ├── comprehensive_system_report.md   # Initial benchmark report
│   ├── Atsuya-PS1P1.pdf             # Problem specification document
│   └── MonitorVLM-v2_A_Deployed_Vision-Language_Framework.pdf # Research foundation
└── tests/                           # Unit & Integration Tests
    ├── test_frame.py                # Frame extraction & encoding test
    ├── test_json.py                 # JSON parser resilience test
    ├── test_ollama.py               # Ollama endpoint latency test
    └── test_frame.jpg               # Sample industrial test frame
`

---

## 🛠️ Installation & Setup

### 1. Prerequisites
- **Python:** 3.10 or higher
- **NVIDIA GPU:** CUDA-compatible GPU (4GB+ VRAM recommended)
- **Ollama:** Installed and running locally ([ollama.com](https://ollama.com))

### 2. Pull the Vision-Language Model
`ash
# Pull the lightweight Qwen2.5-VL 3B model (optimal for 6GB VRAM)
ollama pull qwen2.5vl:3b

# Or pull the 7B variant if running on 16GB+ VRAM (RTX 4080/4090)
ollama pull qwen2.5-vl:7b
`

### 3. Clone & Install Dependencies
`ash
git clone https://github.com/Adsu4/sop-semantic-compliance.git
cd sop-semantic-compliance

python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
`

### 4. Launch the Server
`ash
python server.py
`

### 5. Open Dashboard
Open your browser and navigate to:
`
http://localhost:8000
`

---

## ⚙️ Configuration Parameters (server.py)

| Parameter | Default | Description |
|---|---|---|
| MODEL_NAME | qwen2.5vl:3b | Target Ollama model (qwen2.5vl:3b or qwen2.5vl:7b) |
| 
um_ctx | 2048 | Context window size (optimized to prevent VRAM overflow) |
| VLM_WIDTH | 768 | Width for downscaling VLM inference frames |
| JPEG_QUALITY_VLM | 85 | Compression quality for model image payload |
| FRAME_DIFF_THRESHOLD | 1.5 | Threshold for skipping visually static/frozen frames |
| MAX_MISSES_BEFORE_SKIP| 50 | Number of consecutive misses before automatic step advance |

---

## 📄 License
This project is open-source under the [MIT License](LICENSE).
