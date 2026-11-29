"""Read and write GPX files, the common format of GPS apps and watches."""

import re
from xml.etree import ElementTree
from xml.parsers import expat

from .models import ValidationError, parse_point

GPX_NS = "http://www.topografix.com/GPX/1/1"
# GPX has no field for accuracy in metres, so it is stored as an extension.
STRIDELOG_NS = "https://github.com/ma23apq/stridelog/gpx/1"
# Characters that XML 1.0 cannot contain, even escaped.
XML_ILLEGAL = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def _reject_doctype(data):
    """GPX never needs a DTD, and DTDs enable entity-expansion attacks."""
    parser = expat.ParserCreate()

    def forbid(*_args):
        raise ValidationError("GPX files with a DOCTYPE are not accepted")

    parser.StartDoctypeDeclHandler = forbid
    parser.Parse(data, True)


def _local_name(tag):
    return tag.rsplit("}", 1)[-1]


def parse_gpx(data):
    """Return the track points in GPX bytes. Points must carry timestamps."""
    try:
        _reject_doctype(data)
        root = ElementTree.fromstring(data)
    except (expat.ExpatError, ElementTree.ParseError, LookupError) as exc:
        raise ValidationError("file is not valid XML") from exc
    if _local_name(root.tag) != "gpx":
        raise ValidationError("file is not a GPX document")

    points = []
    for element in root.iter():
        if _local_name(element.tag) != "trkpt":
            continue
        children = {_local_name(child.tag): child.text for child in element}
        accuracy = element.find(f"{{*}}extensions/{{{STRIDELOG_NS}}}accuracy")
        if not children.get("time"):
            raise ValidationError("every track point needs a <time> element")
        points.append(
            parse_point(
                {
                    "lat": element.get("lat"),
                    "lon": element.get("lon"),
                    "time": children["time"],
                    "elevation": children.get("ele"),
                    "accuracy": None if accuracy is None else accuracy.text,
                }
            )
        )
    if not points:
        raise ValidationError("no track points found")
    return points


def build_gpx(name, activity_type, points):
    """Return an activity as GPX bytes, using the raw points that were recorded."""
    root = ElementTree.Element(
        "gpx",
        {
            "version": "1.1",
            "creator": "StrideLog",
            "xmlns": GPX_NS,
            "xmlns:stridelog": STRIDELOG_NS,
        },
    )
    track = ElementTree.SubElement(root, "trk")
    ElementTree.SubElement(track, "name").text = XML_ILLEGAL.sub("", name)
    ElementTree.SubElement(track, "type").text = activity_type
    segment = ElementTree.SubElement(track, "trkseg")
    for point in points:
        element = ElementTree.SubElement(
            segment, "trkpt", lat=f"{point.lat:.7f}", lon=f"{point.lon:.7f}"
        )
        if point.elevation is not None:
            ElementTree.SubElement(element, "ele").text = f"{point.elevation:.2f}"
        time = point.time.isoformat().replace("+00:00", "Z")
        ElementTree.SubElement(element, "time").text = time
        if point.accuracy is not None:
            extensions = ElementTree.SubElement(element, "extensions")
            accuracy = ElementTree.SubElement(extensions, "stridelog:accuracy")
            accuracy.text = f"{point.accuracy:.2f}"
    return ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)
