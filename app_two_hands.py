"""Two-hand prototype: left palm tilt steers; right pinch controls throttle and brakes."""
import argparse
import json
import math
import sys
import threading
import time

import cv2
import mediapipe as mp
import numpy as np
from app import ROOT, EDGES, Slot, Output, capture
from controls import OneEuro, angle_delta, deadzone
from resume_gate import ResumeGate
from two_hand_controls import assign_hands, tracking_valid, pedal_position, split_pedals, calibration_ready


def track(args, frames, results, errors, stop):
    try:
        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(ROOT/'models/hand_landmarker.task')),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=2, min_hand_detection_confidence=0.6,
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
                detections = []
                h,w = frame.shape[:2]
                for points, categories in zip(result.hand_landmarks, result.handedness):
                    if not categories:
                        continue
                    category = categories[0]
                    xy = [(p.x*w,p.y*h) for p in points]
                    palm = math.dist(xy[5],xy[17])
                    if palm <= 15:
                        continue
                    angle = math.degrees(math.atan2(xy[9][0]-xy[0][0],xy[0][1]-xy[9][1]))
                    opening = math.dist(xy[4],xy[8])/palm
                    detections.append((category.category_name,category.score,(angle,opening,points)))
                hands = assign_hands(detections)
                results.put((last,captured,frame,hands,(time.monotonic()-begin)*1000))
    except Exception as exc:
        errors.put('Tracking: '+str(exc))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--camera',type=int,default=0)
    parser.add_argument('--fps',type=int,default=30)
    parser.add_argument('--gamepad',action='store_true')
    args = parser.parse_args()
    if not (ROOT/'models/hand_landmarker.task').exists():
        raise SystemExit('Run: python download_model.py')
    frames,results,errors,stop = Slot(),Slot(),Slot(),threading.Event()
    workers = [threading.Thread(target=capture,args=(args,frames,errors,stop),daemon=True),
               threading.Thread(target=track,args=(args,frames,results,errors,stop),daemon=True)]
    output = Output(args.gamepad)
    calibration = {'neutral':None,'range':30.0,'closed':None,'open':None,'pedal_neutral':None}
    fs,ft = OneEuro(),OneEuro(beta=0.3)
    armed,debug,previous = False,True,-1
    gate = ResumeGate()
    steering=throttle=brake=0.0
    tick,fps = time.monotonic(),0.0
    window = 'Gesture Gamepad - Two Hands'
    try:
        cv2.namedWindow(window, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window,640,780)
        for worker in workers:
            worker.start()
        while True:
            error = errors.get() or output.errors.get()
            if error:
                raise RuntimeError(error)
            item,now = results.get(),time.monotonic()
            fresh = item is not None and now-item[1] < 0.20
            hands = item[3] if fresh else {}
            valid = tracking_valid(hands,now-item[1]) if item else False
            ready = calibration_ready(calibration)
            if not valid:
                armed = False
                steering=throttle=brake=0.0
                fs,ft = OneEuro(),OneEuro(beta=0.3)
            if item and item[0] != previous:
                fps = 0.9*fps+0.1/max(now-tick,0.001)
                tick,previous = now,item[0]
                if valid and ready:
                    angle = fs(angle_delta(hands['Left'][0],calibration['neutral']),item[1])
                    position = pedal_position(hands['Right'][1],calibration['closed'],
                                              calibration['pedal_neutral'],calibration['open'])
                    throttle,brake = split_pedals(ft(position,item[1]))
                    steering = deadzone(angle/calibration['range'])
            neutral_pose = False
            if valid and ready:
                raw_steering = angle_delta(hands['Left'][0],calibration['neutral'])
                raw_pedal = pedal_position(hands['Right'][1],calibration['closed'],
                                           calibration['pedal_neutral'],calibration['open'])
                neutral_pose = (abs(raw_steering) <= calibration['range']*0.08
                                and abs(raw_pedal) <= 0.10
                                and abs(steering) < 0.001
                                and throttle < 0.001 and brake < 0.001)
            armed = gate.update(valid and ready,neutral_pose,item[1] if item else 0)
            output.slot.put((armed,item[1] if item else 0,steering,throttle,brake))
            canvas = item[2].copy() if item else np.zeros((480,640,3),dtype=np.uint8)
            h,w = canvas.shape[:2]
            for label,(_,_,points) in hands.items():
                color = (80,240,120) if label=='Left' else (255,180,60)
                xy = [(int(p.x*w),int(p.y*h)) for p in points]
                for a,b in EDGES:
                    cv2.line(canvas,xy[a],xy[b],color,2)
                for i,p in enumerate(xy):
                    cv2.circle(canvas,p,3,color,-1)
                    if debug:
                        cv2.putText(canvas,str(i),p,cv2.FONT_HERSHEY_SIMPLEX,0.35,(255,255,255),1)
                label_text = label+(' STEERING' if label=='Left' else ' PEDALS')
                cv2.putText(canvas,label_text,(max(0,min(w-180,xy[0][0])),max(20,min(h-10,xy[0][1]))),
                            cv2.FONT_HERSHEY_SIMPLEX,0.5,color,2)
            state = ('ACTIVE' if armed else
                     'WAIT: show both hands, hold neutral 0.5s' if gate.enabled else
                     'MANUAL PAUSE - SPACE to enable')
            checks = 'Calibration: '+('ready' if ready else 'complete N / C / M / O')
            lines = [state+' | '+('XBOX OUTPUT' if args.gamepad else 'PREVIEW ONLY'),
                     'Left: '+('OK' if 'Left' in hands else 'MISSING')+'  |  Right: '+('OK' if 'Right' in hands else 'MISSING'),
                     f'Calculated: steering {steering:+.2f}  throttle {throttle*100:.0f}%  brake {brake*100:.0f}%',
                     'N left neutral | C right closed (full brake)',
                     'M right middle (coast) | O right open (full throttle)',
                     'SPACE enable/pause | D debug | Q quit | F8 emergency',
                     checks]
            if not ready and all(v is not None for v in calibration.values()):
                lines.append('Repeat C/M/O: middle must lie well between closed and open.')
            if debug:
                for label,(angle,opening,points) in sorted(hands.items()):
                    p=points[8]
                    lines += [f'{label}: angle {angle:+.1f} deg | pinch/palm {opening:.3f}',
                              f'{label} index tip: x {p.x:.3f} y {p.y:.3f} z {p.z:.3f}']
                if item:
                    lines += [f'Tracking {fps:.1f} FPS | inference {item[4]:.1f} ms | age {(now-item[1])*1000:.0f} ms']
            panel=np.zeros((27*len(lines)+12,w,3),dtype=np.uint8)
            for i,line in enumerate(lines):
                cv2.putText(panel,line,(10,22+27*i),cv2.FONT_HERSHEY_SIMPLEX,0.46,(200,245,220),1)
            cv2.imshow(window,np.vstack([canvas,panel]))
            key=cv2.waitKey(10)&0xff
            if key==ord('q') or cv2.getWindowProperty(window,cv2.WND_PROP_VISIBLE)<1:
                break
            if key==ord('d'):
                debug=not debug
            sample=None
            if key==ord('n') and 'Left' in hands:
                sample=('neutral',hands['Left'][0])
            elif key==ord('c') and 'Right' in hands:
                sample=('closed',hands['Right'][1])
            elif key==ord('o') and 'Right' in hands:
                sample=('open',hands['Right'][1])
            elif key==ord('m') and 'Right' in hands:
                sample=('pedal_neutral',hands['Right'][1])
            if sample:
                gate.pause()
                armed=False
                calibration[sample[0]]=sample[1]
                fs,ft=OneEuro(),OneEuro(beta=0.3)
                (ROOT/'two_hand_calibration.json').write_text(json.dumps(calibration,indent=2))
                print('Calibration:',calibration,flush=True)
            if key==32:
                gate.toggle(ready)
                if not ready:
                    print('Calibrate N, C, M and O first.',flush=True)
    finally:
        output.close()
        stop.set()
        for worker in workers:
            if worker.is_alive():
                worker.join(timeout=2)
        cv2.destroyAllWindows()


if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        print('ERROR:',exc,file=sys.stderr)
        sys.exit(1)
