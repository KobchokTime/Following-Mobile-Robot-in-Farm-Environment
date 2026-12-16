import struct
from types import SimpleNamespace as NS

import numpy as np


class Stores:
    ROS2_HUMBLE = "ros2_humble"


class _Cdr:
    """Little-endian XCDR1; alignment counts from the end of the 4-byte encapsulation header."""

    def __init__(self, raw):
        if bytes(raw[:2]) != b"\x00\x01":
            raise ValueError("not little-endian plain CDR")
        self.b, self.p = bytes(raw[4:]), 0

    def take(self, fmt):
        n = struct.calcsize(fmt)
        self.p += -self.p % n
        v = struct.unpack_from("<" + fmt, self.b, self.p)[0]
        self.p += n
        return v

    def string(self):
        n = self.take("I")
        s = self.b[self.p:self.p + n - 1].decode()
        self.p += n
        return s

    def seq(self, dtype):
        n = self.take("I")
        size = np.dtype(dtype).itemsize
        if n:
            self.p += -self.p % size
        a = np.frombuffer(self.b, dtype=dtype, count=n, offset=self.p)
        self.p += n * size
        return a

    def done(self, msg):
        if not 0 <= len(self.b) - self.p < 4:  # only trailing padding may remain
            raise ValueError(f"{len(self.b) - self.p} bytes left")
        return msg


def _array(c, dtype):
    dim = [NS(label=c.string(), size=c.take("I"), stride=c.take("I")) for _ in range(c.take("I"))]
    layout = NS(dim=dim, data_offset=c.take("I"))
    return NS(layout=layout, data=c.seq(dtype))


def _twist(c):
    v = [c.take("d") for _ in range(6)]
    return NS(linear=NS(x=v[0], y=v[1], z=v[2]), angular=NS(x=v[3], y=v[4], z=v[5]))


def _scan(c):
    header = NS(stamp=NS(sec=c.take("i"), nanosec=c.take("I")), frame_id=c.string())
    names = ("angle_min", "angle_max", "angle_increment", "time_increment", "scan_time", "range_min", "range_max")
    return NS(header=header, **{n: c.take("f") for n in names}, ranges=c.seq("<f4"), intensities=c.seq("<f4"))


_TYPES = {
    "std_msgs/msg/Int32MultiArray": lambda c: _array(c, "<i4"),
    "std_msgs/msg/Float32MultiArray": lambda c: _array(c, "<f4"),
    "geometry_msgs/msg/Twist": _twist,
    "sensor_msgs/msg/LaserScan": _scan,
}


def get_typestore(_store):
    def deserialize_cdr(raw, msgtype):
        c = _Cdr(raw)
        return c.done(_TYPES[msgtype](c))
    return NS(deserialize_cdr=deserialize_cdr)
