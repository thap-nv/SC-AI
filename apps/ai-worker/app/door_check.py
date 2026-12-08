"""After washing, straight through the right door: a sink camera and a door camera linked by time.

Each wash that ends at a sink is put in a ledger shared by the cameras of the worker, with the steps it
missed. A door camera sees a person go through a door: their feet stay in a DOOR zone for the rule's
minimum duration. A short while later, once a wash just ended has had time to reach the ledger, the
crossing takes the oldest wash in the same factory not yet taken, that ended before it and within the
window. Through another door than the rule's, or through the rule's door after a wash with a missed
step, is an incident.

When the door camera also sees the sink, draw its floor there as a HANDWASH_STATION zone too: then only a
person who stood in it for AT_SINK_S takes a wash, and anyone else walking through a door just after a wash
leaves it for the washer. Without it the oldest wash goes to whoever crosses first. On the sample clips a
man who never went near the sink walked out the back door a second after a wash ended and took it, so the
washer, crossing 3 s later, was not checked.

With several taps washed at together, draw one hands zone per tap on the sink camera and one floor zone per
tap on the door camera, named alike ("Tap 2" on both). A person then takes the wash at the tap they stood
at, the one whose time there overlaps the wash most, so washers finishing together and walking out in any
order keep their own result. With one floor zone the names need not match: every wash is at that sink.

Only someone still at the tap when the wash ended takes it: one seen walking away from it while the hands
were still washing went past or waited in front of the washer, and leaves the wash for them. On the door
camera the washer is often hidden by people in front of the sink. A person hidden for a moment keeps their
time at the tap, and a hidden stretch counts as still standing there. A person found again under a new id,
first seen already standing at a tap while its wash ran, was hidden there all along: the wash is theirs, not
that of whoever walked away from in front of them.

The sink camera tags the hands with the door camera's number for the washer (see TapBoard), and the ledger
keeps it. A crossing takes the wash tagged with its own number before any other, and never one tagged with
someone else's: the stays above only decide washes not tagged.

Whoever went through a door is followed no more. Once the crossing is judged, the id seen out of every door
again for STAY_GAP_S is on someone else, or on them come back out: it loses the mark, and whoever it is on gets a
number of their own, one the tracker will never give.

A crossing through a door that needs a full wash and finds no wash of the person's is reported too: no wash
is not a full wash. On the sample clips three people a play walked into the clean area without going near
the sink and were let through. Through any other door, no wash is not checked. Nor is a wash that no door
crossing takes.

Only a step in counts. Someone seen out of every door again for STAY_GAP_S after their feet were in one,
before the crossing is judged, walked past the door or came out of it, and is not checked: draw the door
zone over all the floor seen beyond the door, so someone walking on into the clean area stays in it until
lost from view. A clip played on a loop ends mid-step: whoever has their feet in a door when it starts over
went through it, however briefly. On the sample clips the second washer reached the clean area door 0.5 s
before the end and was never checked. A washer the door camera loses and finds again as someone else away
from the sink is not checked either. The cameras must run on the same worker, as the ledger is in memory.
"""

import threading
from dataclasses import dataclass, field

DOOR_ZONE = "DOOR"
SINK_ZONE = "HANDWASH_STATION"
# How long a person stands at the sink, as the door camera sees it, to count as the one who washed.
AT_SINK_S = 2.0
# Slack around a wash when it is set against the time someone stood at its tap: the two cameras see the hands
# and the feet come and go a moment apart.
STATION_SLACK_S = 2.0
# Feet out of a sink floor zone this long, a box flickering at its edge, still leave the person standing there.
STAY_GAP_S = 1.0
# A person out of view keeps what is known of them this long: the tracker finds a hidden person again under
# the same id for a few seconds.
HIDDEN_KEEP_S = 10.0
# Feet out of a door this long before the video ends still went through it. On the sample door clip the last washer
# walked through the clean area door with his feet read out of it on every other frame, and out of it on the last 0.2 s.
CUT_GRACE_S = 1.0
# The washer's id sliding onto someone walking past, with no numbered hands in the sink to tell: the washer is found
# again under a new id within this of the old id leaving the tap. On the sample clips that took 0.4-0.6 s. Hands
# still carrying the washer's number tell it however long that takes.
SWAP_S = 0.8
WRONG_DOOR = "WRONG_DOOR_AFTER_WASH"
INCOMPLETE_WASH = "DOOR_AFTER_INCOMPLETE_WASH"
DOOR_CONDITIONS = {WRONG_DOOR, INCOMPLETE_WASH}
# Washes are kept this long, longer than any sensible window.
KEEP_S = 600.0


