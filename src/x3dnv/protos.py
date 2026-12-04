"""X3D PROTO expansion on an ElementTree, before conversion to USD.

Follows the rules of x3d.wgpu's expander (crates/x3d-scene/src/proto.rs, hagsmac/x3d.wgpu c62382c), so both engines
read a PROTO the same way:
  - each ProtoInstance becomes a copy of its ProtoDeclare body; DEFs inside the copy get the prefix
    "<Name>_p<pass>i<n>_", so two instances never clash;
  - <IS><connect nodeField protoField/></IS> takes the instance's fieldValue, else the interface default
    (an attribute value, or nodes for SFNode / MFNode fields);
  - a ROUTE to or from an instance's interface field becomes one ROUTE per connected body field (a body node
    with IS but no DEF gets a synthetic DEF "<prefix>is<k>");
  - the first body node is the instance (it takes the instance's DEF and containerField); later root nodes
    still run but are not drawn, so they go under Switch whichChoice='-1' (behaviour nodes and ROUTEs stay as
    siblings, where the behaviour lane bakes them);
  - nested instances expand in further passes (at most 16).

Not carried, and said: ExternProtoDeclare (no fetching here), unknown PROTO names, fieldValues outside the
interface. Each expanded root carries MetadataString x3d_ProtoInstance = <Name> and one MetadataString
x3d_proto:<field> per fieldValue, so the PROTO and its arguments come back from USD.
"""
from __future__ import annotations

import copy
import xml.etree.ElementTree as ET

STATEMENTS = ("ROUTE", "ProtoDeclare", "ExternProtoDeclare", "IMPORT", "EXPORT", "IS")
MAX_PASSES = 16


def _base(f):
    if f.startswith("set_"):
        return f[4:]
    return f[:-8] if f.endswith("_changed") else f


def _behaviour(tag):
    return tag in ("TimeSensor", "ROUTE") or tag.endswith(("Interpolator", "Sequencer"))


def _mfstring(v):
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _binding(e):
    kids = [c for c in e if c.tag not in ("IS",)]
    if kids:
        return ("nodes", kids)
    if e.get("value") is not None:
        return ("text", e.get("value"))
    return None


