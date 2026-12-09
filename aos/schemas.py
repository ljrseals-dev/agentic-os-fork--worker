"""Contracts C1-C3 as JSON Schemas. Shape change => MAJOR bump (see versioning)."""
from .validate import iter_errors

VERSION = "agentic-os-v1.0"

_STR = {"type": "string", "minLength": 1}

C1 = {
    "type": "object", "additionalProperties": False,
    "required": ["question", "findings", "not_found"],
    "properties": {
        "question": _STR,
        "findings": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["claim", "sources", "confidence"],
            "properties": {
                "claim": _STR,
                "sources": {"type": "array", "minItems": 1, "items": {
                    "type": "object", "additionalProperties": False,
                    "required": ["ref", "quote"],
                    "properties": {"ref": _STR, "quote": _STR}}},
                "confidence": {"enum": ["high", "medium", "low"]},
            }}},
        "not_found": {"type": "array", "items": {"type": "string"}},
    },
}

C2 = {
    "type": "object", "additionalProperties": False,
    "required": ["inputs", "computations", "interpretation", "limits"],
    "properties": {
        "inputs": {"type": "array"},
        "computations": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["expr", "tool_run_id", "result", "unit"],
            "properties": {"expr": _STR, "tool_run_id": _STR,
                           "result": {"type": "number"}, "unit": {"type": "string"}}}},
        "interpretation": {"type": "string"},
        "limits": {"type": "array", "items": {"type": "string"}},
    },
}

# Escalation convention: outcome starts with "ESCALATED:".
C3 = {
    "type": "object", "additionalProperties": False,
    "required": ["grant_id", "actions", "outcome"],
    "properties": {
        "grant_id": _STR,
        "actions": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["tool", "args", "result"],
            "properties": {"tool": _STR, "args": {"type": "object"}, "result": {"type": "string"}}}},
        "outcome": _STR,
    },
}

SCHEMAS = {"C1": C1, "C2": C2, "C3": C3}


def validate(doc, schema_id):
    if schema_id not in SCHEMAS:
        return False, [{"path": "", "message": f"unknown schema {schema_id}"}]
    errs = iter_errors(doc, SCHEMAS[schema_id])
    return (not errs), errs
