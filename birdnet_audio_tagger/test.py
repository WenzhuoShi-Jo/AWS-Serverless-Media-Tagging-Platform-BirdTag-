#!/usr/bin/env python3
import logging
import os
import sys
import tempfile

# ──────────────────────────────────────────────────────────────────────────────
# Add the script's directory (birdnet_audio_tagger) to the module search path
base_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, base_dir)
# ──────────────────────────────────────────────────────────────────────────────

from preprocess import resample_audio
from birdnet_analyzer.analyze.utils import analyze_file

# Configure logging to include timestamp, level, and message
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

def main():
    # 1) Define file paths
    src_mp3 = os.path.join(base_dir, "uploads", "sample.mp3")
    dst_wav = os.path.join(tempfile.gettempdir(), "sample_48k_mono.wav")
    model_path = os.path.join(
        base_dir,
        "birdnet_analyzer",
        "checkpoints",
        "V2.4",
        "BirdNET_GLOBAL_6K_V2.4_Model_FP32.tflite"
    )
    labels_path = os.path.join(
        base_dir,
        "birdnet_analyzer",
        "checkpoints",
        "V2.4",
        "BirdNET_GLOBAL_6K_V2.4_Labels.txt"
    )

    # Ensure that both model and label files exist
    if not os.path.isfile(model_path):
        logging.error(f"Model file not found: {model_path}")
        sys.exit(1)
    if not os.path.isfile(labels_path):
        logging.error(f"Labels file not found: {labels_path}")
        sys.exit(1)

    # 2) Resample the audio to 48kHz mono WAV
    logging.info(f"Resampling audio → {dst_wav}")
    resample_audio(src_mp3, dst_wav)

    # 3) Call analyze_file: parameters must be a list of (wav_path, override_config) tuples
    overrides = {
        "MODEL_PATH": model_path,
        "LABELS_FILE": labels_path,
    }
    try:
        logging.info(f"Analyzing audio → {dst_wav!r}")
        result_files = analyze_file([
            (dst_wav, overrides)
        ])
    except Exception as e:
        logging.error(f"❌ analyze_file call failed: {e}", exc_info=True)
        sys.exit(1)

    # 4) Check for results
    if not result_files:
        logging.error("⚠️ analyze_file returned no results, analysis failed")
        sys.exit(1)

    # BirdNET's result dictionary usually contains 'csv' or 'csv_path'
    csv_path = result_files.get("csv") or result_files.get("csv_path")
    if not csv_path:
        logging.error(f"No CSV path found in results: {result_files}")
        sys.exit(1)

    print(f"🎉 Analysis complete, CSV available at: {csv_path}")

if __name__ == "__main__":
    main()
