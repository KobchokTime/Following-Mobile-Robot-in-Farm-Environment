"""A stand-in for the few ROS 2 calls the twin uses, on simulated time. Standard library only.

The five programs of a twin run (sim/twin/world_node.py and the four robot nodes) are loaded
unmodified. They import `rclpy` and message classes; this module provides those names and delivers
messages between them inside one process. It opens no socket and talks to no ROS network, so nothing
here can reach a robot.

What is modelled, because it changes results:
- one simulated clock, and one single-threaded executor per node (ready timers first, then one
  message per subscription, as rclpy's SingleThreadedExecutor does);
- message transport and callback time, drawn from a seeded stream, so the same `attempt` number
  always gives the same run and another number gives another, equally plausible run;
- float32 fields: Float32MultiArray and LaserScan lose precision in ROS 2, so they do here too.

This is not ROS 2. Results are comparable with the CI twin statistically, not message for message.
"""

from __future__ import annotations

import heapq
import itertools
import random
import sys
import types
from array import array
from collections import deque
from pathlib import Path

MS = 1_000_000


class Sim:
    """Discrete-event clock shared by every node."""

    def __init__(self, start_ns: int, rng: random.Random) -> None:
        self.now = start_ns
        self.rng = rng
        self._heap = []
        self._seq = itertools.count()

    def at(self, t_ns: int, fn) -> None:
        heapq.heappush(self._heap, (max(int(t_ns), self.now), next(self._seq), fn))

    def run(self, until) -> None:
        while self._heap and not until():
            t, _, fn = heapq.heappop(self._heap)
            self.now = t
            fn()


