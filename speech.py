"""Speech input and output for J.A.R.V.I.S."""

import numpy as np
import pyttsx3
import sounddevice as sd
import speech_recognition as sr

# ---------------------------------------------------------------------------
# Text-to-speech
# ---------------------------------------------------------------------------

_engine = pyttsx3.init()
_engine.setProperty("rate", 175)


def speech(text: str) -> None:
    """Speak the given text aloud."""
    if not text or not text.strip():
        return

    print(f"J.A.R.V.I.S: {text}")

    try:
        _engine.stop()
    except Exception:
        pass

    _engine.say(text.strip())
    _engine.runAndWait()


# ---------------------------------------------------------------------------
# Speech-to-text (sounddevice — no PyAudio required)
# ---------------------------------------------------------------------------

SAMPLE_RATE = 16000
BLOCK_MS = 30
CHANNELS = 1
PAUSE_THRESHOLD = 1.0
AMBIENT_SECONDS = 1.0
ENERGY_MULTIPLIER = 2.5
MIN_THRESHOLD = 0.008


def _record_until_silence() -> np.ndarray | None:
    """Record from the microphone until the user stops speaking."""
    blocksize = int(SAMPLE_RATE * BLOCK_MS / 1000)
    pause_blocks = max(1, int(PAUSE_THRESHOLD * 1000 / BLOCK_MS))

    print("Listening...")

    ambient_frames = int(SAMPLE_RATE * AMBIENT_SECONDS)
    ambient = sd.rec(
        ambient_frames,
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype="float32",
    )
    sd.wait()
    ambient_energy = float(np.sqrt(np.mean(ambient.astype(np.float64) ** 2))) + 1e-6
    threshold = max(ambient_energy * ENERGY_MULTIPLIER, MIN_THRESHOLD)

    frames: list[np.ndarray] = []
    silent_blocks = 0
    started = False

    with sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype="float32",
        blocksize=blocksize,
    ) as stream:
        while True:
            data, _ = stream.read(blocksize)
            level = float(np.sqrt(np.mean(data.astype(np.float64) ** 2)))

            if level >= threshold:
                started = True
                silent_blocks = 0
                frames.append(data.copy())
            elif started:
                silent_blocks += 1
                frames.append(data.copy())
                if silent_blocks >= pause_blocks:
                    break

    if not frames:
        return None

    return np.concatenate(frames, axis=0)


def listen() -> str:
    """Listen until the user stops speaking and return recognized text."""
    recognizer = sr.Recognizer()

    try:
        recording = _record_until_silence()
        if recording is None:
            print("Sorry, I couldn't understand.")
            return ""

        pcm = np.clip(recording, -1.0, 1.0)
        pcm = (pcm * 32767).astype(np.int16)
        audio = sr.AudioData(pcm.tobytes(), SAMPLE_RATE, 2)

        text = recognizer.recognize_google(audio)
        print(f"You: {text}")
        return text

    except sr.UnknownValueError:
        print("Sorry, I couldn't understand.")
        return ""

    except sr.RequestError:
        print("Speech Recognition service is unavailable.")
        return ""

    except Exception as error:
        print(f"Error: {error}")
        return ""
