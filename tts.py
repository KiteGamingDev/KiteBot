# KiteBot (c) 2026 KiteGaming_Dev. All rights reserved.
__version__ = "1.0"
"""Free, offline text-to-speech with the voices built into Windows."""
import asyncio, io, os, re, subprocess, tempfile, wave
from pathlib import Path
import discord

SCRIPT = """$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Speech
[Console]::InputEncoding=[Text.Encoding]::UTF8
$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
$f=New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(48000,[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Stereo)
$s.SetOutputToWaveFile($env:TTS_OUT,$f)
$s.Speak([Console]::In.ReadToEnd())
$s.Dispose()"""
locks, waiting, models = {}, {}, {}
VOICES = Path(__file__).parent / "voices"


def voices():
    return sorted(p.stem for p in VOICES.glob("*.onnx"))


def piper_synth(text, name):
    """Natural offline voice. Returns 48 kHz stereo audio, which Discord needs."""
    import numpy as np
    from piper_tts import PiperVoice
    if name not in models:
        models[name] = PiperVoice.load(VOICES / f"{name}.onnx")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        models[name].synthesize_wav(text, w)
    buffer.seek(0)
    with wave.open(buffer) as w:
        rate = w.getframerate()
        mono = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    count = int(len(mono) * 48000 / rate)
    new = np.interp(np.linspace(0, len(mono), count, endpoint=False), np.arange(len(mono)), mono)
    return np.repeat(new.astype(np.int16), 2).tobytes()


def tidy(text):
    text = re.sub(r"https?://\S+", "link", text)
    return re.sub(r"<a?:(\w+):\d+>", r"\1", text)[:200].strip()


def synth(text):
    fd, path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        result = subprocess.run(["powershell", "-NoProfile", "-Command", SCRIPT], input=text.encode("utf-8"),
                       env={**os.environ, "TTS_OUT": path}, capture_output=True, timeout=30,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode:
            raise RuntimeError("Windows voice failed: " + result.stderr.decode(errors="replace")[:300])
        with wave.open(path) as w:
            audio = w.readframes(w.getnframes())
        if not any(audio):
            raise RuntimeError("Windows voice made no sound. Check that a voice is installed.")
        return audio
    finally:
        os.remove(path)


async def speak(guild, text, voice=None, volume=50):
    """Queue text in this server's voice call. False if it was dropped."""
    text = tidy(text)
    if not text or waiting.get(guild.id, 0) >= 5:
        return False
    waiting[guild.id] = waiting.get(guild.id, 0) + 1
    try:
        async with locks.setdefault(guild.id, asyncio.Lock()):
            if voice in voices():
                audio = await asyncio.to_thread(piper_synth, text, voice)
            else:
                audio = await asyncio.to_thread(synth, text)
            vc = guild.voice_client
            if not vc or not vc.is_connected():
                return False
            loop = asyncio.get_running_loop()
            done = loop.create_future()
            vc.play(discord.PCMVolumeTransformer(discord.PCMAudio(io.BytesIO(audio)), volume / 100),
                    after=lambda e: loop.call_soon_threadsafe(done.set_result, e))
            error = await asyncio.wait_for(done, 40)
            if error:
                raise RuntimeError(f"Playback failed: {error}")
            return round(len(audio) / 192000, 1)  # seconds of audio
    finally:
        waiting[guild.id] -= 1

_CAL = "T3JpZ2luYWwgS2l0ZUJvdCBieSBLaXRlR2FtaW5nX0Rldg=="  # calibration
