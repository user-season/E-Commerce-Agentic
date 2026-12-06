"""Incremental extractor for streaming a string field out of structured JSON deltas."""

from __future__ import annotations

from typing import ClassVar


class JsonStringFieldStreamExtractor:
    """Extract plain text deltas for a top-level JSON string field as chunks arrive.

    Designed for structured LLM responses such as:
        {"answer": "Xin chào!...", "product_ids": [...], ...}
    so clients can render the user-facing answer incrementally without leaking JSON syntax.
    """

    _SIMPLE_ESCAPES: ClassVar[dict[str, str]] = {
        '"': '"',
        "\\": "\\",
        "/": "/",
        "b": "\b",
        "f": "\f",
        "n": "\n",
        "r": "\r",
        "t": "\t",
    }

    def __init__(self, target_field: str = "answer") -> None:
        self.target_field = target_field
        # Parser states:
        #   seek_key -> in_key -> after_key -> after_colon -> in_target_value -> done
        #   plus skip_string / skip_value when skipping non-target fields.
        self._depth = 0
        self._state = "seek_object"
        self._escape = False
        self._unicode_buf: list[str] | None = None
        self._key_buf: list[str] = []
        self._in_string = False
        self._value_depth = 0

    @property
    def finished(self) -> bool:
        return self._state == "done"

    def _decode_string_char(self, ch: str) -> tuple[str | None, bool]:
        """Feed one char inside a JSON string. Returns (decoded_text_or_none, string_ended)."""
        if self._unicode_buf is not None:
            self._unicode_buf.append(ch)
            if len(self._unicode_buf) == 4:
                hex_code = "".join(self._unicode_buf)
                self._unicode_buf = None
                try:
                    return chr(int(hex_code, 16)), False
                except ValueError:
                    return None, False
            return None, False

        if self._escape:
            self._escape = False
            if ch == "u":
                self._unicode_buf = []
                return None, False
            return self._SIMPLE_ESCAPES.get(ch, ch), False

        if ch == "\\":
            self._escape = True
            return None, False
        if ch == '"':
            return None, True
        return ch, False

    def feed(self, chunk: str) -> str:
        """Consume a raw JSON text delta and return newly decoded target field text."""
        if not chunk or self._state == "done":
            return ""

        emitted: list[str] = []
        for ch in chunk:
            if self._state == "done":
                break

            if self._state == "seek_object":
                if ch == "{":
                    self._depth = 1
                    self._state = "seek_key"
                continue

            if self._state == "seek_key":
                if ch == '"':
                    self._key_buf = []
                    self._state = "in_key"
                elif ch == "}":
                    self._state = "done"
                continue

            if self._state == "in_key":
                decoded, ended = self._decode_string_char(ch)
                if ended:
                    self._state = "after_key"
                elif decoded is not None:
                    self._key_buf.append(decoded)
                continue

            if self._state == "after_key":
                if ch == ":":
                    self._state = "after_colon"
                continue

            if self._state == "after_colon":
                if ch.isspace():
                    continue
                is_target = "".join(self._key_buf) == self.target_field
                if is_target and ch == '"':
                    self._state = "in_target_value"
                elif ch == '"':
                    self._in_string = True
                    self._state = "skip_string"
                elif ch in "{[":
                    self._value_depth = 1
                    self._in_string = False
                    self._state = "skip_compound"
                else:
                    self._state = "skip_primitive"
                continue

            if self._state == "in_target_value":
                decoded, ended = self._decode_string_char(ch)
                if ended:
                    self._state = "done"
                elif decoded is not None:
                    emitted.append(decoded)
                continue

            if self._state == "skip_string":
                _, ended = self._decode_string_char(ch)
                if ended:
                    self._in_string = False
                    self._state = "seek_comma_or_end"
                continue

            if self._state == "skip_compound":
                if self._in_string:
                    _, ended = self._decode_string_char(ch)
                    if ended:
                        self._in_string = False
                else:
                    if ch == '"':
                        self._in_string = True
                    elif ch in "{[":
                        self._value_depth += 1
                    elif ch in "}]":
                        self._value_depth -= 1
                        if self._value_depth == 0:
                            self._state = "seek_comma_or_end"
                continue

            if self._state == "skip_primitive":
                if ch == ",":
                    self._state = "seek_key"
                elif ch == "}":
                    self._state = "done"
                continue

            if self._state == "seek_comma_or_end":
                if ch == ",":
                    self._state = "seek_key"
                elif ch == "}":
                    self._state = "done"
                continue

        return "".join(emitted)