@dataclass
class WashRecord:
    factory_id: str
    camera_id: str
    wash_id: str
    ended_at: float
    missing: list[str] = field(default_factory=list)
    seen_s: float = 0.0
    taken: bool = False
    # The name of the sink camera's zone the hands were in, to match a door camera's floor zone of that name.
    station: str = ""
    started_at: float | None = None
    # The door camera's number for the washer, as the sink camera tagged the hands, or None if not tagged.
    person: str | None = None

    def overlap(self, stays: list["Stay"], any_station: bool) -> float:
        """Seconds the wash, with STATION_SLACK_S around it, overlaps the stays at its tap."""
        start = (self.ended_at - self.seen_s if self.started_at is None else self.started_at) - STATION_SLACK_S
        end = self.ended_at + STATION_SLACK_S
        return sum(
            max(0.0, min(end, stay.until) - max(start, stay.since))
            for stay in stays
            if any_station or same_station(stay.station, self.station)
        )

    def at_end(self, stays: list["Stay"], any_station: bool) -> bool:
        """Whether one of the stays was at its tap when it ended: there before, not seen away from it before."""
        return any(
            stay.since <= self.ended_at + STATION_SLACK_S and (stay.left_at is None or stay.left_at >= self.ended_at - STATION_SLACK_S)
            for stay in stays
            if any_station or same_station(stay.station, self.station)
        )

    def hidden_washer(self, others: list["Stay"], any_station: bool) -> bool:
        """Whether someone else was found at its tap while it ran and still stood there at its end."""
        return any(stay.appeared and stay.since <= self.ended_at and self.at_end([stay], any_station) for stay in others)


@dataclass
class Stay:
    """A time a person's feet were in one floor zone of a sink, as the door camera sees it."""

    station: str
    since: float
    until: float
    # When the person was first seen away from it, None while not yet.
    left_at: float | None = None
    # The person was first seen already standing there: hidden at the tap until then.
    appeared: bool = False


