# Motion Detector Security Camera

**Computer vision · MOG2 background subtraction · Event-driven recording**

[![Host checks](https://github.com/Relvixx/Motion_Detector_Security_Camera/actions/workflows/checks.yml/badge.svg)](https://github.com/Relvixx/Motion_Detector_Security_Camera/actions/workflows/checks.yml)

A local webcam-based motion detection project by **Rahul Chaudhari**. It highlights qualifying movement regions, records one annotated snapshot per motion episode, and appends a structured event log. This is an educational computer vision prototype, not an intruder-identification system or a certified security device.

**[View the original demonstration GIF](GIF.gif)** (63 MB, recorded before the event-state improvement). The original media is preserved without forcing a large download in the README.

## System architecture

```mermaid
flowchart LR
    A["Webcam frame"] --> B["MOG2 background model"]
    B --> C["Threshold + dilation"]
    C --> D["Contour-area filter"]
    D --> E["Boxes + motion flag"]
    E --> F["Event gate"]
    E --> G["Annotated feed + mask"]
    F -->|"New onset"| H["JPEG snapshot"]
    F -->|"New onset"| I["Append CSV outcome"]
```

| Stage | Configuration |
|---|---|
| Background subtraction | MOG2: history 100, variance threshold 40, shadow detection enabled |
| Binary foreground | Threshold 254 suppresses the standard 127-valued shadow mask |
| Morphology | 5 × 5 dilation kernel, 2 iterations |
| Motion candidate | External contour area greater than the configured threshold (default 1,000 px²) |

The detector uses classical image processing, not a trained object-recognition model. It does not determine whether a moving object is a person or an intruder.

## Event-state engineering

The first prototype used a motion flag that never reset. Consequently, subsequent motion episodes were not recorded. The current version separates frame detection from episode tracking and fixes the reset behavior.

```mermaid
stateDiagram-v2
    [*] --> Warmup
    Warmup --> Ready: initial frames elapsed
    Ready --> Active: qualifying motion / record once
    Active --> Active: motion continues or brief clear gap
    Active --> Ready: configured consecutive clear frames
```

- **Warm-up:** the first 60 frames contribute to the background model but cannot trigger recordings.
- **Onset:** immediately save the current annotated frame and log one event (no blocking one-second sleep).
- **Re-arm:** five consecutive clear frames by default; brief gaps do not produce duplicate captures.
- **Persistence:** preserve existing CSV events across launches; each snapshot uses a UTC timestamp and a unique filename.
- **Failure handling:** report an unsuccessful JPEG write as `snapshot_failed` rather than claiming that an image exists.

The warm-up and clear-frame counts depend on the actual camera frame rate; they are not time guarantees.

## Run locally

Prerequisites: Python 3.12 recommended, a desktop display, and an available webcam. The application runs locally with no external service.

```bash
git clone https://github.com/Relvixx/Motion_Detector_Security_Camera.git
cd Motion_Detector_Security_Camera

python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python motion_ditector_security_camara.py
```

On Windows, use the virtual environment's `.venv\Scripts\python.exe` instead.

Exit with Q, Esc or Ctrl+C. The annotated camera view and cleaned mask are displayed in separate windows.

### Optional configuration

```bash
.venv/bin/python motion_ditector_security_camara.py --help

.venv/bin/python motion_ditector_security_camara.py \
  --camera 1 --min-area 1500 --clear-frames 8 \
  --warmup-frames 60 --output-dir runtime
```

| Option | Default | Purpose |
|---|---:|---|
| `--camera` | 0 | Webcam device index |
| `--min-area` | 1000 | Minimum contour-area threshold (px², strict greater-than) |
| `--clear-frames` | 5 | Consecutive clear frames to re-arm |
| `--warmup-frames` | 60 | Initial frames excluded from event capture |
| `--output-dir` | runtime | Local directory for generated data |

### Local event output

```text
runtime/
├── motion_<UTC timestamp>_<unique id>.jpg
└── security_log.csv
```

The new CSV uses `timestamp_utc,status,snapshot`. Logged statuses are `motion_started` and `snapshot_failed`. An older CSV with a different schema is not overwritten; choose a separate output directory.

Generated images and logs are deliberately ignored by Git. Use a camera only where you have permission, and avoid publishing private recordings.

## Automated verification

```bash
.venv/bin/python -m unittest discover -s tests -v
```

| Test coverage | Method |
|---|---|
| Onset, continuous motion, re-arm, transient gaps and warm-up | Deterministic frame-flag sequences |
| JPEG-write outcome, log append, unique filenames and incompatible log protection | Temporary local directory and injected image writer |
| Configuration | CLI argument parsing |
| Shadow rejection, qualifying contour and small-region filtering | Synthetic masks with real OpenCV operations |

The host test workflow installs the headless OpenCV distribution at the same version as the desktop requirement. It does not open a webcam or GUI. See the [workflow results](https://github.com/Relvixx/Motion_Detector_Security_Camera/actions/workflows/checks.yml) for current test status.

A fresh live-camera verification of the revised code is still pending. The earlier demonstration is evidence of the original prototype, not a benchmark of the new event-state logic.

## Engineering limitations

- MOG2 can respond to illumination changes, background motion and initial adaptation.
- Frame-rate-dependent thresholds, camera stability and performance are not quantified.
- Event recording is single-camera, single-process and local-only.
- No motion-stop duration, alerting, person identification or automatic storage retention is implemented.
- Long-running sessions may consume disk space; monitor and manage generated files locally.

## Repository layout

```text
motion_ditector_security_camara.py  # Webcam processing and CLI
motion_events.py                   # Testable event gate and recorder
tests/                             # Host and synthetic-mask checks
requirements.txt                   # Desktop dependency versions
GIF.gif                            # Earlier prototype demonstration
.github/workflows/checks.yml       # Automated host checks
```

## Author

**Rahul Chaudhari** · B.Tech, Automation and Robotics

Project-wide license selection is pending; no license is asserted here.
