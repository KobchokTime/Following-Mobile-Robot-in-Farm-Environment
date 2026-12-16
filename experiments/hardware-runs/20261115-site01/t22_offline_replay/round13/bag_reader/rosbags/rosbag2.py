import sqlite3
from pathlib import Path
from types import SimpleNamespace


class Reader:
    def __init__(self, path):
        self.files = sorted(Path(path).glob("*.db3"))
        if len(self.files) != 1:
            raise ValueError(f"expected one .db3 in {path}, found {len(self.files)}")

    def __enter__(self):
        self.db = sqlite3.connect(self.files[0].resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
        self.connections = []
        for i, name, typ, fmt in self.db.execute("SELECT id, name, type, serialization_format FROM topics ORDER BY id"):
            if fmt != "cdr":
                raise ValueError(f"{name}: {fmt}")
            self.connections.append(SimpleNamespace(id=i, topic=name, msgtype=typ))
        return self

    def __exit__(self, *exc):
        self.db.close()

    def messages(self, connections):
        conns = {c.id: c for c in connections}
        marks = ",".join("?" * len(conns))
        for topic_id, t, data in self.db.execute(
                f"SELECT topic_id, timestamp, data FROM messages WHERE topic_id IN ({marks}) ORDER BY timestamp, id",
                list(conns)):
            yield conns[topic_id], t, data
