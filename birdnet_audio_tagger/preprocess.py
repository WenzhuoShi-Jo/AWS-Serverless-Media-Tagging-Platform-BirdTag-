import subprocess

def resample_audio(input_path: str, output_path: str):
    """
    Use ffmpeg to convert any audio file to a 48 kHz mono WAV.
    Depends on ffmpeg being available at /usr/local/bin/ffmpeg in the container.
    """
    cmd = [
        "/usr/local/bin/ffmpeg",  # Path where ffmpeg is installed in the Docker container
        "-y",                     # Overwrite output files without asking
        "-i", input_path,         # Input file path
        "-ac", "1",               # Set audio channels to mono
        "-ar", "48000",           # Set audio sampling rate to 48000 Hz
        "-vn",                    # Disable video streams
        output_path               # Output file path
    ]
    subprocess.check_call(cmd)