def expand(root: ET.Element) -> dict:
    """Expand every ProtoInstance in `root` in place. Returns notes {expanded, problems, instances}."""
    notes = {"expanded": 0, "problems": [], "instances": []}
    scene = root.find("Scene")
    if scene is None:
        return notes
    for pass_ in range(MAX_PASSES):
        parents = {c: p for p in root.iter() for c in p}

        def in_decl(e):
            p = parents.get(e)
            while p is not None:
                if p.tag == "ProtoDeclare":
                    return True
                p = parents.get(p)
            return False

        decls = {}
        for d in scene.iter("ProtoDeclare"):
            decls.setdefault(d.get("name"), d)
        externs = {d.get("name") for d in scene.iter("ExternProtoDeclare")}
        insts = [e for e in scene.iter("ProtoInstance") if not e.get("USE") and not in_decl(e)]
        if not insts:
            break
        iface = {}                                    # (instance DEF, field) -> [(body DEF, body field)]
        for n, inst in enumerate(insts):
            name = inst.get("name")
            parent = parents[inst]
            decl = decls.get(name)
            body = decl.find("ProtoBody") if decl is not None else None
            if body is None:
                why = "ExternProtoDeclare not fetched" if name in externs else "no ProtoDeclare of that name"
                notes["problems"].append({"node": "ProtoInstance", "name": name, "DEF": inst.get("DEF"), "what": why})
                parent.remove(inst)
                continue
            prefix = f"{name}_p{pass_}i{n}_"
            fields = {}
            pi = decl.find("ProtoInterface")
            for f in (pi.findall("field") if pi is not None else []):
                fields[f.get("name")] = _binding(f)
            given = {}
            for fv in inst.findall("fieldValue"):
                if fv.get("name") not in fields:
                    notes["problems"].append({"node": "fieldValue", "name": name, "what":
                                              f"{fv.get('name')} is not in the PROTO interface"})
                    continue
                fields[fv.get("name")] = given[fv.get("name")] = _binding(fv)
            roots = [copy.deepcopy(c) for c in body]
            first = next((k for k, r in enumerate(roots) if r.tag not in STATEMENTS), None)
            if first is None:
                notes["problems"].append({"node": "ProtoDeclare", "name": name, "what": "empty body"})
                parent.remove(inst)
                continue
            # rename DEFs (not inside nested declarations); the first root takes the instance's DEF
            renames, own = {}, roots[first].get("DEF")

            def walk(e):
                if e.tag == "ProtoDeclare":
                    return
                yield e
                for c in e:
                    yield from walk(c)

            nodes = [x for r in roots for x in walk(r)]
            for x in nodes:
                if x.get("DEF"):
                    renames[x.get("DEF")] = prefix + x.get("DEF")
            if inst.get("DEF"):
                if own:
                    renames[own] = inst.get("DEF")
                else:
                    roots[first].set("DEF", inst.get("DEF"))
            k = 0
            for x in nodes:
                for a in ("DEF", "USE"):
                    if x.get(a) in renames:
                        x.set(a, renames[x.get(a)])
                if x.tag == "ROUTE":
                    for a in ("fromNode", "toNode"):
                        if x.get(a) in renames:
                            x.set(a, renames[x.get(a)])
                is_ = x.find("IS")
                if is_ is None:
                    continue
                if not x.get("DEF"):
                    x.set("DEF", f"{prefix}is{k}")
                    k += 1
                for con in is_.findall("connect"):
                    nf, pf = con.get("nodeField"), con.get("protoField")
                    if inst.get("DEF"):
                        iface.setdefault((inst.get("DEF"), pf), []).append((x.get("DEF"), nf))
                    b = fields.get(pf)
                    if b is None:
                        continue
                    if b[0] == "text":
                        x.set(nf, b[1])
                    else:
                        for c in [c for c in x if c.get("containerField") == nf]:
                            x.remove(c)
                        for c in b[1]:
                            c = copy.deepcopy(c)
                            c.set("containerField", nf)
                            x.append(c)
                x.remove(is_)
            r0 = roots[first]
            if inst.get("containerField"):
                r0.set("containerField", inst.get("containerField"))
            ET.SubElement(r0, "MetadataString", {"name": "x3d_ProtoInstance", "value": _mfstring(name)})
            ET.SubElement(r0, "MetadataString", {"name": "x3d_ProtoPrefix", "value": _mfstring(prefix)})
            for f, b in given.items():
                v = b[1] if b and b[0] == "text" else f"<{len(b[1]) if b else 0} node(s)>"
                ET.SubElement(r0, "MetadataString", {"name": f"x3d_proto:{f}", "value": _mfstring(v)})
            out = [r0]
            extras = [r for k2, r in enumerate(roots) if k2 != first and r.tag not in STATEMENTS]
            # ROUTEs and nested declarations follow as siblings; later behaviour roots still run
            out += [r for r in roots if r.tag in ("ROUTE", "ProtoDeclare")]
            out += [r for r in extras if _behaviour(r.tag)]
            hidden = [r for r in extras if not _behaviour(r.tag)]
            if hidden:
                sw = ET.Element("Switch", {"whichChoice": "-1"})
                sw.extend(hidden)
                out.append(sw)
            at = list(parent).index(inst)
            parent.remove(inst)
            for j, r in enumerate(out):
                parent.insert(at + j, r)
            notes["expanded"] += 1
            notes["instances"].append({"name": name, "DEF": inst.get("DEF"), "fieldValues": sorted(given)})
        # ROUTEs that address an instance's interface: one ROUTE per connected body field
        parents = {c: p for p in root.iter() for c in p}
        for r in [e for e in scene.iter("ROUTE")]:
            fr = iface.get((r.get("fromNode"), r.get("fromField"))) or iface.get(
                (r.get("fromNode"), _base(r.get("fromField", ""))))
            to = iface.get((r.get("toNode"), r.get("toField"))) or iface.get(
                (r.get("toNode"), _base(r.get("toField", ""))))
            if not fr and not to:
                continue
            fr = fr or [(r.get("fromNode"), r.get("fromField"))]
            to = to or [(r.get("toNode"), r.get("toField"))]
            p = parents[r]
            at = list(p).index(r)
            p.remove(r)
            for j, ((a, b), (c, d)) in enumerate((x, y) for x in fr for y in to):
                p.insert(at + j, ET.Element("ROUTE", {"fromNode": a, "fromField": b, "toNode": c, "toField": d}))
    else:
        notes["problems"].append({"node": "ProtoInstance", "what": f"nesting deeper than {MAX_PASSES} passes"})
    parents = {c: p for p in root.iter() for c in p}
    for d in [e for e in root.iter() if e.tag in ("ProtoDeclare", "ExternProtoDeclare")]:
        if d in parents:
            parents[d].remove(d)
    for u in [e for e in root.iter("ProtoInstance")]:           # USE of an instance: a plain USE of its root
        if u.get("USE") and u in parents:
            g = ET.Element("Group", {"USE": u.get("USE")})
            p = parents[u]
            p.insert(list(p).index(u), g)
            p.remove(u)
    return notes
