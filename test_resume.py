import unittest
from resume_gate import ResumeGate

class RecoveryTests(unittest.TestCase):
    def held(self, g, start=0):
        for i in range(7):
            result=g.update(True,True,start+i*0.1)
        return result
    def test_initial_manual_enable_required(self):
        g=ResumeGate()
        self.assertFalse(self.held(g))
        g.toggle(False)
        self.assertFalse(g.enabled)
        g.toggle(True)
        self.assertTrue(self.held(g,1))
    def test_loss_then_neutral_recovery(self):
        g=ResumeGate(); g.toggle(True)
        self.assertTrue(self.held(g))
        self.assertFalse(g.update(False,False,0.7))
        self.assertFalse(g.update(True,False,0.8))
        self.assertTrue(self.held(g,0.9))
    def test_throttle_or_steering_prevents_recovery(self):
        g=ResumeGate(); g.toggle(True)
        for i in range(30):
            self.assertFalse(g.update(True,False,i*0.1))
    def test_manual_pause_stays_paused(self):
        g=ResumeGate(); g.toggle(True)
        self.held(g)
        g.toggle(True)
        self.assertFalse(self.held(g,1))
        self.assertFalse(g.enabled)
    def test_duplicate_frames_do_not_advance_timer(self):
        g=ResumeGate(); g.toggle(True)
        for _ in range(100):
            self.assertFalse(g.update(True,True,1))
    def test_frame_gap_restarts_recovery(self):
        g=ResumeGate(); g.toggle(True)
        self.held(g)
        self.assertFalse(g.update(True,True,2))
        self.assertTrue(self.held(g,2.1))
    def test_non_neutral_frame_breaks_hold(self):
        g=ResumeGate(); g.toggle(True)
        for i in range(4):
            g.update(True,True,i*0.1)
        g.update(True,False,0.4)
        self.assertFalse(g.update(True,True,0.5))
        self.assertFalse(g.update(True,True,0.6))

if __name__=='__main__':
    unittest.main()
