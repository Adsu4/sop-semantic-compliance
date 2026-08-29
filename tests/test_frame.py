import cv2
import requests
import base64

VIDEO_PATH = "car_assembly.mp4"   # change to your video filename
TIMESTAMP_SEC = 10                # grab frame at 10 seconds in

cap = cv2.VideoCapture(VIDEO_PATH)
fps = cap.get(cv2.CAP_PROP_FPS)
cap.set(cv2.CAP_PROP_POS_FRAMES, int(fps * TIMESTAMP_SEC))
ok, frame = cap.read()
cap.release()

if not ok:
    print("Failed to read frame — check VIDEO_PATH and TIMESTAMP_SEC")
    exit()

cv2.imwrite("test_frame.jpg", frame)

with open("test_frame.jpg", "rb") as f:
    img_b64 = base64.b64encode(f.read()).decode("utf-8")

resp = requests.post("http://localhost:11434/api/generate", json={
    "model": "qwen2.5vl:3b",
    "prompt": "Describe what is happening in this factory image in one sentence.",
    "images": [img_b64],
    "stream": False
})

print(resp.json()["response"])
