"""Minimal stdlib + numpy stand-in for the two `rosbags` calls replay4.py makes (NOT the PyPI package).

The PyPI install in the scratch venv was lost on 2026-12-17 (temp cleanup). This reads an uncompressed
rosbag2 sqlite3 bag read-only and decodes only the four message types the harness uses. It is accepted only
because the round-12 sweeps re-run through it equal the recorded ones row by row (see README.md).
"""
