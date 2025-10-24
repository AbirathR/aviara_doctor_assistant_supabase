# File: audio_stream.py

import os
import uuid
import sounddevice as sd
import numpy as np
import librosa
import soundfile as sf

from config import SAMPLERATE, CHUNK_SECONDS, RECORDINGS_DIR

# ensure recordings dir exists
os.makedirs(RECORDINGS_DIR, exist_ok=True)

# 1) Figure out mic rate once
_device_sr = None
def _get_device_sr():
    global _device_sr
    if _device_sr is None:
        dev = sd.default.device[0]
        info = sd.query_devices(dev, 'input')
        _device_sr = int(info['default_samplerate'])
    return _device_sr

# 2) Load Parakeet one time
from nemo.collections.asr.models import ASRModel
_asr_model = ASRModel.from_pretrained(model_name="nvidia/parakeet-tdt-0.6b-v2")

def record_chunk() -> str:
    """
    Record CHUNK_SECONDS at device SR, resample to SAMPLERATE (16 kHz),
    save a PCM_16 WAV at 16 kHz, return its filepath.
    """
    dev_sr = _get_device_sr()
    frames = int(CHUNK_SECONDS * dev_sr)
    buf = sd.rec(frames, samplerate=dev_sr, channels=1, dtype='float32')
    sd.wait()

    audio = buf.flatten()

    # down‑ or up‑sample to 16 kHz
    if dev_sr != SAMPLERATE:
        audio = librosa.resample(audio, orig_sr=dev_sr, target_sr=SAMPLERATE)

    # write PCM16 WAV
    fname = f"{uuid.uuid4().hex}.wav"
    path = os.path.join(RECORDINGS_DIR, fname)
    sf.write(path, audio, SAMPLERATE, subtype='PCM_16')

    return path

def transcribe(wav_path: str) -> str:
    """
    Run Parakeet inference on a single WAV (must be 16 kHz),
    return the full transcription string.
    """
    results = _asr_model.transcribe([wav_path], timestamps=False)
    return results[0].text.strip()
