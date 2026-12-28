import csv
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from motion_events import EventRecorder, MotionEventGate
from motion_ditector_security_camara import parse_args


class GateTests(unittest.TestCase):
    def test_first_event_only_once_during_continuous_motion(self):
        gate = MotionEventGate(clear_frames=3, warmup_frames=0)
        self.assertEqual([gate.update(v) for v in (True, True, True)],
                         [True, False, False])

    def test_rearms_after_exact_clear_threshold(self):
        gate = MotionEventGate(clear_frames=3, warmup_frames=0)
        sequence = [True, False, False, False, True]
        self.assertEqual([gate.update(v) for v in sequence],
                         [True, False, False, False, True])

    def test_brief_loss_does_not_create_duplicate(self):
        gate = MotionEventGate(clear_frames=3, warmup_frames=0)
        sequence = [True, False, False, True, False, False, True]
        self.assertEqual(sum(gate.update(v) for v in sequence), 1)

    def test_initial_no_motion_is_not_an_event(self):
        gate = MotionEventGate(warmup_frames=0)
        self.assertFalse(any(gate.update(False) for _ in range(50)))
        self.assertTrue(gate.update(True))

    def test_warmup_ignores_motion(self):
        gate = MotionEventGate(warmup_frames=3)
        self.assertTrue(gate.warming_up)
        self.assertFalse(any(gate.update(True) for _ in range(3)))
        self.assertFalse(gate.warming_up)
        self.assertTrue(gate.update(True))

    def test_invalid_configuration(self):
        for kwargs in ({"clear_frames": 0}, {"clear_frames": 1.5},
                       {"warmup_frames": -1}, {"warmup_frames": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                MotionEventGate(**kwargs)


class RecorderTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.instant = datetime(2026, 12, 28, tzinfo=timezone.utc)

    @staticmethod
    def save(filename, frame):
        Path(filename).write_bytes(frame)
        return True

    def read_rows(self):
        with (self.root / "security_log.csv").open(newline="") as stream:
            return list(csv.DictReader(stream))

    def test_snapshot_and_csv_record(self):
        recorder = EventRecorder(self.root)
        snapshot = recorder.record(b"test", self.save, self.instant)
        self.assertEqual(snapshot.read_bytes(), b"test")
        self.assertEqual(self.read_rows(), [{
            "timestamp_utc": "2026-12-28T00:00:00.000+00:00",
            "status": "motion_started",
            "snapshot": snapshot.name,
        }])

    def test_log_is_appended_and_names_do_not_collide(self):
        first = EventRecorder(self.root).record(b"1", self.save, self.instant)
        second = EventRecorder(self.root).record(b"2", self.save, self.instant)
        self.assertNotEqual(first, second)
        self.assertEqual(len(self.read_rows()), 2)
        self.assertEqual(first.read_bytes(), b"1")
        self.assertEqual(second.read_bytes(), b"2")

    def test_failed_write_is_reported(self):
        recorder = EventRecorder(self.root)
        self.assertIsNone(recorder.record(b"x", lambda *_: False, self.instant))
        self.assertEqual(self.read_rows()[0]["status"], "snapshot_failed")
        self.assertEqual(self.read_rows()[0]["snapshot"], "")

    def test_encoder_exception_and_partial_file(self):
        def fail(filename, frame):
            Path(filename).write_bytes(b"partial")
            raise OSError("disk error")
        recorder = EventRecorder(self.root)
        self.assertIsNone(recorder.record(b"x", fail, self.instant))
        self.assertEqual(list(self.root.glob("*.jpg")), [])
        self.assertEqual(self.read_rows()[0]["status"], "snapshot_failed")

    def test_existing_incompatible_log_is_not_overwritten(self):
        log = self.root / "security_log.csv"
        log.write_text("Timestamp,Status\n")
        with self.assertRaises(ValueError):
            EventRecorder(self.root)
        self.assertEqual(log.read_text(), "Timestamp,Status\n")

    def test_two_episodes_produce_exactly_two_rows_and_snapshots(self):
        gate = MotionEventGate(clear_frames=2, warmup_frames=0)
        recorder = EventRecorder(self.root)
        for motion in (True, True, False, True, False, False, True, True):
            if gate.update(motion):
                recorder.record(b"frame", self.save, self.instant)
        self.assertEqual(len(self.read_rows()), 2)
        self.assertEqual(len(list(self.root.glob("*.jpg"))), 2)

    def test_timezone_is_required(self):
        with self.assertRaises(ValueError):
            EventRecorder(self.root).record(
                b"x", self.save, datetime(2026, 12, 28)
            )


class ArgumentTests(unittest.TestCase):
    def test_defaults(self):
        args = parse_args([])
        self.assertEqual(args.camera, 0)
        self.assertEqual(args.clear_frames, 5)
        self.assertEqual(args.warmup_frames, 60)
        self.assertEqual(args.output_dir, Path("runtime"))

    def test_nondefault_values(self):
        args = parse_args(["--camera", "1", "--clear-frames", "2",
                           "--warmup-frames", "0", "--min-area", "200"])
        self.assertEqual((args.camera, args.clear_frames, args.warmup_frames,
                          args.min_area), (1, 2, 0, 200.0))
