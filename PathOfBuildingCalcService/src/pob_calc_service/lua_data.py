from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias


JsonScalar: TypeAlias = bool | float | int | str | None
JsonValue: TypeAlias = JsonScalar | list["JsonValue"] | dict[str, "JsonValue"]


class LuaDataError(ValueError):
    """Raised when a source file contains unsupported Lua syntax."""


@dataclass(frozen=True, slots=True)
class _Token:
    kind: str
    value: str | float | int
    offset: int


def parse_named_table_assignments(source: str, table_name: str) -> dict[str, JsonValue]:
    """Parse literal ``table_name["key"] = value`` assignments without running Lua."""

    tokens = _tokenize(source)
    assignments: dict[str, JsonValue] = {}
    index = 0
    while index + 5 < len(tokens):
        if not (
            tokens[index].kind == "identifier"
            and tokens[index].value == table_name
            and tokens[index + 1].kind == "["
            and tokens[index + 2].kind == "string"
            and tokens[index + 3].kind == "]"
            and tokens[index + 4].kind == "="
        ):
            index += 1
            continue

        key = str(tokens[index + 2].value)
        value, index = _parse_value(tokens, index + 5)
        assignments[key] = value
    return assignments


def parse_return_table(source: str) -> JsonValue:
    tokens = _tokenize(source)
    for index, token in enumerate(tokens):
        if token.kind == "identifier" and token.value == "return":
            value, _ = _parse_value(tokens, index + 1)
            return value
    raise LuaDataError("The source file has no literal return value.")


def parse_dotted_table_assignment(source: str, *path: str) -> JsonValue:
    if not path:
        raise ValueError("An assignment path is required.")
    tokens = _tokenize(source)
    for index in range(len(tokens)):
        cursor = index
        for segment_index, segment in enumerate(path):
            if cursor >= len(tokens) or tokens[cursor].kind != "identifier" or tokens[cursor].value != segment:
                break
            cursor += 1
            if segment_index < len(path) - 1:
                if cursor >= len(tokens) or tokens[cursor].kind != ".":
                    break
                cursor += 1
        else:
            if cursor < len(tokens) and tokens[cursor].kind == "=":
                value, _ = _parse_value(tokens, cursor + 1)
                return value
    raise LuaDataError(f"No literal assignment found for {'.'.join(path)}.")


def _tokenize(source: str) -> list[_Token]:
    tokens: list[_Token] = []
    index = 0
    while index < len(source):
        character = source[index]
        if character.isspace():
            index += 1
            continue
        if source.startswith("--", index):
            newline = source.find("\n", index + 2)
            index = len(source) if newline < 0 else newline + 1
            continue
        if source.startswith("...", index):
            tokens.append(_Token("ellipsis", "...", index))
            index += 3
            continue
        if character in "{}[]=,;.":
            tokens.append(_Token(character, character, index))
            index += 1
            continue
        if character in "\"'":
            value, next_index = _read_string(source, index)
            tokens.append(_Token("string", value, index))
            index = next_index
            continue
        if character.isdigit() or (
            character == "-" and index + 1 < len(source) and source[index + 1].isdigit()
        ):
            value, next_index = _read_number(source, index)
            tokens.append(_Token("number", value, index))
            index = next_index
            continue
        if character.isalpha() or character == "_":
            start = index
            index += 1
            while index < len(source) and (source[index].isalnum() or source[index] == "_"):
                index += 1
            tokens.append(_Token("identifier", source[start:index], start))
            continue
        raise LuaDataError(f"Unsupported character {character!r} at offset {index}.")
    return tokens


