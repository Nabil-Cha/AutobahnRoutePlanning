"""Normalize Autobahn API items and build markers for the map."""

import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from html import escape, unescape
from html.parser import HTMLParser


@dataclass(frozen=True, slots=True)
class MarkerStyle:
    label: str
    color: str
    icon: str


EVENT_SERVICES = {
    "roadworks": MarkerStyle("Baustelle", "orange", "wrench"),
    "warning": MarkerStyle("Warnung", "red", "warning-sign"),
    "closure": MarkerStyle("Sperrung", "darkred", "ban-circle"),
}


@dataclass(slots=True)
class MapMarker:
    lat: float
    lon: float
    popup: str
    tooltip: str
    color: str = "red"
    name: str | None = None
    icon: str = "info-sign"

    def to_dict(self) -> dict:
        return asdict(self)


class _PlainText(HTMLParser):
    """Keep inline words together and separate HTML paragraphs and line breaks."""

    breaks = {"br", "p", "div", "li", "tr", "ul", "ol"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden = True
        elif tag in self.breaks:
            self.parts.append(" ")
        elif not tag.isascii():
            # API titles can contain place labels such as "Kreuz <Süd>".
            self.parts.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = False
        elif tag in self.breaks:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def clean_text(value: object) -> str:
    if not isinstance(value, str):
        return ""
    if "<" in value:
        parser = _PlainText()
        try:
            parser.feed(value)
            parser.close()
        except (ValueError, AssertionError):
            return ""
        value = "".join(parser.parts)
    else:
        value = unescape(value)
    return " ".join(value.split())


def _coordinates(value: object) -> tuple[float, float] | None:
    if not isinstance(value, dict):
        return None
    lat, lon = value.get("lat"), value.get("long")
    if isinstance(lat, bool) or isinstance(lon, bool):
        return None
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError, OverflowError):
        return None
    if math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


def _timestamp(value: object) -> str | None:
    text = clean_text(value)
    try:
        datetime.fromisoformat(text)
    except ValueError:
        return None
    return text


def _display_text(text: str) -> str:
    return escape(text).replace("`", "&#96;").replace("$", "&#36;")


@dataclass(frozen=True, slots=True)
class TrafficEvent:
    event_id: str | None
    road: str
    category: str
    title: str
    subtitle: str
    description: str
    lat: float
    lon: float
    start_time: str | None
    end_time: str | None

    @property
    def color(self) -> str:
        return EVENT_SERVICES[self.category].color

    @property
    def icon(self) -> str:
        return EVENT_SERVICES[self.category].icon

    def to_dict(self) -> dict:
        return {**asdict(self), "color": self.color, "icon": self.icon}

    def to_marker(self) -> MapMarker:
        label = EVENT_SERVICES[self.category].label
        lines = [label, self.title, self.subtitle, *self.description.splitlines()]
        return MapMarker(
            lat=self.lat, lon=self.lon, name=self.title, color=self.color, icon=self.icon,
            popup="<br>".join(_display_text(line) for line in lines if line),
            tooltip=_display_text(f"{label}: {self.title}"),
        )

    def to_marker_dict(self) -> dict:
        return self.to_marker().to_dict()


def normalize_road(road: str) -> str:
    road = clean_text(road).upper()
    return re.sub(r"^A\s+(?=\d+$)", "A", road)


def parse_event(item: object, road: str, category: str) -> TrafficEvent | None:
    """Return a cleaned, mappable event or None for an unusable item."""
    road = normalize_road(road)
    category = clean_text(category).lower()
    if not isinstance(item, dict) or not road or category not in EVENT_SERVICES:
        return None
    coordinates = _coordinates(item.get("coordinate"))
    if coordinates is None:
        return None

    description = item.get("description")
    lines = description if isinstance(description, list) else [description]
    details = [text for line in lines if (text := clean_text(line))]
    identifier = item.get("identifier")
    if type(identifier) is int:
        identifier = str(identifier)
    return TrafficEvent(
        event_id=clean_text(identifier) or None,
        road=road,
        category=category,
        title=clean_text(item.get("title")) or road,
        subtitle=clean_text(item.get("subtitle")),
        description="\n".join(details),
        lat=coordinates[0],
        lon=coordinates[1],
        start_time=_timestamp(item.get("startTimestamp")),
        end_time=_timestamp(item.get("endTimestamp")),
    )
