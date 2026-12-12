"""Role assignment is based on handedness, never detection-list order."""

def assign_hands(detections, threshold=0.7):
    """Reject duplicate labels and uncertain identities for this frame."""
    accepted, duplicate = {}, set()
    for label, score, feature in detections:
        if label not in ('Left', 'Right') or score < threshold:
            continue
        if label in accepted:
            duplicate.add(label)
        accepted[label] = feature
    for label in duplicate:
        accepted.pop(label, None)
    return accepted


def tracking_valid(hands, age):
    return 0 <= age < 0.20 and 'Left' in hands and 'Right' in hands



def pedal_position(opening, closed, neutral, opened):
    """Signed pedal: closed=-1 brake; neutral=0; open=+1 throttle."""
    from controls import clamp
    if neutral-closed <= 0.15 or opened-neutral <= 0.15:
        raise ValueError('Each side of pedal calibration must exceed 0.15')
    span = opened-neutral if opening >= neutral else neutral-closed
    return clamp((opening-neutral)/span, -1.0, 1.0)


def split_pedals(position):
    """One filtered signed pedal prevents simultaneous brake and throttle."""
    from controls import deadzone
    value = deadzone(position, 0.10)
    return max(0.0,value), max(0.0,-value)


def calibration_ready(calibration):
    keys = ('neutral','closed','pedal_neutral','open')
    return (all(calibration.get(k) is not None for k in keys)
            and calibration['pedal_neutral']-calibration['closed'] > 0.15
            and calibration['open']-calibration['pedal_neutral'] > 0.15)
