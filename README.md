# PinchPilot

[العربية](README.ar.md)

A Python program that lets you control your mouse with your hands through a webcam. It uses `mediapipe` for hand tracking, `opencv-python` for the camera, and `pyautogui` to drive the mouse.

## Features

- Move the cursor with your index finger.
- Left click and drag by pinching thumb and index.
- Right click with a short pinch of the other hand.
- Scroll by raising index and middle fingers.
- Two-hand zoom.
- Motion smoothing to reduce cursor jitter.
- Inner frame mapped to the full screen, so you never need to reach the camera edges.
- On-screen status bar showing the current mode, hand count, and pinch values.

## Requirements

- Python 3.9 to 3.11
- A webcam

Install:

```bash
pip install -r requirements.txt
```

## Run

```bash
python PinchPilot.py
```

Press `q` in the camera window to quit.

## How to use

Sit in front of the camera with good lighting and keep your hands in view. The hand on the right side of the window is the control hand (your right hand); the one on the left side is the secondary hand.

| Action | Gesture |
|--------|---------|
| Move cursor | Move your index finger inside the purple frame |
| Left click / drag | Pinch thumb and index on the control hand, keep pinching to drag |
| Right click | Short pinch with your left hand |
| Scroll | Raise index and middle fingers only, then move your hand up or down |
| Zoom | Pinch thumb and index on both hands at once, then move hands apart (zoom in) or together (zoom out) |

Tips:

- For zoom, pinch both hands at roughly the same time; `ZOOM` appears in the window.
- Zoom works via `Ctrl` + mouse wheel, so it fits browsers, maps, and image viewers.
- If hands are not detected, try better lighting or a simpler background.

## Settings

Edit the constants at the top of `PinchPilot.py`:

| Constant | Purpose |
|----------|---------|
| `PROC_W`, `PROC_H` | Processing resolution (default 320x180; lower to 256x144 for speed) |
| `SMOOTHENING` | Smoothing strength (5 to 7) |
| `PINCH_ON`, `PINCH_OFF` | Pinch sensitivity |
| `CLICK_HOLD` | Pinch time before a left click registers |
| `SCROLL_SPEED`, `SCROLL_INVERT` | Scroll speed and direction |
| `ZOOM_SPEED`, `ZOOM_INVERT` | Zoom speed and direction |
| `ZOOM_GRACE` | How long zoom mode survives a momentary hand loss |

## License

MIT
