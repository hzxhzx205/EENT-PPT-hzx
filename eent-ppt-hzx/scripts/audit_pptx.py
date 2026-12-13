#!/usr/bin/env python3
"""Read-only structural review of a PowerPoint package. Python 3.9+, no dependencies."""

import argparse
import hashlib
import json
import posixpath
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile


COUNTS = ("text_boxes", "native_shapes", "pictures", "charts", "tables", "content_pictures")
IDENTITY = (0, 0, 1, 1)


def page_set(spec, size):
    if not spec:
        return set()
    if spec.lower() == "all":
        return set(range(1, size + 1))
    result = set()
    for item in spec.split(","):
        start, dash, end = item.partition("-")
        first, last = int(start), int(end if dash else start)
        if not 1 <= first <= last <= size:
            raise ValueError(f"invalid page range {item!r} for {size} slides")
        result.update(range(first, last + 1))
    return result


def rid(elem, key="id"):
    if elem is not None:
        for attr, value in elem.items():
            if attr.endswith("relationships}" + key):
                return value
    return None


def relationships(package, part):
    folder, name = posixpath.split(part)
    path = posixpath.join(folder, "_rels", name + ".rels")
    result = {}
    if path in package.NameToInfo:
        for rel in ET.fromstring(package.read(path)):
            target = unquote(rel.get("Target", "").split("#", 1)[0])
            if rel.get("TargetMode") == "External":
                target = None
            elif target:
                target = posixpath.normpath(posixpath.join(folder, target)).lstrip("/")
            result[rel.get("Id")] = (rel.get("Type", "").rsplit("/", 1)[-1], target)
    return result


def coordinates(xfrm, node, a, b):
    child = xfrm.find("{*}" + node)
    return (float(child.get(a, 0)), float(child.get(b, 0))) if child is not None else (0, 0)


def frame(xfrm, transform):
    x, y, sx, sy = transform
    u, v = coordinates(xfrm, "off", "x", "y")
    w, h = coordinates(xfrm, "ext", "cx", "cy")
    return x + u * sx, y + v * sy, w * sx, h * sy


def objects(tree, transform=IDENTITY, hidden=False):
    if tree is None:
        return
    for obj in tree:
        tag = obj.tag.rsplit("}", 1)[-1]
        info = obj.find("./*/{*}cNvPr")
        invisible = hidden or (info is not None and info.get("hidden") in ("true", "1"))
        if tag == "grpSp":
            group = obj.find("{*}grpSpPr/{*}xfrm")
            child = transform
            if group is not None:
                x, y, w, h = frame(group, transform)
                u, v = coordinates(group, "chOff", "x", "y")
                cw, ch = coordinates(group, "chExt", "cx", "cy")
                if cw and ch:
                    child = (x - u * w / cw, y - v * h / ch, w / cw, h / ch)
            yield from objects(obj, child, invisible)
        elif tag == "AlternateContent":
            choice = obj.find("{*}Choice")
            yield from objects(choice if choice is not None else obj.find("{*}Fallback"),
                               transform, invisible)
        elif tag in ("sp", "cxnSp", "pic", "graphicFrame"):
            yield tag, obj, transform, invisible


