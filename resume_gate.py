"""Explicit enable plus neutral-pose recovery after interrupted tracking."""
class ResumeGate:
    def __init__(self, hold=0.5):
        self.hold = hold
        self.enabled = False
        self.active = False
        self.since = None
        self.last = None

    def pause(self):
        self.enabled = self.active = False
        self.since = self.last = None

    def toggle(self, calibrated):
        if self.enabled:
            self.pause()
        elif calibrated:
            self.enabled = True
            self.active = False
            self.since = self.last = None

    def update(self, valid, neutral, timestamp):
        if not self.enabled or not valid:
            self.active = False
            self.since = self.last = None
            return False
        if self.last is not None and timestamp <= self.last:
            return self.active  # Repainting one frame cannot advance recovery.
        if self.last is not None and timestamp-self.last >= 0.20:
            self.active = False
            self.since = None
        self.last = timestamp
        if self.active:
            return True
        if not neutral:
            self.since = None
            return False
        if self.since is None:
            self.since = timestamp
        self.active = timestamp-self.since >= self.hold
        return self.active
