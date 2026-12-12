"""Stage 1: one-hand analog controller, preview first, gamepad optional."""
import argparse
import ctypes
import json
import math
from pathlib import Path
import sys
import threading
import time

import cv2
import mediapipe as mp
import numpy as np
from controls import OneEuro, angle_delta, map_controls

ROOT = Path(__file__).parent
EDGES = [(0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),
         (5,9),(9,10),(10,11),(11,12),(9,13),(13,14),(14,15),
         (15,16),(13,17),(0,17),(17,18),(18,19),(19,20)]


class Slot:
    def __init__(self):
        self.lock, self.value = threading.Lock(), None
    def put(self, value):
        with self.lock:
            self.value = value
    def get(self):
        with self.lock:
            return self.value


def capture(args, frames, errors, stop):
    cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW if sys.platform == 'win32' else cv2.CAP_ANY)
    try:
        if not cap.isOpened():
            raise RuntimeError('Cannot open camera. Close Teams/Zoom or try --camera 1.')
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, args.fps)
        sequence = 0
        while not stop.is_set():
            ok, frame = cap.read()
            if not ok:
                raise RuntimeError('Camera disconnected or frame capture failed.')
            sequence += 1
            frames.put((sequence, time.monotonic(), cv2.flip(frame, 1)))
    except Exception as exc:
        errors.put(str(exc))
    finally:
        cap.release()


