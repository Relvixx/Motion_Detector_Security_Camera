"""Camera-independent motion episode tracking and local event persistence."""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


@dataclass
class MotionEventGate:
    """Emit one onset per episode; re-arm after consecutive clear frames."""

    clear_frames: int = 5
    warmup_frames: int = 60
    active: bool = field(default=False, init=False)
    _quiet: int = field(default=0, init=False)
    _warmup_remaining: int = field(init=False)

    def __post_init__(self) -> None:
        if type(self.clear_frames) is not int or self.clear_frames < 1:
            raise ValueError("clear_frames must be a positive integer")
        if type(self.warmup_frames) is not int or self.warmup_frames < 0:
            raise ValueError("warmup_frames must be a nonnegative integer")
        self._warmup_remaining = self.warmup_frames

    @property
    def warming_up(self) -> bool:
        return self._warmup_remaining > 0

    def update(self, motion: bool) -> bool:
        """Return True only for a new episode that should be recorded."""
        if self._warmup_remaining:
            self._warmup_remaining -= 1
            return False

        if motion:
            self._quiet = 0
            if not self.active:
                self.active = True
                return True
        elif self.active:
            self._quiet += 1
            if self._quiet >= self.clear_frames:
                self.active = False
                self._quiet = 0

        return False


class EventRecorder:
    """Append one CSV record per onset, even if its snapshot fails."""

    HEADER = ("timestamp_utc", "status", "snapshot")

    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.log_path = self.directory / "security_log.csv"
        if self.log_path.exists() and self.log_path.stat().st_size:
            with self.log_path.open("r", newline="", encoding="utf-8") as stream:
                if tuple(next(csv.reader(stream), ())) != self.HEADER:
                    raise ValueError(
                        "Existing CSV has a different header. Choose a new output directory."
                    )

    def record(
        self, frame, save_image, captured_at: datetime | None = None
    ) -> Path | None:
        """Save the current frame and append its outcome to the session log."""
        instant = captured_at or datetime.now(timezone.utc)
        if instant.tzinfo is None or instant.utcoffset() is None:
            raise ValueError("captured_at must be timezone-aware")
        instant = instant.astimezone(timezone.utc)
        filename = (
            f"motion_{instant.strftime('%Y%m%dT%H%M%S_%fZ')}_{uuid4().hex[:8]}.jpg"
        )
        snapshot = self.directory / filename

        try:
            saved = bool(save_image(str(snapshot), frame))
        except Exception:
            # Image encoders can raise or report False. Record either failure.
            saved = False

        if not saved:
            try:
                snapshot.unlink(missing_ok=True)
            except OSError:
                pass

        needs_header = not self.log_path.exists() or self.log_path.stat().st_size == 0
        with self.log_path.open("a", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            if needs_header:
                writer.writerow(self.HEADER)
            writer.writerow((
                instant.isoformat(timespec="milliseconds"),
                "motion_started" if saved else "snapshot_failed",
                filename if saved else "",
            ))

        return snapshot if saved else None
