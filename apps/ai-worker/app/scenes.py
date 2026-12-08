"""Scripted DEMO paths. People walk into the configured polygons so every rule can be shown."""

import random

from app.zone_engine import point_in_polygon, representative_point

PERIOD_S = 36.0

FULL_KIT = {"helmet": "YES", "clothing": "YES", "mask": "YES"}
UNREADABLE = {item: "UNKNOWN" for item in FULL_KIT}
# On a PPE floor: one worker fully kitted, one missing each item, and one the classifier cannot read.
PPE_CREW = [
    FULL_KIT,
    {**FULL_KIT, "helmet": "NO"},
    {**FULL_KIT, "clothing": "NO"},
    {**FULL_KIT, "mask": "NO"},
    UNREADABLE,
]


def _lerp(a: tuple[float, float], b: tuple[float, float], t: float) -> tuple[float, float]:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _outside(polygon: list[list[float]], anchor: tuple[float, float]) -> tuple[float, float]:
    candidates = [
        (max(0.02, min(0.98, anchor[0] - 0.4)), anchor[1]),
        (0.03, anchor[1]),
        (0.03, 0.06),
        (0.97, 0.06),
    ]
    for point in candidates:
        if not point_in_polygon(polygon, point[0], point[1]):
            return point
    return (0.03, 0.06)


def walk(
    now: float,
    polygon: list[list[float]],
    anchor: tuple[float, float],
    hold_inside: bool,
    phase: float,
    start: tuple[float, float] | None = None,
) -> tuple[float, float]:
    if hold_inside:
        return anchor
    outside = start or _outside(polygon, anchor)
    progress = ((now + phase) % PERIOD_S) / PERIOD_S
    if progress < 0.4:
        return _lerp(outside, anchor, progress / 0.4)
    if progress < 0.7:
        return anchor
    return _lerp(anchor, outside, (progress - 0.7) / 0.3)


def _spots(polygon: list[list[float]], count: int) -> list[tuple[float, float]]:
    """Standing places spread across the zone, alternating between a near and a far row."""
    xs = [point[0] for point in polygon]
    ys = [point[1] for point in polygon]
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    spots = []
    for index in range(count):
        x = left + (right - left) * (index + 0.5) / count
        rows = (0.85, 0.6, 0.7, 0.45) if index % 2 == 0 else (0.6, 0.85, 0.7, 0.45)
        for row in rows:
            y = top + (bottom - top) * row
            if point_in_polygon(polygon, x, y):
                spots.append((x, y))
                break
    return spots


def _entry(polygon: list[list[float]], spot: tuple[float, float]) -> tuple[float, float] | None:
    """Straight below the spot, or straight above it. Lanes stay apart, so boxes never cross."""
    for y in (0.99, min(spot[1], min(point[1] for point in polygon)) - 0.04):
        if 0.26 <= y <= 0.99 and not point_in_polygon(polygon, spot[0], y):
            return (spot[0], y)
    return None


def _ppe_crew(polygon: list[list[float]], now: float, hold_inside: bool, phase: float) -> list[dict]:
    people = []
    for index, (outfit, spot) in enumerate(zip(PPE_CREW, _spots(polygon, len(PPE_CREW)))):
        entry = _entry(polygon, spot)
        if outfit is UNREADABLE or entry is None:
            position = spot
        else:
            position = walk(now, polygon, spot, hold_inside, phase + index * PERIOD_S / len(PPE_CREW), start=entry)
        people.append({"class_name": "person", "outfit": outfit, "nx": position[0], "ny": position[1]})
    return people


