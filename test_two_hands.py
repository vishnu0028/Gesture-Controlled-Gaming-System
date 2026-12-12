import unittest
from two_hand_controls import assign_hands,tracking_valid

class TwoHandTests(unittest.TestCase):
    def test_reversed_detection_order_keeps_roles(self):
        detections=[('Right',0.99,'throttle'),('Left',0.99,'steering')]
        self.assertEqual(assign_hands(detections),assign_hands(list(reversed(detections))))
        self.assertEqual(assign_hands(detections)['Left'],'steering')
    def test_ambiguous_label_is_rejected(self):
        self.assertEqual(assign_hands([('Left',0.9,1),('Left',0.95,2)]),{})
    def test_uncertain_label_is_rejected(self):
        self.assertEqual(assign_hands([('Right',0.55,1)]),{})
    def test_missing_or_stale_hand_stops_controls(self):
        self.assertTrue(tracking_valid({'Left':1,'Right':2},0.1))
        self.assertFalse(tracking_valid({'Left':1},0.1))
        self.assertFalse(tracking_valid({'Left':1,'Right':2},0.21))


class PedalTests(unittest.TestCase):
    def test_endpoints_and_intermediate_positions(self):
        from two_hand_controls import pedal_position,split_pedals
        self.assertEqual(split_pedals(pedal_position(0.2,0.2,0.8,1.4)),(0,1))
        self.assertEqual(split_pedals(pedal_position(0.8,0.2,0.8,1.4)),(0,0))
        self.assertEqual(split_pedals(pedal_position(1.4,0.2,0.8,1.4)),(1,0))
        for gap in (0.35,0.5,0.65):
            throttle,brake=split_pedals(pedal_position(gap,0.2,0.8,1.4))
            self.assertEqual(throttle,0)
            self.assertGreater(brake,0)
            self.assertLess(brake,1)
    def test_deadzone_and_exclusive_pedals(self):
        from two_hand_controls import split_pedals
        self.assertEqual(split_pedals(0.09),(0,0))
        self.assertEqual(split_pedals(-0.09),(0,0))
        for i in range(-120,121):
            throttle,brake=split_pedals(i/100)
            self.assertEqual(throttle*brake,0)
            self.assertTrue(0<=throttle<=1 and 0<=brake<=1)
    def test_calibration_order_required(self):
        from two_hand_controls import calibration_ready,pedal_position
        c=dict(neutral=0,closed=0.2,pedal_neutral=0.8,open=1.4)
        self.assertTrue(calibration_ready(c))
        c['pedal_neutral']=None
        self.assertFalse(calibration_ready(c))
        with self.assertRaises(ValueError):
            pedal_position(0.5,0.2,1.6,1.4)

if __name__=='__main__':
    unittest.main()
