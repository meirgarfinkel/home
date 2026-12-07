# SPDX-License-Identifier: AGPL-3.0-or-later
"""The details HomePix writes into a photo's own file (description, keywords, date taken, location), and which
tags each one is kept in. Ported from the old homepix, without turning photos (not needed yet).

Each detail is written to the standard tag that other photo apps read (XMP for the description
and keywords; EXIF for the date and location), and to the older tags too where
the file already has them, so they don't disagree. Tags are named with ExifTool's family 1 groups
(IFD0:Orientation, XMP-dc:Subject, ...), so a change reads and writes the same names, and can be
undone by writing back the values it had.
"""

import datetime as dt
import os
import re
from dataclasses import dataclass, field

from .dates import parse
from .exiftool import exiftool
from .video import is_video

DESCRIPTION = ("XMP-dc:Description", "IPTC:Caption-Abstract", "IFD0:ImageDescription")
KEYWORDS = ("XMP-dc:Subject", "IPTC:Keywords")
PHOTO_DATES = (
    "ExifIFD:DateTimeOriginal",
    "ExifIFD:CreateDate",
    "XMP-exif:DateTimeOriginal",
    "XMP-xmp:CreateDate",
    "XMP-photoshop:DateCreated",
)
VIDEO_DATES = ("QuickTime:CreateDate", "Keys:CreationDate")  # its clock (the date, see dates.py); local
GPS = ("GPS:GPSLatitude", "GPS:GPSLatitudeRef", "GPS:GPSLongitude", "GPS:GPSLongitudeRef")
NUMERIC = {"GPS:GPSLatitude", "GPS:GPSLongitude"}
ALL = DESCRIPTION + KEYWORDS + PHOTO_DATES + VIDEO_DATES + GPS + ("File:FileType",)

# What cameras put in ImageDescription when nobody wrote one
_JUNK = re.compile(r"^(|[A-Z ]*DIGITAL CAMERA|SONY DSC|DCIM|default|Untitled|Image)$", re.I)


class MetadataError(OSError):
    pass


# --- reading ---------------------------------------------------------------------------------------


@dataclass
class Details:
    description: str = ""
    keywords: list = field(default_factory=list)
    taken: dt.datetime | None = None  # the date written in it (for a video, its clock, as stored)
    gps: tuple | None = None  # (latitude, longitude)
    kind: str = ""  # ExifTool's file type: JPEG, PNG, HEIC, DNG, MOV, ...
    tags: dict = field(default_factory=dict)  # the tags above that the file has, as ExifTool gives them


def _as_list(v) -> list:
    if v is None or v == "":
        return []
    return [str(x) for x in v] if isinstance(v, list) else [str(v)]


def parse_details(path, tags: dict) -> Details:
    d = Details(kind=tags.get("File:FileType", ""), tags={k: v for k, v in tags.items() if k in ALL})
    for t in DESCRIPTION:
        text = str(tags.get(t) or "").strip()
        if text and not (t == "IFD0:ImageDescription" and _JUNK.match(text)):
            d.description = text
            break
    for t in KEYWORDS:
        if tags.get(t):
            d.keywords = _as_list(tags[t])
            break
    if is_video(path):
        d.taken = parse(tags.get("QuickTime:CreateDate"), any_year=True)
    else:
        d.taken = next((x for x in (parse(tags.get(t), any_year=True) for t in PHOTO_DATES) if x), None)
    try:
        lat, lon = float(tags["GPS:GPSLatitude"]), float(tags["GPS:GPSLongitude"])
        lat = -lat if str(tags.get("GPS:GPSLatitudeRef", "N")).upper().startswith("S") else lat
        lon = -lon if str(tags.get("GPS:GPSLongitudeRef", "E")).upper().startswith("W") else lon
        if lat or lon:
            d.gps = (round(lat, 7), round(lon, 7))
    except (KeyError, TypeError, ValueError):
        pass
    return d


def read(paths) -> dict[str, Details]:
    """{path: Details} for the files ExifTool can read."""
    found = exiftool().read(paths, ALL)
    return {p: parse_details(p, t) for p, t in found.items()}


def read_all(path) -> dict:
    """Every tag in the file, as ExifTool shows them: {"Group:Name": "value"} (binary data summarised)."""
    found = exiftool().read([path], options=("-a", "-s"))
    return next(iter(found.values()), {})


# --- changing --------------------------------------------------------------------------------------


@dataclass
class Edit:
    """What to change; None means leave it as it is."""

    description: str | None = None
    keywords: list | None = None  # the whole list
    add_keywords: tuple = ()
    remove_keywords: tuple = ()
    date: dt.datetime | None = None  # set to this (local time)
    gps: tuple | None = None  # (lat, lon), or () to remove it

    def touches_date(self) -> bool:
        return self.date is not None


def _fmt(d: dt.datetime) -> str:
    return d.strftime("%Y:%m:%d %H:%M:%S")


def _moved_date(value, edit: Edit):
    """A date tag's new value: the date set, keeping any offset it had."""
    text = str(value or "")
    old = parse(text, any_year=True)
    if edit.date is None:
        return None
    new = edit.date
    rest = re.sub(r"^\d{4}:\d\d:\d\d[ T]\d\d:\d\d:\d\d", "", text) if old else ""
    rest = re.sub(r"^\.\d+", "", rest)  # a new time has no fraction of a second
    return _fmt(new) + rest


