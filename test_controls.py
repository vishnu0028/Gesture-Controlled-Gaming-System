import unittest
from controls import OneEuro, angle_delta, deadzone, map_controls

class ControlsTests(unittest.TestCase):
    def test_angle_wrap(self):
        self.assertEqual(angle_delta(-179, 179), 2)
    def test_deadzone_continuity_and_symmetry(self):
        self.assertEqual(deadzone(0.079),0)
        self.assertAlmostEqual(deadzone(0.08),0)
        self.assertAlmostEqual(deadzone(-0.5),-deadzone(0.5))
        self.assertEqual(deadzone(2),1)
    def test_calibrated_endpoints_and_clamps(self):
        c = {'range':30,'closed':0.2,'open':1.0}
        self.assertEqual(map_controls(0,0.2,c),(0,0))
        self.assertEqual(map_controls(30,1,c),(1,1))
        self.assertEqual(map_controls(-90,-2,c),(-1,0))
        self.assertAlmostEqual(map_controls(0,0.6,c)[1],0.5)
    def test_filter_steady_and_step(self):
        f = OneEuro()
        for i in range(10):
            self.assertEqual(f(0,i/30),0)
        value = f(1,10/30)
        self.assertGreater(value,0)
        self.assertLess(value,1)
        for i in range(11,150):
            value = f(1,i/30)
        self.assertAlmostEqual(value,1,places=4)

if __name__ == '__main__':
    unittest.main()
