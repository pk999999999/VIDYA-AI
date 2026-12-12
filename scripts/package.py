from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import os

root = Path(__file__).resolve().parent.parent
target = root / 'dist' / 'SignalCut-hackathon.zip'
target.parent.mkdir(exist_ok=True)
excluded = {'node_modules', '.git', '.eve', '.output', '.venv', '__pycache__', '.pytest_cache', 'tmp', 'data', 'dist'}
with ZipFile(target, 'w', ZIP_DEFLATED) as archive:
    for folder, directories, files in os.walk(root):
        directories[:] = [d for d in directories if d not in excluded]
        for name in files:
            if (name.startswith('.env') and name != '.env.example') or name == '.neon':
                continue
            path = Path(folder) / name
            archive.write(path, Path('SignalCut') / path.relative_to(root))
print(target)
