"""Local OpenCV motion detection with one snapshot per motion episode."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys

from motion_events import EventRecorder, MotionEventGate


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def nonnegative_int(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be nonnegative")
    return number


def positive_area(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be finite and positive")
    return number


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=nonnegative_int, default=0)
    parser.add_argument("--min-area", type=positive_area, default=1000.0,
                        help="minimum contour area in pixels squared (default: 1000)")
    parser.add_argument("--clear-frames", type=positive_int, default=5,
                        help="consecutive motion-free frames to re-arm (default: 5)")
    parser.add_argument("--warmup-frames", type=nonnegative_int, default=60,
                        help="initial frames ignored for recording (default: 60)")
    parser.add_argument("--output-dir", type=Path, default=Path("runtime"),
                        help="local directory for snapshots and CSV (default: runtime)")
    return parser.parse_args(argv)


def find_motion(frame, subtractor, kernel, min_area):
    """Return the cleaned foreground mask and boxes for qualifying contours."""
    import cv2

    mask = subtractor.apply(frame)
    _, threshold = cv2.threshold(mask, 254, 255, cv2.THRESH_BINARY)
    clean_mask = cv2.dilate(threshold, kernel, iterations=2)
    contours, _ = cv2.findContours(
        clean_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    boxes = [
        cv2.boundingRect(contour)
        for contour in contours
        if cv2.contourArea(contour) > min_area
    ]
    return clean_mask, boxes


def run(args) -> int:
    import cv2
    import numpy as np

    gate = MotionEventGate(args.clear_frames, args.warmup_frames)
    cap = cv2.VideoCapture(args.camera)

    try:
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open camera index {args.camera}")

        recorder = EventRecorder(args.output_dir)
        subtractor = cv2.createBackgroundSubtractorMOG2(
            history=100, varThreshold=40, detectShadows=True
        )
        kernel = np.ones((5, 5), dtype=np.uint8)
        print(f"Local output: {recorder.directory.resolve()}")

        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                raise RuntimeError("Camera stopped delivering frames")

            clean_mask, boxes = find_motion(
                frame, subtractor, kernel, args.min_area
            )
            warming_up = gate.warming_up

            for x, y, w, h in boxes:
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                cv2.putText(frame, "Motion detected", (x, max(15, y - 10)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

            if gate.update(bool(boxes)):
                snapshot = recorder.record(frame, cv2.imwrite)
                if snapshot:
                    print(f"Motion started: {snapshot.name}")
                else:
                    print("Motion started, but snapshot write failed. See CSV.",
                          file=sys.stderr)

            if warming_up:
                cv2.putText(frame, "Background warm-up (recording disabled)",
                            (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                            (0, 255, 255), 2)

            cv2.imshow("Security Camera", frame)
            cv2.imshow("Clean Solid Mask", clean_mask)
            if (cv2.waitKey(1) & 0xFF) in (ord("q"), 27):
                return 0

    except cv2.error as error:
        raise RuntimeError(f"OpenCV error: {error}") from error
    finally:
        cap.release()
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        return run(args)
    except KeyboardInterrupt:
        return 0
    except ModuleNotFoundError as error:
        print(f"Missing dependency: {error}. Install requirements.txt.",
              file=sys.stderr)
        return 1
    except (RuntimeError, OSError, ValueError) as error:
        print(f"Motion detector: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
