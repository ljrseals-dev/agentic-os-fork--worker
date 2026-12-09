"""Zero-dependency JSON-Schema subset validator (replaces the unpinned `jsonschema` import).

Supports exactly what C1-C3 use: type, properties, required, additionalProperties:false,
items, minItems, minLength, enum. Unknown keywords raise at schema-load time, so a schema
can never silently validate less than it says."""
import math

_KNOWN = {"type", "properties", "required", "additionalProperties", "items", "minItems", "minLength", "enum"}


def _type_ok(v, t):
    if t == "object":
        return isinstance(v, dict)
    if t == "array":
        return isinstance(v, list)
    if t == "string":
        return isinstance(v, str)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "boolean":
        return isinstance(v, bool)
    if t == "null":
        return v is None
    raise ValueError(f"unsupported type {t!r}")


def _walk(doc, sch, path, errs):
    bad = set(sch) - _KNOWN
    if bad:
        raise ValueError(f"unsupported schema keywords: {sorted(bad)}")
    p = "/".join(map(str, path))
    t = sch.get("type")
    if t and not _type_ok(doc, t):
        errs.append({"path": p, "message": f"{doc!r:.60} is not of type '{t}'"})
        return
    if "enum" in sch and doc not in sch["enum"]:
        errs.append({"path": p, "message": f"{doc!r:.60} is not one of {sch['enum']}"})
    if isinstance(doc, str) and len(doc) < sch.get("minLength", 0):
        errs.append({"path": p, "message": f"{doc!r} is too short"})
    if isinstance(doc, dict):
        for k in sch.get("required", []):
            if k not in doc:
                errs.append({"path": p, "message": f"'{k}' is a required property"})
        props = sch.get("properties", {})
        if sch.get("additionalProperties") is False:
            for k in doc:
                if k not in props:
                    errs.append({"path": p, "message": f"Additional properties are not allowed ('{k}' was unexpected)"})
        for k, sub in props.items():
            if k in doc:
                _walk(doc[k], sub, path + [k], errs)
    if isinstance(doc, list):
        if len(doc) < sch.get("minItems", 0):
            errs.append({"path": p, "message": f"{doc!r:.60} is too short"})
        if "items" in sch:
            for i, it in enumerate(doc):
                _walk(it, sch["items"], path + [i], errs)


def iter_errors(doc, schema):
    errs = []
    _walk(doc, schema, [], errs)
    return errs
