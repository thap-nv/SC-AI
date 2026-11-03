import os

# Camera loops built in tests would otherwise start ffmpeg and upload recordings. test_recorder.py covers recording.
os.environ.setdefault("RECORDING_ENABLED", "false")
