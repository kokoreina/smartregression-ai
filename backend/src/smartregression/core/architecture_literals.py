"""Lossless JSONB-safe representation for decoded AST literals, never source text."""

import base64

TAG = "$architecture_literal_utf8_base64"


def safe_literals(value):
    if isinstance(value, str):
        if "\0" in value or any(0xD800 <= ord(c) <= 0xDFFF for c in value):
            return {TAG: base64.b64encode(value.encode("utf-8", "surrogatepass")).decode("ascii")}
        return value
    if isinstance(value, list):
        return [safe_literals(v) for v in value]
    if isinstance(value, dict):
        return {k: safe_literals(v) for k, v in value.items()}
    return value


def restore_literals(value):
    if isinstance(value, dict):
        if set(value) == {TAG}:
            return base64.b64decode(value[TAG], validate=True).decode("utf-8", "surrogatepass")
        return {k: restore_literals(v) for k, v in value.items()}
    if isinstance(value, list):
        return [restore_literals(v) for v in value]
    return value