def track(args, frames, results, errors, stop):
    try:
        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(ROOT/'models/hand_landmarker.task')),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=1, min_hand_detection_confidence=0.6,
            min_hand_presence_confidence=0.6, min_tracking_confidence=0.6)
        with mp.tasks.vision.HandLandmarker.create_from_options(options) as tracker:
            last, last_ms = -1, -1
            while not stop.is_set():
                item = frames.get()
                if item is None or item[0] == last:
                    stop.wait(0.002)
                    continue
                last, captured, frame = item
                stamp = max(last_ms+1, int(captured*1000))
                last_ms = stamp
                image = mp.Image(image_format=mp.ImageFormat.SRGB,
                                 data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                begin = time.monotonic()
                result = tracker.detect_for_video(image, stamp)
                feature = None
                if result.hand_landmarks:
                    points = result.hand_landmarks[0]
                    label = result.handedness[0][0].category_name
                    if label == args.hand:
                        h, w = frame.shape[:2]
                        xy = [(p.x*w, p.y*h) for p in points]
                        palm = math.dist(xy[5], xy[17])
                        if palm > 15:
                            dx, dy = xy[9][0]-xy[0][0], xy[0][1]-xy[9][1]
                            angle = math.degrees(math.atan2(dx, dy))
                            opening = math.dist(xy[4], xy[8])/palm
                            feature = (angle, opening, points)
                results.put((last, captured, frame, feature, (time.monotonic()-begin)*1000))
    except Exception as exc:
        errors.put('Tracking: '+str(exc))


class Output:
    """Dedicated output worker: stale state or UI stalls neutralize controls."""
    def __init__(self, enabled):
        self.pad = None
        if enabled:
            import vgamepad as vg
            self.pad = vg.VX360Gamepad()
        self.slot, self.errors, self.stop = Slot(), Slot(), threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
    def run(self):
        try:
            while not self.stop.is_set():
                item = self.slot.get()
                emergency = sys.platform == 'win32' and ctypes.windll.user32.GetAsyncKeyState(0x77) & 0x8000
                active = item and item[0] and time.monotonic()-item[1] < 0.20 and not emergency
                if emergency:
                    self.errors.put('F8 emergency stop. Restart the app to resume.')
                if self.pad:
                    if active:
                        self.pad.left_joystick_float(x_value_float=item[2], y_value_float=0.0)
                        self.pad.right_trigger_float(value_float=item[3])
                        self.pad.left_trigger_float(value_float=item[4] if len(item) > 4 else 0.0)
                    else:
                        self.pad.reset()
                    self.pad.update()
                self.stop.wait(1/60)
        except Exception as exc:
            self.errors.put('Gamepad output: '+str(exc))
        finally:
            if self.pad:
                self.pad.reset()
                self.pad.update()
    def close(self):
        self.stop.set()
        self.thread.join(timeout=2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--camera', type=int, default=0)
    parser.add_argument('--fps', type=int, default=30)
    parser.add_argument('--hand', choices=['Left', 'Right'], default='Right')
    parser.add_argument('--gamepad', action='store_true')
    args = parser.parse_args()
    if not (ROOT/'models/hand_landmarker.task').exists():
        raise SystemExit('Run: python download_model.py')
    frames, results, errors, stop = Slot(), Slot(), Slot(), threading.Event()
    workers = [threading.Thread(target=capture, args=(args, frames, errors, stop), daemon=True),
               threading.Thread(target=track, args=(args, frames, results, errors, stop), daemon=True)]
    output = Output(args.gamepad)
    calibration = {'neutral': None, 'range': 30.0, 'closed': None, 'open': None}
    armed, debug, previous = False, True, -1
    fs, ft = OneEuro(), OneEuro(beta=0.3)
    steering = throttle = 0.0
    last_tick, fps = time.monotonic(), 0.0
    window = 'Gesture Gamepad - Stage 1'
    try:
        cv2.namedWindow(window)
        for worker in workers:
            worker.start()
        while True:
            error = errors.get() or output.errors.get()
            if error:
                raise RuntimeError(error)
            item = results.get()
            now = time.monotonic()
            valid = item is not None and item[3] is not None and now-item[1] < 0.20
            ready = all(calibration[k] is not None for k in ('neutral','closed','open'))
            ready = ready and calibration['open']-calibration['closed'] > 0.15
            if not valid:
                armed = False
                steering = throttle = 0.0
                fs, ft = OneEuro(), OneEuro(beta=0.3)
            if valid and item[0] != previous:
                fps = 0.9*fps+0.1/max(now-last_tick, 0.001)
                last_tick, previous = now, item[0]
                angle, opening, points = item[3]
                if ready:
                    filtered_angle = fs(angle_delta(angle, calibration['neutral']), item[1])
                    filtered_open = ft(opening, item[1])
                    steering, throttle = map_controls(filtered_angle, filtered_open, calibration)
            output.slot.put((armed and valid and ready, item[1] if item else 0, steering, throttle))
            canvas = item[2].copy() if item else np.zeros((480,640,3), dtype=np.uint8)
            if valid:
                angle, opening, points = item[3]
                h, w = canvas.shape[:2]
                xy = [(int(p.x*w),int(p.y*h)) for p in points]
                for a,b in EDGES:
                    cv2.line(canvas, xy[a], xy[b], (70,240,130), 2)
                for i,p in enumerate(xy):
                    cv2.circle(canvas,p,3,(30,180,255),-1)
                    if debug:
                        cv2.putText(canvas,str(i),p,cv2.FONT_HERSHEY_SIMPLEX,0.35,(255,255,255),1)
            panel = np.zeros((240,canvas.shape[1],3), dtype=np.uint8)
            status = 'ACTIVE' if armed else 'PAUSED - SPACE to arm after calibration'
            lines = [status, 'Tracking '+('OK' if valid else 'LOST / waiting for '+args.hand+' hand'),
                     f'Steering {steering:+.2f}   Throttle {throttle*100:.0f}%   '+('XBOX' if args.gamepad else 'PREVIEW ONLY'),
                     'N neutral | C closed pinch | O open pinch | SPACE arm/pause',
                     'D debug | Q quit | F8 emergency quit (Windows global)']
            if valid and debug:
                p = points[8]
                lines += [f'Angle {angle:+.1f} deg | Opening/palm {opening:.3f}',
                          f'Index tip normalized: x {p.x:.3f} y {p.y:.3f} z {p.z:.3f}',
                          f'Tracking {fps:.1f} FPS | inference {item[4]:.1f} ms | result age {(now-item[1])*1000:.0f} ms']
            for i,line in enumerate(lines):
                cv2.putText(panel,line,(10,23+27*i),cv2.FONT_HERSHEY_SIMPLEX,0.47,(200,245,220),1)
            cv2.imshow(window,np.vstack([canvas,panel]))
            key = cv2.waitKey(10) & 0xff
            if key == ord('q') or cv2.getWindowProperty(window,cv2.WND_PROP_VISIBLE) < 1:
                break
            if key == ord('d'):
                debug = not debug
            if key in (ord('n'),ord('c'),ord('o')) and valid:
                armed = False
                name,value = {ord('n'):('neutral',angle),ord('c'):('closed',opening),ord('o'):('open',opening)}[key]
                calibration[name] = value
                fs,ft = OneEuro(),OneEuro(beta=0.3)
                print('Calibration:',calibration, flush=True)
                (ROOT/'last_calibration.json').write_text(json.dumps(calibration,indent=2))
            if key == 32:
                armed = not armed if valid and ready else False
                if not ready:
                    print('Calibrate N, C and O; open must exceed closed by >0.15.',flush=True)
    finally:
        output.close()
        stop.set()
        for worker in workers:
            if worker.is_alive():
                worker.join(timeout=2)
        cv2.destroyAllWindows()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        print('ERROR:',exc, file=sys.stderr)
        sys.exit(1)
