import math as _m, json as _j, os as _o, atexit as _ae
_sf = nodes["sync_fusion"]
_mod = type('M', (), type(_sf).track_with_lidar.__globals__)
_REC = []
_cap = {}
_ga = _sf.gate.accept_lidar
def _gal(t, b, r):
    _cap['acc'] = (b, r)
    return _ga(t, b, r)
_sf.gate.accept_lidar = _gal
_orig = _sf.track_with_lidar
def _rel():
    return (CLOCK["ns"] - META["t0"]) * 1e-9
def _tw(assisted=None):
    n0 = len(BUS.out["/synced_target"]); _cap.clear()
    now = _sf.now_sec()
    st = None
    if _sf.gate.locked and _sf.gate.t is not None and _sf.last_camera_fix is not None:
        pb, pr = _sf.gate._predict(now)
        cover = _mod.box_range(_sf.scan_points, _sf.last_camera_bearing) if _sf.scan_points else None
        st = dict(pb=round(_m.degrees(pb), 1), pr=round(pr, 2), lcb=round(_m.degrees(_sf.last_camera_bearing), 1),
                  cover=None if cover is None else round(cover, 2), lt=round(_sf.last_target[3], 2) if _sf.last_target else None,
                  covered_before=_sf.covered_fix == _sf.last_camera_fix,
                  al=None if _sf.assist_last is None else (round(_sf.assist_last[0] - _sf.last_camera_fix, 3), round(_m.degrees(_sf.assist_last[1]), 1)))
    r = _orig(assisted)
    if len(BUS.out["/synced_target"]) > n0:
        b = assisted[0] if assisted is not None else (_cap.get('acc') or (None,))[0]
        rec = dict(t=round(_rel(), 3), assisted=assisted is not None, covered=_sf.covered_fix == _sf.last_camera_fix,
                   b=None if b is None else round(_m.degrees(b), 1), **(st or {}))
        if rec['b'] is not None:
            rec['dev'] = round(abs(rec['b'] - rec['lcb']), 1)
        _REC.append(rec)
    return r
_sf.track_with_lidar = _tw
_sf.on_track_timer = lambda: _sf.track_with_lidar(_sf.assist_with_lidar())
_ae.register(lambda: open(_o.environ['PROBE_OUT'], 'w', encoding='utf-8').write(_j.dumps(_REC)))
