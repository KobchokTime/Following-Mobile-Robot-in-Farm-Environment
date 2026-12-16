# Stand-in bag reader

The scratch venv with the PyPI `rosbags` package lost its files on 2026-12-17 (Windows temp cleanup, cause not
confirmed). `rosbags/` here is a small stand-in, NOT that package: it reads the sqlite3 bag read-only and decodes
the four message types `replay4.py` and `replay5.py` use. Copy `rosbags/` into the site-packages of a venv with
numpy (the sweep runs Python with `-I`, so PYTHONPATH is ignored).

Why its output is trusted:

- The round-12 `nodrop` sweep re-run through it equals the recorded one in all 420 rows.
- All 2520 round-13 rows equal the recorded round-12 rows, which were read with the PyPI package.

The other five round-12 re-runs were stopped as redundant. numpy was 2.5.1 here and 2.5.5 in the lost venv.