class Time:
    def __init__(self, ns: int) -> None:
        self.nanoseconds = int(ns)

    def __sub__(self, other: "Time") -> "Time":
        return Time(self.nanoseconds - other.nanoseconds)

    def to_msg(self):
        return types.SimpleNamespace(sec=self.nanoseconds // 10**9, nanosec=self.nanoseconds % 10**9)


class Clock:
    def __init__(self, sim: Sim) -> None:
        self._sim = sim

    def now(self) -> Time:
        return Time(self._sim.now)


class Logger:
    """Writes the line format of a ROS 2 console log, stamped with simulated time."""

    def __init__(self, sim: Sim, name: str, sink) -> None:
        self._sim, self._name, self._sink = sim, name, sink

    def _write(self, level: str, msg) -> None:
        t = self._sim.now
        self._sink.write(f"[{level}] [{t // 10**9}.{t % 10**9:09d}] [{self._name}]: {msg}\n")

    def debug(self, msg, **_):
        pass  # the default ROS 2 level is INFO

    def info(self, msg, **_):
        self._write("INFO", msg)

    def warning(self, msg, **_):
        self._write("WARN", msg)

    warn = warning

    def error(self, msg, **_):
        self._write("ERROR", msg)

    fatal = error


# ------------------------------------------------------------------ messages
class Float32MultiArray:
    def __init__(self, data=()) -> None:
        self.data = data

    def copy(self):
        return Float32MultiArray(array("f", self.data))


class Int32MultiArray:
    def __init__(self, data=()) -> None:
        self.data = data

    def copy(self):
        return Int32MultiArray(array("i", self.data))


class String:
    def __init__(self, data="") -> None:
        self.data = data

    def copy(self):
        return String(self.data)


class Vector3:
    def __init__(self) -> None:
        self.x = self.y = self.z = 0.0


class Twist:
    def __init__(self) -> None:
        self.linear, self.angular = Vector3(), Vector3()

    def copy(self):
        out = Twist()
        for part in ("linear", "angular"):
            for axis in "xyz":
                setattr(getattr(out, part), axis, float(getattr(getattr(self, part), axis)))
        return out


def _f32(v: float) -> float:
    return array("f", [v])[0]


class LaserScan:
    _FLOATS = ("angle_min", "angle_max", "angle_increment", "time_increment", "scan_time", "range_min", "range_max")

    def __init__(self) -> None:
        self.header = types.SimpleNamespace(stamp=None, frame_id="")
        for name in self._FLOATS:
            setattr(self, name, 0.0)
        self.ranges, self.intensities = [], []

    def copy(self):
        out = LaserScan()
        out.header = types.SimpleNamespace(stamp=self.header.stamp, frame_id=self.header.frame_id)
        for name in self._FLOATS:
            setattr(out, name, _f32(getattr(self, name)))
        out.ranges = array("f", self.ranges)
        return out


# ------------------------------------------------------------------ graph
class Timing:
    """Delays in milliseconds: (low, high) uniform. Set from the two recorded CI runs, see README."""

    transport = (0.15, 0.55)
    tail = (0.02, 4.0)  # now and then a message waits this much longer: (probability, up to ms)
    pre = {"lidar_sectorizer": (0.35, 1.25)}  # work done before the node publishes
    pre_default = (0.05, 0.15)
    post = (0.1, 0.4)
    world_post = (4.0, 8.0)  # building a scan takes the world node most of a tick


class Graph:
    """The topics of one run, and the taps that record them."""

    def __init__(self, sim: Sim, out: Path, overrides: dict) -> None:
        self.sim, self.out, self.overrides = sim, out, overrides
        self.subs: dict = {}
        self.taps: dict = {}
        self.executors: dict = {}
        self.current = None  # program being constructed
        self.files = []
        self.stopped = False

    def publish(self, topic: str, msg) -> None:
        if self.stopped:
            return
        for tap in self.taps.get(topic, ()):
            tap(self.sim.now, msg)
        rng = self.sim.rng
        for executor, sub in self.subs.get(topic, ()):
            delay = rng.uniform(*Timing.transport)
            if rng.random() < Timing.tail[0]:
                delay += rng.uniform(0.0, Timing.tail[1])
            # a subscription receives messages in the order they were sent
            sub.last = max(sub.last + 1, self.sim.now + int(delay * MS))
            self.sim.at(sub.last, lambda e=executor, s=sub, m=msg.copy(): e.receive(s, m))


class _Sub:
    def __init__(self, cb, depth: int) -> None:
        self.cb, self.queue, self.last = cb, deque(maxlen=depth), 0


class Executor:
    def __init__(self, graph: Graph, program: str) -> None:
        self.graph, self.sim, self.program = graph, graph.sim, program
        self.subs, self.timers, self.ready = [], [], deque()
        self.busy = False

    def receive(self, sub: _Sub, msg) -> None:
        sub.queue.append(msg)
        self._next()

    def add_timer(self, period_s: float, cb) -> list:
        timer = [int(period_s * 1e9), self.sim.now + int(period_s * 1e9), cb]
        self.timers.append(timer)
        self.sim.at(timer[1], self._next)
        return timer

    def _collect(self) -> None:
        now = self.sim.now
        for timer in self.timers:
            if timer[1] <= now:
                missed = (now - timer[1]) // timer[0]
                timer[1] += timer[0] * (missed + 1)
                self.sim.at(timer[1], self._next)
                self.ready.append(timer[2])
        for sub in self.subs:
            if sub.queue:
                self.ready.append(lambda s=sub, m=sub.queue.popleft(): s.cb(m))

    def _next(self) -> None:
        if self.busy or self.graph.stopped:
            return
        if not self.ready:
            self._collect()
        if not self.ready:
            return
        self.busy = True
        work = self.ready.popleft()
        pre = self.sim.rng.uniform(*Timing.pre.get(self.program, Timing.pre_default))
        self.sim.at(self.sim.now + int(pre * MS), lambda: self._run(work))

    def _run(self, work) -> None:
        if self.graph.stopped:
            return
        work()
        post = Timing.world_post if self.program == "world" else Timing.post
        self.sim.at(self.sim.now + int(self.sim.rng.uniform(*post) * MS), self._done)

    def _done(self) -> None:
        self.busy = False
        self._next()


def _cast(value, default):
    if isinstance(default, bool):
        return value.strip().lower() in ("true", "1", "yes") if isinstance(value, str) else bool(value)
    if isinstance(default, (int, float)):
        return type(default)(value)
    return str(value)


def make_node_class(graph: Graph):
    class Node:
        def __init__(self, name: str, *_, **__) -> None:
            program = graph.current
            self._executor = graph.executors.setdefault(program, Executor(graph, program))
            self._params: dict = {}
            self._overrides = graph.overrides.get(program, {})
            sink = open(graph.out / f"{program}.log", "w", encoding="utf-8", newline="\n")
            graph.files.append(sink)
            self._logger, self._clock, self._name = Logger(graph.sim, name, sink), Clock(graph.sim), name

        def declare_parameter(self, name, value=None, *_, **__):
            if name in self._overrides:
                value = _cast(self._overrides[name], value)
            self._params[name] = value
            return types.SimpleNamespace(value=value)

        def get_parameter(self, name):
            return types.SimpleNamespace(value=self._params[name])

        def has_parameter(self, name):
            return name in self._params

        def create_publisher(self, _type, topic, *_, **__):
            return types.SimpleNamespace(publish=lambda msg: graph.publish(topic, msg))

        def create_subscription(self, _type, topic, cb, qos=10, *_, **__):
            sub = _Sub(cb, qos if isinstance(qos, int) else getattr(qos, "depth", 5))
            self._executor.subs.append(sub)
            graph.subs.setdefault(topic, []).append((self._executor, sub))
            return sub

        def create_timer(self, period_s, cb, *_, **__):
            return self._executor.add_timer(period_s, cb)

        def get_logger(self):
            return self._logger

        def get_clock(self):
            return self._clock

        def get_name(self):
            return self._name

        def destroy_node(self):
            pass

    return Node


def install(graph: Graph) -> None:
    """Put the stand-in modules where `import rclpy` and the message imports find them."""
    ns = types.SimpleNamespace

    def mod(name: str, **attrs):
        m = types.ModuleType(name)
        m.__dict__.update(attrs)
        sys.modules[name] = m
        return m

    def nothing(*_, **__):
        return None

    qos = mod("rclpy.qos", QoSProfile=lambda **k: ns(**k), qos_profile_sensor_data=ns(depth=5),
              QoSReliabilityPolicy=ns(BEST_EFFORT=1, RELIABLE=2), QoSHistoryPolicy=ns(KEEP_LAST=1, KEEP_ALL=2),
              QoSDurabilityPolicy=ns(VOLATILE=1, TRANSIENT_LOCAL=2))
    node = mod("rclpy.node", Node=make_node_class(graph))
    mod("rclpy", node=node, qos=qos, init=nothing, spin=nothing, spin_once=nothing, shutdown=nothing,
        try_shutdown=nothing, ok=lambda: True)
    std = mod("std_msgs.msg", Float32MultiArray=Float32MultiArray, Int32MultiArray=Int32MultiArray, String=String)
    sensor = mod("sensor_msgs.msg", LaserScan=LaserScan)
    geometry = mod("geometry_msgs.msg", Twist=Twist)
    mod("std_msgs", msg=std), mod("sensor_msgs", msg=sensor), mod("geometry_msgs", msg=geometry)
