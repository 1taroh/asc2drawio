from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from pathlib import Path
import xml.etree.ElementTree as ET


@dataclass
class Symbol:
    name: str
    x: int
    y: int
    orientation: str
    attributes: dict[str, str] = field(default_factory=dict)
    windows: dict[int, tuple] = field(default_factory=dict)


@dataclass
class Circuit:
    wires: list[tuple[int, int, int, int]] = field(default_factory=list)
    flags: list[tuple[int, int, str]] = field(default_factory=list)
    symbols: list[Symbol] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def read_text(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    for encoding in ("utf-8-sig", "cp932", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError(f"Cannot decode {path}")


def parse_asc(path: Path) -> Circuit:
    circuit = Circuit()
    current = None
    for number, line in enumerate(read_text(path).splitlines(), 1):
        fields = line.split()
        if not fields:
            continue
        kind = fields[0]
        try:
            if kind == "WIRE":
                circuit.wires.append(tuple(map(int, fields[1:5])))
            elif kind == "FLAG":
                circuit.flags.append((int(fields[1]), int(fields[2]), " ".join(fields[3:])))
            elif kind == "SYMBOL":
                current = Symbol(fields[1], int(fields[2]), int(fields[3]), fields[4])
                if current.orientation not in {f"{p}{a}" for p in ("R", "M") for a in (0, 90, 180, 270)}:
                    raise ValueError(f"Unsupported orientation {current.orientation}")
                circuit.symbols.append(current)
            elif kind == "SYMATTR" and current:
                current.attributes[fields[1]] = " ".join(fields[2:])
            elif kind == "WINDOW" and current:
                current.windows[int(fields[1])] = (int(fields[2]), int(fields[3]), fields[4], int(fields[5]))
            elif kind not in {"Version", "SHEET"}:
                circuit.warnings.append(f"Line {number}: unsupported {kind}")
        except (ValueError, IndexError) as exc:
            raise ValueError(f"{path}:{number}: {exc}") from exc
    return circuit


def transform(symbol: Symbol, x: float, y: float) -> tuple[float, float]:
    if symbol.orientation.startswith("M"):
        x = -x
    angle = math.radians(int(symbol.orientation[1:]))
    return (symbol.x + x * math.cos(angle) - y * math.sin(angle),
            symbol.y + x * math.sin(angle) + y * math.cos(angle))


def symbol_dirs(extra: list[Path]) -> list[Path]:
    return extra + [Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "LTspice/lib/sym",
                    Path.home() / "AppData/Local/LTspice/lib/sym",
                    Path.home() / "Documents/LTspice/lib/sym",
                    Path("C:/Program Files/LTC/LTspiceXVII/lib/sym")]


def convert(circuit: Circuit, directories: list[Path]) -> str:
    root = ET.Element("mxfile", host="asc2drawio")
    diagram = ET.SubElement(root, "diagram", name="Circuit", id="circuit")
    model = ET.SubElement(diagram, "mxGraphModel", grid="1", gridSize="8", page="0")
    cells = ET.SubElement(model, "root")
    ET.SubElement(cells, "mxCell", id="0")
    ET.SubElement(cells, "mxCell", id="1", parent="0")
    counter = 1
    # Translate negative LTspice coordinates into the visible drawing area.
    coords = [(x, y) for w in circuit.wires for x, y in (w[:2], w[2:])]
    coords += [(s.x, s.y) for s in circuit.symbols]
    ox = 100 - min((p[0] for p in coords), default=0)
    oy = 100 - min((p[1] for p in coords), default=0)

    def cell(**attrs):
        nonlocal counter
        counter += 1
        return ET.SubElement(cells, "mxCell", id=str(counter), parent=attrs.pop("parent", "1"), **attrs)

    def line(points, parent="1"):
        c = cell(parent=parent, edge="1", style="endArrow=none;startArrow=none;strokeColor=#000000;rounded=0;")
        g = ET.SubElement(c, "mxGeometry", relative="1", **{"as": "geometry"})
        for point, role in ((points[0], "sourcePoint"), (points[-1], "targetPoint")):
            ET.SubElement(g, "mxPoint", x=str(round(point[0] + ox, 5)), y=str(round(point[1] + oy, 5)), **{"as": role})
        if len(points) > 2:
            arr = ET.SubElement(g, "Array", **{"as": "points"})
            for x, y in points[1:-1]:
                ET.SubElement(arr, "mxPoint", x=str(round(x + ox, 5)), y=str(round(y + oy, 5)))

    def text(value, x, y, align="left", parent="1"):
        c = cell(parent=parent, value=value, vertex="1", style=f"text;html=0;align={align};verticalAlign=middle;fontSize=16;whiteSpace=wrap;")
        ET.SubElement(c, "mxGeometry", x=str(x + ox - (80 if align == "right" else 40 if align == "center" else 0)), y=str(y + oy - 12), width="80", height="24", **{"as": "geometry"})

    for x1, y1, x2, y2 in circuit.wires:
        line([(x1, y1), (x2, y2)])
    for x, y, name in circuit.flags:
        if name == "0":
            line([(x, y), (x - 12, y), (x, y + 12), (x + 12, y), (x, y)])
        else:
            text(name, x, y - 12)

    for symbol in circuit.symbols:
        relative = Path(symbol.name.replace("\\", "/") + ".asy")
        path = next((d / relative for d in directories if (d / relative).is_file()), None)
        group = cell(vertex="1", style="group;", value="")
        ET.SubElement(group, "mxGeometry", x="0", y="0", width="1", height="1", **{"as": "geometry"})
        parent = group.get("id")
        windows = {}
        if path is None:
            circuit.warnings.append(f"Symbol not found: {symbol.name}")
            text(f"[{symbol.name}]", symbol.x, symbol.y, parent=parent)
        else:
            for record in read_text(path).splitlines():
                f = record.split()
                if not f:
                    continue
                kind = f[0]
                if kind == "WINDOW":
                    windows[int(f[1])] = (int(f[2]), int(f[3]), f[4], int(f[5]))
                elif kind in {"LINE", "RECTANGLE", "CIRCLE", "ARC"}:
                    n = list(map(float, f[2:]))
                    x1, y1, x2, y2 = n[:4]
                    if kind == "LINE":
                        pts = [(x1, y1), (x2, y2)]
                    elif kind == "RECTANGLE":
                        pts = [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)]
                    else:
                        cx, cy = (x1+x2)/2, (y1+y2)/2
                        rx, ry = abs(x2-x1)/2, abs(y2-y1)/2
                        start, sweep = 0., 2*math.pi
                        if kind == "ARC":
                            start = math.atan2(-(n[5]-cy)/ry, (n[4]-cx)/rx)
                            end = math.atan2(-(n[7]-cy)/ry, (n[6]-cx)/rx)
                            sweep = (end-start) % (2*math.pi)
                        steps = max(8, math.ceil(sweep * 12))
                        pts = [(cx+rx*math.cos(start+sweep*i/steps), cy-ry*math.sin(start+sweep*i/steps)) for i in range(steps+1)]
                    line([transform(symbol, *p) for p in pts], parent)
                elif kind not in {"Version", "SymbolType", "SYMATTR", "PIN", "PINATTR"}:
                    circuit.warnings.append(f"{symbol.name}: unsupported symbol primitive {kind}")
        windows.update(symbol.windows)
        for index, attr in ((0, "InstName"), (3, "Value")):
            value = symbol.attributes.get(attr)
            if value:
                x, y, alignment, _ = windows.get(index, (32, 16 + index*12, "Left", 2))
                px, py = transform(symbol, x, y)
                text(value, px, py, "center" if alignment.startswith("V") else alignment.lower(), parent)
        children = [c for c in cells if c.get("parent") == parent]
        positions = []
        for child in children:
            g = child.find("mxGeometry")
            if child.get("vertex") == "1":
                x, y = float(g.get("x")), float(g.get("y"))
                positions.extend([(x, y), (x + float(g.get("width")), y + float(g.get("height")))])
            else:
                positions.extend((float(p.get("x")), float(p.get("y"))) for p in g.iter("mxPoint"))
        if positions:
            left, top = min(p[0] for p in positions), min(p[1] for p in positions)
            geometry = group.find("mxGeometry")
            geometry.set("x", str(left))
            geometry.set("y", str(top))
            geometry.set("width", str(max(p[0] for p in positions) - left))
            geometry.set("height", str(max(p[1] for p in positions) - top))
            for child in children:
                g = child.find("mxGeometry")
                for p in ([g] if child.get("vertex") == "1" else g.iter("mxPoint")):
                    p.set("x", str(float(p.get("x")) - left))
                    p.set("y", str(float(p.get("y")) - top))
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)