class CantChange(ValueError):
    """This file can't take this change (a reason to show)."""


def changes(path, d: Details, edit: Edit, shown: dt.datetime | None = None) -> dict:
    """{tag: new value} to make edit to the file with details d (None: remove the tag). shown: the
    date the app shows for it, when that's a real one (it may come from the name): what moving the
    date moves when the file holds none itself."""
    has, out = d.tags, {}

    def also(names, value):  # the first is always written; the others only where the file has them
        out[names[0]] = value
        for t in names[1:]:
            if t in has:
                out[t] = value

    video = is_video(path)
    if edit.description is not None and edit.description.strip() != d.description:
        text = edit.description.strip() or None
        also(DESCRIPTION, text)
        if "IFD0:ImageDescription" in has and _JUNK.match(str(has["IFD0:ImageDescription"]).strip()) and text is None:
            out.pop("IFD0:ImageDescription", None)  # leave the camera's own words alone
    words = None
    if edit.keywords is not None:
        words = _unique(edit.keywords)
    elif edit.add_keywords or edit.remove_keywords:
        gone = {w.casefold() for w in edit.remove_keywords}
        words = _unique([w for w in d.keywords if w.casefold() not in gone] + list(edit.add_keywords))
    if words is not None and words != d.keywords:
        also(KEYWORDS, words or None)
    if edit.touches_date():
        out.update(_date_changes(has, d, edit, shown, video))
    if edit.gps is not None and not video and tuple(edit.gps or ()) != tuple(d.gps or ()):
        if edit.gps:
            lat, lon = edit.gps
            out.update(
                {
                    "GPS:GPSLatitude": abs(lat),
                    "GPS:GPSLatitudeRef": "N" if lat >= 0 else "S",
                    "GPS:GPSLongitude": abs(lon),
                    "GPS:GPSLongitudeRef": "E" if lon >= 0 else "W",
                }
            )
        else:
            out.update({t: None for t in GPS if t in has})
    return out


def _date_changes(has, d: Details, edit: Edit, shown, video: bool) -> dict:
    out = {}
    if video:
        # The clock gets the date as it's shown (dates.py), so setting one shows that one.
        for t in VIDEO_DATES:
            if t in has or t == "QuickTime:CreateDate":
                value = has.get(t) or (_fmt(shown) if t == "QuickTime:CreateDate" and shown else None)
                if t == "QuickTime:CreateDate" and edit.date is None and not parse(value, any_year=True):
                    continue
                new = _moved_date(value, edit)
                if new:
                    out[t] = new
        return out
    base = d.taken or shown
    if edit.date is None and base is None:
        raise CantChange("it has no date to move")
    for t in PHOTO_DATES:
        if t == PHOTO_DATES[0] or t in has:
            new = _moved_date(has.get(t) if t in has else (_fmt(base) if base else ""), edit)
            if new:
                out[t] = new
    return out


def _unique(words) -> list:
    seen, out = set(), []
    for w in (str(w).strip() for w in words):
        if w and w.casefold() not in seen:
            seen.add(w.casefold())
            out.append(w)
    return out


def values_before(d: Details, tags) -> dict:
    """The current values of these tags (None where the file doesn't have one), to undo a change."""
    return {t: d.tags.get(t) for t in tags}


def write(path, values: dict):
    """Write {tag: value} into the file (None removes the tag), keeping its modified time. Raises
    MetadataError with ExifTool's reason if it can't."""
    args = ["-m", "-P", "-overwrite_original"]
    for t, v in values.items():
        if v is None or v == []:
            args.append(f"-{t}=")
        elif isinstance(v, list):
            args += [f"-{t}={x}" for x in v]
        elif t in NUMERIC:
            args.append(f"-{t}#={v}")
        else:
            args.append(f"-{t}={v}")
    args.append(os.path.abspath(path))
    out, err = exiftool().run(args)
    text = out.decode("utf-8", "replace")
    if "1 image files updated" in text or "1 image files unchanged" in text:
        return
    reason = next((line for line in err.splitlines() if line.startswith("Error")), err.strip() or text.strip())
    reason = re.sub(r"^Error: (\[minor\] )?", "", reason)
    reason = reason.split(" - " + os.path.abspath(str(path)))[0]
    raise MetadataError(reason or "ExifTool couldn't change it")


def exiftool_temp_file(path) -> str:
    """The temporary file ExifTool writes beside a file while changing it."""
    return f"{path}_exiftool_tmp"


def holds_values(path, values: dict) -> bool:
    """Does the file hold these values (so a write finished)?"""
    now = read([path]).get(os.path.abspath(str(path)))
    if now is None:
        return False
    for t, v in values.items():
        have = now.tags.get(t)
        if v is None or v == []:
            if have not in (None, "", []):
                return False
        elif isinstance(v, list):
            if _as_list(have) != [str(x) for x in v]:
                return False
        elif t in NUMERIC:
            try:
                if abs(float(have) - float(v)) > 1e-6:
                    return False
            except (TypeError, ValueError):
                return False
        elif str(have) != str(v):
            return False
    return True
