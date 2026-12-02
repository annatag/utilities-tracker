#!/usr/bin/env python3
import math
import struct
import wave
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SPEECH_AIFF = ROOT / "work" / "ralph.aiff"
OUTPUT_WAV = ROOT / "Boombox" / "LockChime.wav"
TARGET_RATE = 44100


def read_extended_80(raw):
    if len(raw) != 10:
        raise ValueError("AIFF sample-rate field must be 10 bytes")
    expon = ((raw[0] & 0x7F) << 8) | raw[1]
    sign = -1 if raw[0] & 0x80 else 1
    hi = int.from_bytes(raw[2:6], "big")
    lo = int.from_bytes(raw[6:10], "big")
    mant = hi + lo / (1 << 32)
    if expon == 0 and mant == 0:
        return 0.0
    return sign * mant * (2 ** (expon - 16383 - 31))


def read_aifc_pcm16(path):
    data = path.read_bytes()
    if data[:4] != b"FORM" or data[8:12] not in (b"AIFF", b"AIFC"):
        raise ValueError(f"{path} is not an AIFF/AIFF-C file")

    cursor = 12
    channels = None
    sample_frames = None
    sample_size = None
    sample_rate = None
    compression = b"NONE"
    ssnd = None

    while cursor + 8 <= len(data):
        chunk_id = data[cursor:cursor + 4]
        chunk_size = int.from_bytes(data[cursor + 4:cursor + 8], "big")
        start = cursor + 8
        end = start + chunk_size
        chunk = data[start:end]

        if chunk_id == b"COMM":
            channels = int.from_bytes(chunk[0:2], "big")
            sample_frames = int.from_bytes(chunk[2:6], "big")
            sample_size = int.from_bytes(chunk[6:8], "big")
            sample_rate = read_extended_80(chunk[8:18])
            if len(chunk) >= 22:
                compression = chunk[18:22]
        elif chunk_id == b"SSND":
            offset = int.from_bytes(chunk[0:4], "big")
            ssnd = chunk[8 + offset:]

        cursor = end + (chunk_size % 2)

    if channels != 1 or sample_size != 16:
        raise ValueError("Only mono 16-bit AIFF-C speech is supported")
    if compression not in (b"NONE", b"twos", b"lpcm"):
        raise ValueError(f"Unsupported AIFF-C compression: {compression!r}")
    if ssnd is None or sample_rate is None or sample_frames is None:
        raise ValueError("Missing required AIFF-C chunks")

    frame_count = min(sample_frames, len(ssnd) // 2)
    samples = []
    for i in range(frame_count):
        sample = int.from_bytes(ssnd[i * 2:i * 2 + 2], "big", signed=True)
        samples.append(sample / 32768.0)
    return samples, sample_rate


def resample_linear(samples, source_rate, target_rate):
    if int(round(source_rate)) == target_rate:
        return samples[:]
    if not samples:
        return []
    ratio = source_rate / target_rate
    out_len = int(math.ceil(len(samples) / ratio))
    out = []
    for i in range(out_len):
        pos = i * ratio
        left = int(pos)
        frac = pos - left
        if left >= len(samples) - 1:
            out.append(samples[-1])
        else:
            out.append(samples[left] * (1.0 - frac) + samples[left + 1] * frac)
    return out


def add_sine(buffer, start_s, duration_s, freq_start, freq_end, gain):
    start = int(start_s * TARGET_RATE)
    count = int(duration_s * TARGET_RATE)
    phase = 0.0
    for n in range(count):
        idx = start + n
        if idx >= len(buffer):
            break
        t = n / max(1, count - 1)
        freq = freq_start + (freq_end - freq_start) * t
        phase += 2.0 * math.pi * freq / TARGET_RATE
        env = math.sin(math.pi * t)
        buffer[idx] += math.sin(phase) * env * gain


def add_noise_burst(buffer, start_s, duration_s, gain):
    seed = 0xC0D3
    start = int(start_s * TARGET_RATE)
    count = int(duration_s * TARGET_RATE)
    for n in range(count):
        idx = start + n
        if idx >= len(buffer):
            break
        seed = (1103515245 * seed + 12345) & 0x7FFFFFFF
        noise = ((seed / 0x7FFFFFFF) * 2.0) - 1.0
        t = n / max(1, count - 1)
        env = math.sin(math.pi * t) ** 2
        buffer[idx] += noise * env * gain


def add_speech(buffer, speech, start_s):
    start = int(start_s * TARGET_RATE)
    for n, sample in enumerate(speech):
        idx = start + n
        if idx >= len(buffer):
            break
        t = n / max(1, len(speech) - 1)
        fade = min(1.0, t / 0.06, (1.0 - t) / 0.08)
        dry = sample * 1.04 * max(0.0, fade)
        buffer[idx] += dry

        echo_1 = idx + int(0.075 * TARGET_RATE)
        echo_2 = idx + int(0.150 * TARGET_RATE)
        if echo_1 < len(buffer):
            buffer[echo_1] += dry * 0.08
        if echo_2 < len(buffer):
            buffer[echo_2] += dry * 0.035


def write_wav(path, samples):
    peak = max(0.001, max(abs(x) for x in samples))
    scale = 0.88 / peak
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(TARGET_RATE)
        frames = bytearray()
        for sample in samples:
            value = max(-1.0, min(1.0, sample * scale))
            frames.extend(struct.pack("<h", int(round(value * 32767))))
        wav.writeframes(frames)


def main():
    speech, source_rate = read_aifc_pcm16(SPEECH_AIFF)
    speech = resample_linear(speech, source_rate, TARGET_RATE)
    speech_s = len(speech) / TARGET_RATE
    speech_start_s = 0.28

    length_s = speech_start_s + speech_s + 0.72
    buffer = [0.0] * int(length_s * TARGET_RATE)

    add_sine(buffer, 0.00, 0.24, 82, 58, 0.18)
    add_sine(buffer, 0.02, 0.12, 940, 620, 0.045)
    add_noise_burst(buffer, 0.10, 0.055, 0.012)
    add_speech(buffer, speech, speech_start_s)
    add_sine(buffer, speech_start_s + speech_s + 0.06, 0.34, 132, 70, 0.055)
    add_sine(buffer, speech_start_s + speech_s + 0.13, 0.14, 880, 420, 0.020)

    tail_start = int((length_s - 0.25) * TARGET_RATE)
    for i in range(tail_start, len(buffer)):
        t = (i - tail_start) / max(1, len(buffer) - tail_start - 1)
        buffer[i] *= (1.0 - t)

    write_wav(OUTPUT_WAV, buffer)
    print(OUTPUT_WAV)


if __name__ == "__main__":
    main()
