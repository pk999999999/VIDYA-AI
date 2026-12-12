"""Optional CPU transcription: python scripts/transcribe.py video.mp4 --output captions.srt"""
import argparse
from pathlib import Path

def timestamp(seconds):
    ms = round(seconds * 1000)
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'

def main():
    parser = argparse.ArgumentParser(description='Transcribe a local video/audio file into importable SRT captions.')
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', type=Path, default=Path('captions.srt'))
    parser.add_argument('--model', default='small', help='Whisper model name or local model directory')
    parser.add_argument('--language', default=None, help='Optional language code, e.g. en or hi; default auto-detect')
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error('Input file does not exist.')
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        parser.exit(1, 'Install optional speech support first: python -m pip install faster-whisper\n')
    if args.output.exists():
        parser.error('Output already exists. Choose another --output to avoid overwriting captions.')
    model = WhisperModel(args.model, device='cpu', compute_type='int8')
    segments, info = model.transcribe(str(args.input), language=args.language, vad_filter=True)
    print(f'Detected language: {info.language}. Review captions for errors; speakers are not identified.')
    with args.output.open('x', encoding='utf-8') as handle:
        for index, segment in enumerate(segments, 1):
            handle.write(f'{index}\n{timestamp(segment.start)} --> {timestamp(segment.end)}\n{segment.text.strip()}\n\n')
    print(f'Saved {args.output}. Silence and missing audio are not reconstructed.')

if __name__ == '__main__':
    main()
