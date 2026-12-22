"""Judge analogue sticks: where they rest, whether they reach the edge, and how round they go.

The limits are this tool's own rules of thumb. Games ignore a small area round the centre, the dead
zone, usually between 5% and 25% of the travel: drift inside it is never felt.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..models import Status

SECTORS = 36
#: Beyond this the stick is being held, not resting.
HELD = 0.5
#: How far from the centre a stick can rest, as a share of its travel.
REST_WARNING, REST_CRITICAL = 0.06, 0.13
#: How far it has to get in a direction for that direction to count as reached.
REACHED = 0.75
#: A stick that stops short of this in some direction cannot give full speed there.
EDGE_WARNING, EDGE_CRITICAL = 0.92, 0.80


@dataclass
class Verdict:
    status: Status
    title: str
    detail: str


@dataclass
class Rest:
    """Positions seen while nobody touches the stick."""

    positions: list[tuple[float, float]] = field(default_factory=list)

    def add(self, x: float, y: float) -> None:
        self.positions.append((x, y))

    @property
    def center(self) -> tuple[float, float]:
        count = len(self.positions) or 1
        return sum(x for x, _ in self.positions) / count, sum(y for _, y in self.positions) / count

    @property
    def offset(self) -> float:
        return math.hypot(*self.center)

    @property
    def farthest(self) -> float:
        """What a game has to ignore for the stick to seem still."""
        return max((math.hypot(x, y) for x, y in self.positions), default=0.0)

    @property
    def jitter(self) -> float:
        cx, cy = self.center
        return max((math.hypot(x - cx, y - cy) for x, y in self.positions), default=0.0)

    @property
    def held(self) -> bool:
        return self.farthest > HELD

    @property
    def dead_zone(self) -> float:
        """The smallest dead zone that hides the drift, with a little to spare."""
        return min(1.0, math.ceil(self.farthest * 100 + 2) / 100)

    def direction(self) -> str:
        """Where it leans, in words. The y axis points down, as the kernel reports it."""
        x, y = self.center
        if math.hypot(x, y) < 0.01:
            return ""
        names = (
            "to the right", "down and right", "downwards", "down and left",
            "to the left", "up and left", "upwards", "up and right",
        )  # fmt: skip
        return names[round(math.atan2(y, x) / (math.pi / 4)) % 8]

    def verdict(self, sensor: str = "") -> Verdict:
        """``sensor`` names magnetic sensors: they do not wear, so a stick off centre is not worn out."""
        far = self.farthest
        percent = f"{far:.0%}"
        where = self.direction()
        leaning = f"At rest it is off centre by up to {percent}{', ' + where if where else ''}."
        if self.held:
            return Verdict(Status.UNKNOWN, "The stick was being held", "Let go of it and measure again.")
        advice = (
            f" {sensor} sensors do not wear: calibrate the controller before thinking of a repair." if sensor else ""
        )
        if far >= REST_CRITICAL:
            return Verdict(
                Status.CRITICAL,
                "It rests off centre" if sensor else "It drifts",
                f"{leaning} Games will move on their own unless their dead zone is at least {self.dead_zone:.0%}."
                f"{advice}",
            )
        if far >= REST_WARNING:
            return Verdict(
                Status.WARNING,
                "It rests a little off centre" if sensor else "It drifts slightly",
                f"{leaning} Most games hide it; set the dead zone to {self.dead_zone:.0%} in the ones that do not."
                f"{advice}",
            )
        kept = f" {sensor} sensors have no contacts that wear." if sensor else ""
        return Verdict(Status.OK, "No drift", f"At rest it stays within {percent} of the centre.{kept}")


@dataclass
class Range:
    """The farthest the stick got in each direction."""

    reach: list[float] = field(default_factory=lambda: [0.0] * SECTORS)

    def add(self, x: float, y: float) -> None:
        distance = math.hypot(x, y)
        if distance > 0.05:
            sector = int((math.atan2(y, x) % (2 * math.pi)) / (2 * math.pi) * SECTORS) % SECTORS
            self.reach[sector] = max(self.reach[sector], distance)

    @property
    def coverage(self) -> float:
        """How much of the way round has been tried."""
        return sum(r >= REACHED for r in self.reach) / SECTORS

    @property
    def complete(self) -> bool:
        return self.coverage >= 0.95

    def verdict(self) -> Verdict:
        if self.coverage < 0.5:
            return Verdict(Status.UNKNOWN, "Edge not measured", "Roll the stick all the way round its rim.")
        tried = [r for r in self.reach if r >= REACHED]
        shortest, longest = min(tried), max(tried)
        missing = "" if self.complete else " Part of the way round was not reached: roll it once more to be sure."
        seen = f"It reaches between {shortest:.0%} and {longest:.0%} of full travel."
        if f"{shortest:.0%}" == f"{longest:.0%}":
            seen = f"It reaches {shortest:.0%} of full travel in every direction."
        if shortest < EDGE_CRITICAL:
            return Verdict(Status.CRITICAL, "It stops short of the edge", seen + missing)
        if shortest < EDGE_WARNING or not self.complete:
            title = "It stops a little short" if shortest < EDGE_WARNING else "Not all round"
            return Verdict(Status.WARNING, title, seen + missing)
        return Verdict(Status.OK, "Full travel all round", seen)


#: A trackpad is checked in squares, this many to a side.
CELLS = 8


@dataclass
class Surface:
    """Where a finger has been on a trackpad."""

    round: bool = False
    touched: set[int] = field(default_factory=set)
    last: tuple[float, float] | None = None

    @staticmethod
    def _cell(x: float, y: float) -> int:
        column, row = (min(CELLS - 1, max(0, int((v + 1) / 2 * CELLS))) for v in (x, y))
        return row * CELLS + column

    def add(self, x: float, y: float) -> None:
        """A quick finger passes several squares between two readings."""
        fx, fy = self.last or (x, y)
        steps = max(1, math.ceil(math.hypot(x - fx, y - fy) * CELLS))
        for step in range(steps + 1):
            share = step / steps
            self.touched.add(self._cell(fx + (x - fx) * share, fy + (y - fy) * share))
        self.last = (x, y)

    def lift(self) -> None:
        self.last = None

    @property
    def cells(self) -> list[int]:
        """The squares there are: a round trackpad has no corners."""
        if not self.round:
            return list(range(CELLS * CELLS))
        middle = (CELLS - 1) / 2
        return [
            row * CELLS + column
            for row in range(CELLS)
            for column in range(CELLS)
            if math.hypot(column - middle, row - middle) <= CELLS * 0.46
        ]

    @property
    def coverage(self) -> float:
        cells = self.cells
        return len(self.touched.intersection(cells)) / len(cells)
