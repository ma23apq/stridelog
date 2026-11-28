"""Read GPX files, the common export format of GPS apps and watches."""

from xml.etree import ElementTree
from xml.parsers import expat

from .models import ValidationError, parse_point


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
        if not children.get("time"):
            raise ValidationError("every track point needs a <time> element")
        points.append(
            parse_point(
                {
                    "lat": element.get("lat"),
                    "lon": element.get("lon"),
                    "time": children["time"],
                    "elevation": children.get("ele"),
                }
            )
        )
    if not points:
        raise ValidationError("no track points found")
    return points