def scripted_objects(zones: list[dict], now: float, hold_inside: bool) -> list[dict]:
    objects: list[dict] = []
    for index, zone in enumerate(zones):
        polygon = zone.get("polygon") or []
        anchor = representative_point(polygon)
        if anchor is None:
            continue
        zone_type = zone.get("zone_type")
        if zone_type in {"HANDWASH_STATION", "CANE_TABLE"}:
            # Seen from above: the hands are scripted by scripted_wash, the cane by scripted_cane. Nobody walks in.
            continue
        if zone_type == "GATE_LANE":
            truck = scripted_truck(zone, now, hold_inside)
            if truck is not None:
                objects.append({"class_name": "vehicle", "vehicle_type": "truck", "outfit": None, "nx": truck["nx"], "ny": truck["ny"], "truck": truck})
            continue
        if zone_type == "PPE_ZONE":
            objects.extend(_ppe_crew(polygon, now, hold_inside, phase=index * 3.0))
            continue
        if zone_type == "RESTRICTED_AREA":
            objects.extend(_restricted_traffic(polygon, now, hold_inside, phase=index * 3.0))
            continue
        position = walk(now, polygon, anchor, hold_inside, phase=index * 3.0)
        objects.append({"class_name": "person", "outfit": FULL_KIT, "nx": position[0], "ny": position[1]})
        if zone_type == "FORKLIFT_LANE":
            parked = (min(0.96, anchor[0] + 0.16), anchor[1])
            if not point_in_polygon(polygon, parked[0], parked[1]):
                parked = anchor
            objects.append({"class_name": "vehicle", "vehicle_type": "forklift", "outfit": None, "nx": parked[0], "ny": parked[1]})
    return objects


def _restricted_traffic(polygon: list[list[float]], now: float, hold_inside: bool, phase: float) -> list[dict]:
    """A person and a car come and go; a forklift, which is allowed, stays parked inside."""
    spots = _spots(polygon, 3)
    if len(spots) < 3:
        return []
    walker, car, parked = spots
    objects = []
    position = walk(now, polygon, walker, hold_inside, phase, start=_entry(polygon, walker))
    objects.append({"class_name": "person", "outfit": FULL_KIT, "nx": position[0], "ny": position[1]})
    position = walk(now, polygon, car, hold_inside, phase + PERIOD_S / 2, start=_entry(polygon, car))
    objects.append({"class_name": "vehicle", "vehicle_type": "car", "outfit": None, "nx": position[0], "ny": position[1]})
    objects.append({"class_name": "vehicle", "vehicle_type": "forklift", "outfit": None, "nx": parked[0], "ny": parked[1]})
    return objects


# Three trucks at each gate, one after another: registered, not on the list, and one with mud over half its plate.
GATE_PLATES = [("51C12345", 0.96), ("60C67890", 0.95), ("61C24", 0.62)]
GATE_TRUCK_S = 12.0
# Within its 12 s a truck drives up, stands at the stop line from 2 to 8 s, is gone at 9.5 s and leaves the lane empty.
GATE_STANDS = (2.0, 8.0)
GATE_GONE = 9.5
# The truck's front and its plate at the stop line, as shares of the frame.
TRUCK_SIZE = (0.30, 0.52)
PLATE_SIZE = (0.10, 0.09)