def audit(package, required, ignore):
    main = "ppt/presentation.xml"
    pres = ET.fromstring(package.read(main))
    dimensions = pres.find("{*}sldSz")
    if dimensions is None:
        raise ValueError("missing slide dimensions")
    width, height = (int(dimensions.get(k, 0)) for k in ("cx", "cy"))
    order = pres.findall("{*}sldIdLst/{*}sldId")
    if not order or min(width, height) <= 0:
        raise ValueError("invalid slide list or dimensions")
    needed = page_set(required, len(order))
    parts = relationships(package, main)
    digests, slides = {}, []
    totals = Counter(dict.fromkeys(COUNTS, 0))

    for number, ref in enumerate(order, 1):
        counts = Counter(dict.fromkeys(COUNTS, 0))
        errors, review = [], []
        slides.append(dict(page=number, counts=counts, errors=errors, review=review))
        kind, part = parts.get(rid(ref), ("", None))
        if kind != "slide" or part not in package.NameToInfo:
            errors.append("missing slide relationship or slide part")
            continue
        root = ET.fromstring(package.read(part))
        links = relationships(package, part)
        charts = 0

        def linked(owner_links, key, expected):
            actual, path = owner_links.get(key, ("", None))
            if actual != expected:
                errors.append(f"missing or invalid {expected} relationship {key}")
            elif path is None:
                review.append(f"external {expected} {key} requires verification")
            elif path not in package.NameToInfo or not package.getinfo(path).file_size:
                errors.append(f"missing or empty {expected} part for {key}")
            else:
                return path
            return None

        def picture(owner_links, blip):
            key = rid(blip, "embed") or rid(blip, "link")
            return linked(owner_links, key, "image")

        # The first defined background in the inheritance chain wins.
        owner, node, rels = part, root, links
        for level, parent in (("slide", "slideLayout"), ("layout", "slideMaster"),
                              ("master", None)):
            bg = node.find("{*}cSld/{*}bg")
            if bg is not None:
                for blip in bg.findall(".//{*}blip"):
                    picture(rels, blip)
                    review.append(f"check {level} picture background for source screenshot")
                break
            parent_id = next((k for k, (t, _) in rels.items() if t == parent), None)
            if not parent_id:
                break
            owner = linked(rels, parent_id, parent)
            if not owner:
                break
            node = ET.fromstring(package.read(owner))
            rels = relationships(package, owner)

        for tag, obj, transform, hidden in objects(root.find("{*}cSld/{*}spTree")):
            if tag == "graphicFrame":
                counts["tables"] += len(obj.findall(".//{*}tbl"))
                for chart in obj.findall(".//{*}chart"):
                    counts["charts"] += 1
                    if linked(links, rid(chart), "chart") and not hidden:
                        charts += 1
                continue
            if tag == "pic":
                counts["pictures"] += 1
                path = picture(links, obj.find("{*}blipFill/{*}blip"))
            else:
                has_text = any((t.text or "").strip() for t in obj.findall("{*}txBody//{*}t"))
                counts["text_boxes" if has_text else "native_shapes"] += 1
                blip = obj.find("{*}spPr/{*}blipFill/{*}blip")
                if blip is None:
                    continue
                path = picture(links, blip)
                review.append("image-filled shape: verify editable content")
            if not path or hidden:
                continue
            xfrm = obj.find("{*}spPr/{*}xfrm")
            if xfrm is None:
                review.append(f"picture {path} has inherited or unknown bounds")
                continue
            x, y, w, h = frame(xfrm, transform)
            vw = min(width, x + w) - max(0, x)
            vh = min(height, y + h) - max(0, y)
            if vw <= 0 or vh <= 0:
                review.append(f"off-slide or empty picture: {path}")
                continue
            if vw >= 0.95 * width and vh >= 0.95 * height:
                review.append(f"near-full-slide picture: {path}, verify it is not a source screenshot")
                continue
            if tag != "pic" or obj.find(".//{*}videoFile") is not None:
                continue
            if ignore and path not in digests:
                digests[path] = hashlib.sha256(package.read(path)).digest()
            if digests.get(path) not in ignore:
                counts["content_pictures"] += 1
        if number in needed and not (counts["content_pictures"] or charts):
            errors.append("required visual missing: no eligible embedded picture or native chart")
        totals.update(counts)
    return dict(totals=totals, slides=slides, errors=sum(len(s["errors"]) for s in slides),
                review=sum(len(s["review"]) for s in slides))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("deck", type=Path)
    cli.add_argument("--json", action="store_true", help="emit a JSON audit")
    cli.add_argument("--require-visuals", metavar="PAGES", help="all or a list like 1,2,4-5")
    cli.add_argument("--ignore-image", action="append", type=Path, default=[],
                     help="exclude exact copies of this logo or decoration from visual checks (repeatable)")
    args = cli.parse_args()
    try:
        ignore = {hashlib.sha256(p.read_bytes()).digest() for p in args.ignore_image}
        with ZipFile(args.deck) as package:
            result = audit(package, args.require_visuals, ignore)
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError, RuntimeError) as exc:
        cli.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("page  text  shapes  pictures  charts  tables  content_pictures")
        for slide in result["slides"] + [dict(page="ALL", counts=result["totals"])]:
            print(f"{slide['page']:>4}", " ".join(f"{slide['counts'][k]:>{w}}"
                  for k, w in zip(COUNTS, (5, 7, 9, 7, 7, 17))))
            for label in ("errors", "review"):
                for message in slide.get(label, []):
                    print(f"  {label}: {message}")
        print(f"Errors: {result['errors']}. Review items: {result['review']}. Visual inspection still required.")
    return int(bool(result["errors"]))


if __name__ == "__main__":
    sys.exit(main())