def same_station(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


class WashLedger:
    """Washes just ended, for the door cameras to take. Thread safe: every camera has its own thread."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.records: list[WashRecord] = []

    def publish(self, record: WashRecord) -> None:
        with self.lock:
            self.records = [kept for kept in self.records if record.ended_at - kept.ended_at <= KEEP_S]
            self.records.append(record)

    def take(
        self,
        factory_id: str,
        crossed_at: float,
        window_s: float,
        stays: list[Stay] | None = None,
        any_station: bool = False,
        others: list[Stay] | None = None,
        person: str | None = None,
    ) -> WashRecord | None:
        """A wash not yet taken that ended before the crossing and no more than window_s before it.

        A wash whose hands carry the number of the person crossing is theirs, the last of them; one tagged with
        another number is never theirs. Among washes not tagged: without stays, the oldest. With them, the one at a
        tap the person was still at when it ended that overlaps most their time there, unless someone else was
        found hidden at that tap (others: everyone else's stays).
        """
        with self.lock:
            found = [
                record
                for record in self.records
                if not record.taken and record.factory_id == factory_id and 0 <= crossed_at - record.ended_at <= window_s
            ]
            if person is not None:
                theirs = [record for record in found if record.person == person]
                if theirs:
                    record = max(theirs, key=lambda item: item.ended_at)
                    record.taken = True
                    return record
                found = [record for record in found if record.person is None]
            if stays is not None:
                found = [
                    record
                    for record in found
                    if record.overlap(stays, any_station) > 0 and record.at_end(stays, any_station) and not record.hidden_washer(others or [], any_station)
                ]
            if not found:
                return None
            if stays is None:
                record = min(found, key=lambda item: item.ended_at)
            else:
                record = max(found, key=lambda item: (item.overlap(stays, any_station), -item.ended_at))
            record.taken = True
            return record

    def clear(self) -> None:
        with self.lock:
            self.records.clear()


LEDGER = WashLedger()


class TapBoard:
    """Who the door cameras see standing at each tap right now, so a sink camera can tag the hands it sees with
    the door camera's number for that person. Thread safe: every camera has its own thread.
    """

    def __init__(self) -> None:
        self.lock = threading.Lock()
        # camera_id -> (factory_id, when posted, the camera has a single tap zone, [(track_id, station, since)],
        # the same for people hidden at a tap)
        self.cameras: dict[str, tuple[str, float, bool, list[tuple[str, str, float]], list[tuple[str, str, float]]]] = {}
        # sink camera_id -> (factory_id, when posted, [(station, person)] for the hands in each tap now)
        self.hands: dict[str, tuple[str, float, list[tuple[str, str | None]]]] = {}

    def post(
        self,
        camera_id: str,
        factory_id: str,
        standing: list[tuple[str, str, float]],
        single: bool,
        now: float,
        hidden: list[tuple[str, str, float]] | None = None,
    ) -> None:
        with self.lock:
            self.cameras[camera_id] = (factory_id, now, single, standing, hidden or [])

    def drop(self, camera_id: str) -> None:
        with self.lock:
            self.cameras.pop(camera_id, None)

    def wash(self, camera_id: str, factory_id: str, washing: list[tuple[str, str | None]], now: float) -> None:
        """The taps a sink camera sees hands in now, each with the person the hands are numbered as."""
        with self.lock:
            self.hands[camera_id] = (factory_id, now, washing)

    def washers(self, factory_id: str, station: str, now: float, any_station: bool) -> list[str | None]:
        """The people whose hands a sink camera sees in the tap of that name now; None for hands not numbered yet."""
        with self.lock:
            return [
                person
                for factory, at, washing in self.hands.values()
                if factory == factory_id and now - at <= STAY_GAP_S
                for where, person in washing
                if any_station or same_station(where, station)
            ]

    def who(self, factory_id: str, station: str, now: float, keep: str | None = None) -> str | None:
        """The person standing longest at the tap of that name, as a door camera seeing it now numbers them.

        keep, the person named before, stays named while still standing there or hidden there: someone walking
        past or stepping up beside the washer does not take over the number mid-wash.
        """
        with self.lock:
            cameras = [(single, standing, hidden) for factory, at, single, standing, hidden in self.cameras.values() if factory == factory_id and now - at <= STAY_GAP_S]
        found = [(since, track_id) for single, standing, _ in cameras for track_id, where, since in standing if single or same_station(where, station)]
        if keep is not None and any(
            track_id == keep and (single or same_station(where, station)) for single, standing, hidden in cameras for track_id, where, _ in standing + hidden
        ):
            return keep
        return min(found)[1] if found else None


TAPS = TapBoard()


@dataclass
class Crossing:
    track_id: str
    zone: dict
    crossed_at: float
    frame: object
    track: dict
    # Their times at a sink long enough to have washed there.
    stays: list[Stay] = field(default_factory=list)

    @property
    def at_sink(self) -> bool:
        return bool(self.stays)


class DoorWatch:
    """Who went through which door on one camera. Only the first door each person goes through counts.

    Only a person seen out of every door first counts: one first seen already in a door came from the other
    side of it. On the sample clips a person waiting in the corridor behind the glass door took the wash of
    the washer still walking to it.
    """

    def __init__(self) -> None:
        self.dwell: dict[str, tuple[str, float]] = {}
        self.crossed: dict[str, str] = {}
        self.in_room: set[str] = set()
        self.stays: dict[str, list[Stay]] = {}
        self.last_seen: dict[str, float] = {}
        self.pending: list[Crossing] = []
        # What the door check said for each person, for the overlay: one check each.
        self.results: dict[str, dict] = {}
        # The tracker's new id for a person found again at a tap -> the id they had before they were hidden.
        self.alias: dict[str, str] = {}
        # Two tracker ids that swapped people at a tap -> the id each person had before.
        self.swapped: dict[str, str] = {}
        # When a person who crossed was first seen out of every door again, while their crossing waits.
        self.out_since: dict[str, float] = {}
        # The door, track, frame and first time in it of each person with their feet in a door, not yet through it,
        # and when their feet were last read out of it, or None while in it.
        self.stepping: dict[str, tuple[dict, dict, object, float, float | None]] = {}
        # People whose crossing was judged, seen out of every door again since: no longer the one who went in.
        self.gone: set[str] = set()
        # The tracker's id -> the new number of whoever it is on after the one it was on went through a door.
        self.reborn: dict[str, str] = {}

    def swap(self, stations: dict[str, str | None], washing, now: float) -> None:
        """Gives the washer back their id when the tracker hands it to someone walking past.

        On the sample clips a man walking out from behind the washer took the washer's id and walked off with it,
        and the washer, hands still in the sink, got a new one: the number changed on both videos mid-wash.
        The new id is often found a second before the old one walks off. So when the id that stood washing at a
        tap is seen away from it, a new id standing there since it was found, first seen there after the washer
        came, is the washer, as long as a sink camera still sees hands there numbered as no one but the two.
        This is the ledger's rule too: one found at the tap mid-wash and still there at its end is the washer.
        stations: every person in view by tracker id -> the tap their feet are at, or None.
        washing(station): the people whose hands a sink camera sees there now.
        """
        for new, station in stations.items():
            if station is None or new in self.swapped or new in self.alias:
                continue
            found = self.stays.get(new) or []
            if found and (len(found) > 1 or not found[0].appeared or found[0].station != station or found[0].left_at is not None):
                continue
            found_at = found[0].since if found else now
            moved = [
                old
                for old, where in stations.items()
                if where != station
                and old not in self.swapped
                and old in self.stays
                and self.stays[old][-1].station == station
                and self.stays[old][-1].until - self.stays[old][-1].since >= AT_SINK_S
                and (not found or found[0].since >= self.stays[old][-1].since)
                and now - self.stays[old][-1].until <= STATION_SLACK_S
                and (self.stays[old][-1].left_at is None or found_at - self.stays[old][-1].left_at <= SWAP_S)
            ]
            hands = washing(station)
            named = {person for person in hands if person not in (None, new)}
            if len(named) == 1 and self._carry(new, named.pop(), station, stations, found, found_at, now):
                continue
            if len(moved) != 1 or not hands or any(person not in (None, moved[0], new) for person in hands):
                continue
            old = moved[0]
            self.swapped[new], self.swapped[old] = old, new
            self.stays[old][-1].left_at = None
            self.stays.pop(new, None)

    def _carry(self, new: str, old: str, station: str, stations: dict[str, str | None], found: list[Stay], found_at: float, now: float) -> bool:
        """Gives a new id at a tap the number the hands there still carry, when that person is not at the tap now.

        The washer's id can first slide onto the passer and then be lost, before the washer is found again:
        not seen leaving, nor still in view. The hands mid-wash still carrying their number tell who it is,
        however long the washer took to be found again: hands still in the sink keep their number until they
        leave it, so whoever walked off with it is not the washer. On the sample clips a second passer took the
        washer's id again, and the washer was found again a second after.
        """
        stays = self.stays.get(old)
        if not stays or stays[-1].station != station or now - stays[-1].until > HIDDEN_KEEP_S:
            return False
        if found and found[0].since < stays[-1].since:
            return False
        shown = {self.swapped.get(raw, self.alias.get(raw, raw)): raw for raw in stations}
        raw = shown.get(old)
        if raw is not None and stations[raw] == station:
            return False  # still at the tap: the new one only stepped up beside them
        self.swapped[new] = old
        if raw is not None:
            self.swapped[raw] = new
        stays[-1].left_at = None
        stays[-1].until = now
        self.stays.pop(new, None)
        return True

    def rename(self, track_id: str, station: str | None, live: set[str], now: float) -> str:
        """The id to know a person by: the one they had before, for one hidden at a tap and found there again.

        Someone walking past the sink hides the washer from the door camera, and the tracker finds the washer
        again under a new id: their number changed on both videos while their hands were still in the sink.
        A new person first seen standing at a tap where someone out of view for under HIDDEN_KEEP_S was last
        seen standing, not seen leaving, is that person. Their stay there carries on as if never hidden.
        """
        if track_id in self.swapped:
            return self.swapped[track_id]
        if track_id in self.alias and self.alias[track_id] not in live:
            return self.alias[track_id]
        if track_id in self.last_seen or station is None:
            return track_id
        taken = set(self.alias.values()) | live
        hidden = [
            (self.last_seen[other], other)
            for other, stays in self.stays.items()
            if other not in taken
            and other in self.last_seen
            and now - self.last_seen[other] < HIDDEN_KEEP_S
            and stays
            and stays[-1].left_at is None
            and stays[-1].station == station
        ]
        if not hidden:
            return track_id
        other = max(hidden)[1]
        self.alias[track_id] = other
        self.stays[other][-1].until = now
        return other

    def observe(self, track: dict, zone: dict | None, now: float, min_s: float, frame) -> Crossing | None:
        """A person's feet in a door zone, or None. Returns the crossing once they stayed min_s in one door."""
        track_id = track["track_id"]
        if track_id in self.crossed:
            self._stepped_back(track_id, zone, now)
            return None
        if zone is None:
            self.in_room.add(track_id)
            self.dwell.pop(track_id, None)
            if track_id in self.stepping and self.stepping[track_id][4] is None:
                self.stepping[track_id] = (*self.stepping[track_id][:4], now)
            return None
        if track_id not in self.in_room:
            return None
        zone_id, since = self.dwell.get(track_id, (zone["id"], now))
        if zone_id != zone["id"]:
            zone_id, since = zone["id"], now
        self.dwell[track_id] = (zone_id, since)
        self.stepping[track_id] = (zone, track, frame, since, None)
        if now - since < min_s:
            return None
        return self._cross(track_id, zone, since, track, frame)

    def _cross(self, track_id: str, zone: dict, since: float, track: dict, frame) -> Crossing:
        self.crossed[track_id] = zone["id"]
        self.dwell.pop(track_id, None)
        self.stepping.pop(track_id, None)
        stays = [stay for stay in self.stays.get(track_id, []) if stay.until - stay.since >= AT_SINK_S]
        crossing = Crossing(track_id, zone, since, frame.copy(), track, stays)
        self.pending.append(crossing)
        return crossing

    def cut(self, now: float) -> list[Crossing]:
        """The video ends: whoever has their feet in a door, or had them up to CUT_GRACE_S before, goes through it,
        and every crossing is judged now."""
        for track_id, (zone, track, frame, since, out_at) in list(self.stepping.items()):
            if out_at is None or now - out_at <= CUT_GRACE_S:
                self._cross(track_id, zone, since, track, frame)
        ready, self.pending = self.pending, []
        return ready

    def _stepped_back(self, track_id: str, zone: dict | None, now: float) -> None:
        """Drops the crossing of one seen out of every door for STAY_GAP_S before it is judged: not a step in.

        Seen so after it was judged, they went in: whoever the id is on now is someone else, or the same person
        come back out, and is told apart by retire.
        """
        if zone is not None:
            self.out_since.pop(track_id, None)
            return
        if now - self.out_since.setdefault(track_id, now) < STAY_GAP_S:
            return
        if not any(crossing.track_id == track_id for crossing in self.pending):
            self.out_since.pop(track_id, None)
            self.gone.add(track_id)
            return
        self.pending = [crossing for crossing in self.pending if crossing.track_id != track_id]
        self.crossed.pop(track_id, None)
        self.results.pop(track_id, None)
        self.out_since.pop(track_id, None)
        self.in_room.add(track_id)

    def came_out(self, track_id: str) -> bool:
        """Judged at a door and now out of every door: back out of it, so their verdict is not shown again."""
        return track_id in self.out_since and not any(crossing.track_id == track_id for crossing in self.pending)

    def fresh(self, track_id: str) -> str:
        """The number to know the tracker's id by: a new one once the person it was on went through a door."""
        return self.reborn.get(track_id, track_id)

    def retire(self, track_id: str, name: str, now: float, new: str) -> str:
        """Stops following name, who went through a door, and knows whoever the tracker's id is on as new from now on.

        On the sample clips the tracker moved the id of a man who walked into the clean area and back out onto
        a washer walking up to the sink: the washer carried "Entered without washing" through their wash, and
        the sink tagged their hands with the number of the man who went in.
        """
        known = self.fresh(track_id)
        for seen in (self.dwell, self.crossed, self.results, self.stays, self.last_seen, self.out_since, self.stepping):
            seen.pop(name, None)
        self.in_room.discard(name)
        self.gone.discard(name)
        self.alias = {new: old for new, old in self.alias.items() if new != known and old != name}
        self.swapped = {new: old for new, old in self.swapped.items() if new != known and old != name}
        self.reborn[track_id] = new
        self.in_room.add(new)
        self.last_seen[new] = now
        return new

    def at_sink(self, track_id: str, station: str | None, now: float) -> None:
        """The sink floor zone a person's feet are in, or None. Feet out of it for under STAY_GAP_S keep the stay going."""
        first = track_id not in self.last_seen
        self.last_seen[track_id] = now
        stays = self.stays.get(track_id) or []
        if stays and stays[-1].station == station and now - stays[-1].until <= STAY_GAP_S:
            stays[-1].until, stays[-1].left_at = now, None
            if station is not None and now - stays[-1].since >= AT_SINK_S:
                # Back in the room standing at a tap: their next door counts again. On the sample clips the
                # second washer came in through the other door, washed, then went through the clean area door.
                self.crossed.pop(track_id, None)
            return
        if stays and stays[-1].left_at is None:
            stays[-1].left_at = now
        if station is not None:
            self.stays.setdefault(track_id, []).append(Stay(station, now, now, appeared=first))

    def standing(self, now: float) -> list[tuple[str, str, float]]:
        """Everyone in view standing at a tap now: (track_id, station, since)."""
        return [
            (track_id, stays[-1].station, stays[-1].since)
            for track_id, stays in self.stays.items()
            if stays and stays[-1].left_at is None and now - stays[-1].until <= STAY_GAP_S
        ]

    def hidden(self, now: float) -> list[tuple[str, str, float]]:
        """Everyone out of view for under HIDDEN_KEEP_S last seen standing at a tap, not seen leaving it."""
        return [
            (track_id, stays[-1].station, stays[-1].since)
            for track_id, stays in self.stays.items()
            if stays
            and stays[-1].left_at is None
            and now - stays[-1].until > STAY_GAP_S
            and now - self.last_seen.get(track_id, float("-inf")) < HIDDEN_KEEP_S
        ]

    def others(self, track_id: str, now: float) -> list[Stay]:
        """The stays of everyone else in view. One lost from view was never seen leaving a tap, not seen there."""
        return [stay for other, stays in self.stays.items() if other != track_id and now - self.last_seen.get(other, float("-inf")) <= STAY_GAP_S for stay in stays]

    def due(self, now: float, wait_s: float) -> list[Crossing]:
        """Crossings old enough for a wash ended just before them to be in the ledger."""
        ready = [crossing for crossing in self.pending if now - crossing.crossed_at >= wait_s]
        self.pending = [crossing for crossing in self.pending if now - crossing.crossed_at < wait_s]
        return ready

    def forget(self, live: set[str] | None = None, now: float = 0.0) -> None:
        """Drops people out of view for HIDDEN_KEEP_S, or everyone. A crossing still waiting for its wash is kept
        unless everyone goes."""
        if live is None:
            self.dwell.clear()
            self.crossed.clear()
            self.in_room.clear()
            self.stays.clear()
            self.last_seen.clear()
            self.pending.clear()
            self.results.clear()
            self.alias.clear()
            self.swapped.clear()
            self.out_since.clear()
            self.stepping.clear()
            self.gone.clear()
            self.reborn.clear()
            return
        for track_id in live:
            self.last_seen[track_id] = now
        kept = live | {crossing.track_id for crossing in self.pending} | {track_id for track_id, at in self.last_seen.items() if now - at < HIDDEN_KEEP_S}
        for seen in (self.dwell, self.crossed, self.results, self.stays, self.last_seen, self.out_since, self.stepping):
            for track_id in set(seen) - kept:
                seen.pop(track_id, None)
        self.in_room &= kept
        self.gone &= kept
        self.reborn = {raw: new for raw, new in self.reborn.items() if new in self.last_seen}
        self.alias = {new: old for new, old in self.alias.items() if old in self.last_seen}
        self.swapped = {new: old for new, old in self.swapped.items() if old in self.last_seen}


def door_verdicts(rules: list[dict], door_id: str, record: WashRecord | None) -> list[tuple[dict, str]]:
    """The rules a crossing through door_id after this wash, or with none (record None), breaks, each with what went wrong.

    A wrong-door rule's zone is the door to use after washing; every other door on the camera is wrong. With
    no wash there is no wrong door. An incomplete-wash rule's zone is the door that needs a full wash, and no
    wash is not one. With more than one right door, a wrong door is reported once, under the first of their rules.
    """
    right_doors = {rule["zone_id"] for rule in rules if rule["condition_type"] == WRONG_DOOR}
    broken = []
    for rule in rules:
        if rule["condition_type"] == WRONG_DOOR and record is not None and door_id not in right_doors and not any(reason == "wrong door" for _, reason in broken):
            broken.append((rule, "wrong door"))
        elif rule["condition_type"] == INCOMPLETE_WASH and door_id == rule["zone_id"] and (record is None or record.missing):
            broken.append((rule, "no wash" if record is None else "incomplete wash"))
    return broken
