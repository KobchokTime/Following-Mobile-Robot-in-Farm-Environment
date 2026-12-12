"""Audit r11: run round11/replay3.py unchanged, with read-only instrumentation wrapped around SyncFusionNode.
Usage: instr_replay.py REPLAY3 INSTR_OUT.json <replay3 args...>
Records: accepted camera fixes (prev/last bearing), every track_with_lidar call in covered mode, every assist
acceptance more than lidar_conflict_sep from the latest fix, and all /yolo_frame boxes for reference."""
import importlib.util, json, math, sys
replay_path, instr_out = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location("replay3", replay_path)
rp = importlib.util.module_from_spec(spec); spec.loader.exec_module(rp)
REC = {"fixes": [], "covered": [], "assist_big": [], "assist_all": 0, "track_pubs": []}
D = math.degrees
orig_load = rp.load
def rel():
    return (rp.CLOCK["ns"] - rp.META["t0"]) * 1e-9 if rp.META.get("t0") is not None else None
def load(path, modname):
    m = orig_load(path, modname)
    C = getattr(m, "SyncFusionNode", None)
    if C is None:
        return m
    o_sync, o_track, o_assist = C.try_sync_from_yolo, C.track_with_lidar, C.assist_with_lidar
    def try_sync(self, ty, cx, cy, sector_id, chroma=None, hist=None):
        before = self.last_camera_fix
        r = o_sync(self, ty, cx, cy, sector_id, chroma, hist)
        if self.last_camera_fix != before:
            REC["fixes"].append([rel(), D(self.last_camera_bearing),
                                 None if self.prev_camera_bearing is None else D(self.prev_camera_bearing),
                                 None if before is None else ty - before, int(cx)])
        return r
    def track(self, assisted=None):
        n0, l0 = len(rp.BUS.out["/synced_target"]), len(self._logs)
        r = o_track(self, assisted)
        for _, d in rp.BUS.out["/synced_target"][n0:]:
            REC["track_pubs"].append([rel(), assisted is not None, None if assisted is None else D(assisted[0]),
                                      d[0], self.now_sec() - self.last_camera_fix])
        if self.last_camera_fix is not None and self.covered_fix == self.last_camera_fix:
            new = rp.BUS.out["/synced_target"][n0:]
            REC["covered"].append([rel(), D(self.last_camera_bearing),
                                   None if self.prev_camera_bearing is None else D(self.prev_camera_bearing),
                                   assisted is not None, [round(x[1][0]) for x in new],
                                   [l for _, l in self._logs[l0:]]])
        return r
    def assist(self):
        cam = (self.last_camera_fix, self.last_camera_bearing, "camera")
        latest = cam
        if self.assist_last is not None and cam[0] is not None and self.assist_last[0] > cam[0]:
            latest = (self.assist_last[0], self.assist_last[1], "assist")
        r = o_assist(self)
        if r is not None:
            REC["assist_all"] += 1
            if latest[0] is not None and abs(r[0] - latest[1]) > self.lidar_conflict_sep:
                REC["assist_big"].append([rel(), D(r[0]), r[1], D(latest[1]), latest[2], self.now_sec() - latest[0],
                                          D(self.last_camera_bearing), self.now_sec() - self.last_camera_fix])
        return r
    C.try_sync_from_yolo, C.track_with_lidar, C.assist_with_lidar = try_sync, track, assist
    return m
rp.load = load
sys.argv = [replay_path] + sys.argv[3:]
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()):
    rp.main()
# reference boxes (all boxes, not only the largest) from the bag
from rosbags.rosbag2 import Reader
from rosbags.typesys import Stores, get_typestore
ts = get_typestore(Stores.ROS2_HUMBLE)
boxes = []
args = [a for a in sys.argv[1:]]
with Reader(rp.Path(args[0])) as rd:
    conns = [c for c in rd.connections if c.topic == "/yolo_frame"]
    for conn, t, raw in rd.messages(connections=conns):
        d = list(ts.deserialize_cdr(raw, conn.msgtype).data)
        for i in range(int(d[4])):
            b = d[5 + 7 * i: 12 + 7 * i]
            boxes.append([(t - rp.META["t0"]) * 1e-9, rp.bearing_deg((b[0] + b[2]) / 2.0)])
REC["boxes"] = boxes
json.dump(REC, open(instr_out, "w"))
print("fixes", len(REC["fixes"]), "covered calls", len(REC["covered"]), "assist accepted", REC["assist_all"],
      "assist >sep", len(REC["assist_big"]))