def _read_string(source: str, start: int) -> tuple[str, int]:
    quote = source[start]
    index = start + 1
    output: list[str] = []
    simple_escapes = {
        "a": "\a",
        "b": "\b",
        "f": "\f",
        "n": "\n",
        "r": "\r",
        "t": "\t",
        "v": "\v",
        "\\": "\\",
        '"': '"',
        "'": "'",
    }
    while index < len(source):
        character = source[index]
        if character == quote:
            return "".join(output), index + 1
        if character != "\\":
            output.append(character)
            index += 1
            continue

        index += 1
        if index >= len(source):
            break
        escape = source[index]
        if escape in simple_escapes:
            output.append(simple_escapes[escape])
            index += 1
        elif escape == "x" and index + 2 < len(source):
            output.append(chr(int(source[index + 1:index + 3], 16)))
            index += 3
        elif escape.isdigit():
            end = index
            while end < min(index + 3, len(source)) and source[end].isdigit():
                end += 1
            output.append(chr(int(source[index:end], 10)))
            index = end
        elif escape == "z":
            index += 1
            while index < len(source) and source[index].isspace():
                index += 1
        elif escape == "\n":
            output.append("\n")
            index += 1
        else:
            raise LuaDataError(f"Unsupported string escape \\{escape} at offset {index - 1}.")
    raise LuaDataError(f"Unterminated string at offset {start}.")


def _read_number(source: str, start: int) -> tuple[int | float, int]:
    index = start
    if source[index] == "-":
        index += 1
    if source.startswith(("0x", "0X"), index):
        index += 2
        while index < len(source) and source[index].lower() in "0123456789abcdef":
            index += 1
        return int(source[start:index], 0), index

    while index < len(source) and source[index].isdigit():
        index += 1
    if index < len(source) and source[index] == ".":
        index += 1
        while index < len(source) and source[index].isdigit():
            index += 1
    if index < len(source) and source[index] in "eE":
        index += 1
        if index < len(source) and source[index] in "+-":
            index += 1
        while index < len(source) and source[index].isdigit():
            index += 1
    literal = source[start:index]
    return (float(literal) if any(marker in literal for marker in ".eE") else int(literal)), index


def _parse_value(tokens: list[_Token], index: int) -> tuple[JsonValue, int]:
    if index >= len(tokens):
        raise LuaDataError("Expected a value at the end of the source file.")
    token = tokens[index]
    if token.kind == "string" or token.kind == "number":
        return token.value, index + 1
    if token.kind == "identifier":
        if token.value == "true":
            return True, index + 1
        if token.value == "false":
            return False, index + 1
        if token.value == "nil":
            return None, index + 1
        raise LuaDataError(f"Executable or unresolved value {token.value!r} at offset {token.offset}.")
    if token.kind == "{":
        return _parse_table(tokens, index + 1)
    raise LuaDataError(f"Expected a literal value at offset {token.offset}.")


def _parse_table(tokens: list[_Token], index: int) -> tuple[JsonValue, int]:
    positional: list[JsonValue] = []
    keyed: dict[str, JsonValue] = {}
    while index < len(tokens) and tokens[index].kind != "}":
        if (
            index + 1 < len(tokens)
            and tokens[index].kind == "identifier"
            and tokens[index + 1].kind == "="
        ):
            key = str(tokens[index].value)
            value, index = _parse_value(tokens, index + 2)
            keyed[key] = value
        elif tokens[index].kind == "[":
            key_value, next_index = _parse_value(tokens, index + 1)
            if next_index + 1 >= len(tokens) or tokens[next_index].kind != "]" or tokens[next_index + 1].kind != "=":
                raise LuaDataError(f"Malformed table key at offset {tokens[index].offset}.")
            value, index = _parse_value(tokens, next_index + 2)
            keyed[str(key_value)] = value
        else:
            value, index = _parse_value(tokens, index)
            positional.append(value)

        if index < len(tokens) and tokens[index].kind in {",", ";"}:
            index += 1
        elif index < len(tokens) and tokens[index].kind != "}":
            raise LuaDataError(f"Expected a table separator at offset {tokens[index].offset}.")

    if index >= len(tokens):
        raise LuaDataError("Unterminated table literal.")
    if keyed and positional:
        for position, value in enumerate(positional, start=1):
            keyed.setdefault(str(position), value)
        result: JsonValue = keyed
    else:
        result = keyed if keyed else positional
    return result, index + 1
