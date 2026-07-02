import time
import numpy as np
import sounddevice as sd

SAMPLE_RATE = 44100
BLOCK_MS = 40
CHANNELS = 1

SPIKE_RATIO = 7.0
MIN_RMS = 0.012
NOISE_FLOOR_ALPHA = 0.992
RETRIGGER_RATIO = 0.55

DOUBLE_CLAP_MAX_GAP = 0.6 # Maximum time between claps


def wait_for_double_clap():
    blocksize = int(SAMPLE_RATE * BLOCK_MS / 1000)

    noise_floor = 1e-4
    spike_armed = True

    first_clap = None

    print("Waiting for double clap...")

    with sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype="float32",
        blocksize=blocksize,
    ) as stream:

        while True:
            data, _ = stream.read(blocksize)

            level = np.sqrt(np.mean(data.astype(np.float64) ** 2))

            noise_floor = (
                NOISE_FLOOR_ALPHA * noise_floor
                + (1 - NOISE_FLOOR_ALPHA) * level
            )

            threshold = max(noise_floor * SPIKE_RATIO, MIN_RMS)

            if level < threshold * RETRIGGER_RATIO:
                spike_armed = True

            if spike_armed and level >= threshold:

                spike_armed = False
                now = time.time()

                # First clap
                if first_clap is None:
                    first_clap = now
                    print("👏 First clap")

                # Second clap
                elif now - first_clap <= DOUBLE_CLAP_MAX_GAP:
                    print("👏👏 Double clap detected!")
                    return

                # Too slow → start over
                else:
                    first_clap = now
                    print("👏 First clap")
