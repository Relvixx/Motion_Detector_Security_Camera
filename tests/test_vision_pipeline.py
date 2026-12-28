"""Synthetic mask tests: no physical camera or display is opened."""

import unittest

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = np = None

from motion_ditector_security_camara import find_motion


@unittest.skipIf(cv2 is None, "OpenCV/NumPy not installed")
class VisionTests(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((120, 160, 3), dtype=np.uint8)
        self.kernel = np.ones((5, 5), dtype=np.uint8)

    def detect(self, mask):
        class FixedMask:
            def apply(self, _frame):
                return mask.copy()
        return find_motion(self.frame, FixedMask(), self.kernel, 1000)

    def test_shadow_mask_is_rejected(self):
        mask = np.zeros((120, 160), dtype=np.uint8)
        mask[20:80, 20:80] = 127
        cleaned, boxes = self.detect(mask)
        self.assertEqual(boxes, [])
        self.assertEqual(int(cleaned.max()), 0)

    def test_large_foreground_region_is_detected(self):
        mask = np.zeros((120, 160), dtype=np.uint8)
        mask[30:80, 40:90] = 255
        _, boxes = self.detect(mask)
        self.assertEqual(len(boxes), 1)
        x, y, w, h = boxes[0]
        self.assertLessEqual(x, 40)
        self.assertLessEqual(y, 30)
        self.assertGreaterEqual(w, 50)
        self.assertGreaterEqual(h, 50)

    def test_small_foreground_region_is_filtered(self):
        mask = np.zeros((120, 160), dtype=np.uint8)
        mask[30:32, 40:42] = 255
        _, boxes = self.detect(mask)
        self.assertEqual(boxes, [])