def scripted_truck(zone: dict, now: float, hold_inside: bool) -> dict | None:
    """The truck at a gate zone now, or None while the lane is empty. nx, ny is the bottom of its front.

    Simulate puts a truck nobody has registered at the line, with a number that changes from one time to the next:
    the same number again would fall in the cooldown and raise nothing.
    """
    spot = representative_point(zone.get("polygon"))
    if zone.get("zone_type") != "GATE_LANE" or spot is None:
        return None
    moment = now % GATE_TRUCK_S
    if hold_inside:
        plate, confidence, far = f"88C{int(now // 30) % 100000:05d}", 0.95, 0.0
    elif moment >= GATE_GONE:
        return None
    else:
        plate, confidence = GATE_PLATES[int(now // GATE_TRUCK_S) % len(GATE_PLATES)]
        stops, leaves = GATE_STANDS
        # 1 is up the lane by the gate, 0 at the stop line.
        far = 1.0 - moment / stops if moment < stops else max(0.0, (moment - leaves) / (GATE_GONE - leaves))
    ny = min(0.95, spot[1] + TRUCK_SIZE[1] / 2) - 0.25 * far
    size = 1.0 - 0.5 * far
    plate_w, plate_h = PLATE_SIZE[0] * size, PLATE_SIZE[1] * size
    plate_y = ny - 0.14 * size
    return {
        "nx": spot[0],
        "ny": ny,
        "size": (TRUCK_SIZE[0] * size, TRUCK_SIZE[1] * size),
        "plate": plate,
        "confidence": confidence,
        "standing": far == 0.0,
        "plate_box": (spot[0] - plate_w / 2, plate_y - plate_h / 2, spot[0] + plate_w / 2, plate_y + plate_h / 2),
    }


# The feeder table runs clean for 15 s, carries a stone and a piece of metal in the next 15, then trash for the last 15.
# The trash stops coming in time to be off the table when the clean cane starts again.
CANE_PERIOD_S = 45.0
CANE_CROSS_S = 5.0


def _cane_script() -> list[tuple[str, float, float, float, float]]:
    """(class, second it enters at the top, x, width, height), sizes as shares of the table."""
    dice = random.Random(4)
    script = [("belt", start, dice.uniform(0.1, 0.9), 0.16, 0.03) for start in range(0, 45, 2)]
    script += [("leaf", start, dice.uniform(0.1, 0.9), 0.10, 0.02) for start in (2, 7, 12, 19, 26)]
    second = 30.0
    while second < 39.5:
        script.append(("leaf", second, dice.uniform(0.05, 0.95), 0.34, 0.06))
        script.append(("top", second + 0.1, dice.uniform(0.05, 0.95), 0.10, 0.07))
        script.append(("soil", second + 0.2, dice.uniform(0.05, 0.95), 0.14, 0.06))
        script.append(("root", second + 0.3, dice.uniform(0.05, 0.95), 0.06, 0.06))
        second += 0.5
    # Last, so nothing covers them.
    return script + [("stone", 17.0, 0.35, 0.05, 0.08), ("metal", 22.5, 0.65, 0.12, 0.03)]


CANE_SCRIPT = _cane_script()


def scripted_cane(now: float, hold_inside: bool) -> list[tuple[str, tuple[float, float, float, float]]]:
    """What lies on the cane now, as (class, (x, y, width, height)) with x, y the centre, in shares of the table.

    Simulate puts a stone in the middle.
    """
    things = []
    for name, start, x, w, h in CANE_SCRIPT:
        way = ((now - start) % CANE_PERIOD_S) / CANE_CROSS_S
        if way <= 1.0 + h:
            things.append((name, (x, way - h / 2, w, h)))
    return things + ([("stone", (0.5, 0.5, 0.06, 0.09))] if hold_inside else [])


# The six WHO hand-washing steps, in order.
WASH_STEPS = ("palms", "backs", "interlaced", "fingers", "thumbs", "fingertips")
WASH_STEP_S = 5.0
# At each hand-wash station: a full wash, a pause, a wash that stops after three steps, a longer pause.
WASH_PLAN = [(0.0, WASH_STEPS), (40.0, WASH_STEPS[:3])]
WASH_PERIOD_S = 70.0


def scripted_wash(zone: dict, now: float, hold_inside: bool) -> tuple[str, tuple[float, float]] | None:
    """The step being done at a hand-wash station now and where the hands are, or None between washes.

    Simulate holds the hands in the sink doing only the first step, so the wash ends short.
    """
    if zone.get("zone_type") != "HANDWASH_STATION":
        return None
    spot = representative_point(zone.get("polygon"))
    if spot is None:
        return None
    if hold_inside:
        return WASH_STEPS[0], spot
    moment = now % WASH_PERIOD_S
    for start, steps in WASH_PLAN:
        index = int((moment - start) // WASH_STEP_S)
        if 0 <= index < len(steps):
            return steps[index], spot
    return None
