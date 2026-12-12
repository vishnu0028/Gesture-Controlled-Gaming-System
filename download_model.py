
from pathlib import Path
from urllib.request import urlopen
import shutil

URL = 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task'
path = Path(__file__).parent / 'models' / 'hand_landmarker.task'
if path.exists():
    print('Model already exists:', path)
else:
    path.parent.mkdir(exist_ok=True)
    temporary = path.with_suffix('.part')
    try:
        with urlopen(URL, timeout=60) as response, temporary.open('wb') as out:
            shutil.copyfileobj(response, out)
        if temporary.stat().st_size < 100_000:
            raise RuntimeError('Downloaded model is unexpectedly small.')
        temporary.replace(path)
        print('Saved:', path)
    finally:
        temporary.unlink(missing_ok=True)
