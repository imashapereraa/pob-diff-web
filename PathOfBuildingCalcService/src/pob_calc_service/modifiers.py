from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
from typing import Iterable, Mapping, TypeAlias, Union


ModifierValue: TypeAlias = Union[float, int, bool, str, "Modifier", Mapping[str, object]]


class ModifierType(StrEnum):
    BASE = "BASE"
    INCREASED = "INC"
    MORE = "MORE"
    MINIMUM = "MIN"
    MAXIMUM = "MAX"
    CHANCE = "CHANCE"
    FLAG = "FLAG"
    OVERRIDE = "OVERRIDE"
    LIST = "LIST"


@dataclass(frozen=True, slots=True)
class ModifierGlobalEffect:
    effect_type: str
    effect_name: str | None = None


@dataclass(frozen=True, slots=True)
class Modifier:
    name: str
    modifier_type: ModifierType
    value: ModifierValue
    source: str | None = None
    flags: int = 0
    keyword_flags: int = 0
    global_effects: tuple[ModifierGlobalEffect, ...] = ()


@dataclass(frozen=True, slots=True)
class ModifierQuery:
    flags: int = 0
    keyword_flags: int = 0
    source: str | None = None


class ModifierDatabase:
    """Stores static modifiers and exposes PoB's core aggregation operations.

    This first port intentionally accepts only static modifier values. Dynamic
    Lua modifiers with evaluator closures are introduced with the expression
    evaluation slice, after parser and game-data parity coverage exists.
    """

    def __init__(self, parent: "ModifierDatabase | None" = None) -> None:
        self._parent = parent
        self._modifiers: dict[str, list[Modifier]] = defaultdict(list)

    def add(self, modifier: Modifier) -> None:
        self._modifiers[modifier.name].append(modifier)

    def extend(self, modifiers: Iterable[Modifier]) -> None:
        for modifier in modifiers:
            self.add(modifier)

    def sum(self, modifier_type: ModifierType, *names: str, query: ModifierQuery | None = None) -> float:
        return sum(
            self._numeric_value(modifier)
            for modifier in self._matching(modifier_type, names, query)
        )

    def more(self, *names: str, query: ModifierQuery | None = None) -> float:
        result = 1.0
        for name in names:
            name_result = 1.0
            for modifier in self._matching(ModifierType.MORE, (name,), query):
                name_result *= 1.0 + self._numeric_value(modifier) / 100.0
            result *= round(name_result, 2)
        return result

    def flag(self, *names: str, query: ModifierQuery | None = None) -> bool:
        return any(
            bool(modifier.value)
            for modifier in self._matching(ModifierType.FLAG, names, query)
        )

    def override(self, *names: str, query: ModifierQuery | None = None) -> ModifierValue | None:
        for modifier in self._matching(ModifierType.OVERRIDE, names, query):
            if modifier.value:
                return modifier.value
        return None

    def values(self, *names: str, query: ModifierQuery | None = None) -> list[ModifierValue]:
        return [
            modifier.value
            for modifier in self._matching(ModifierType.LIST, names, query)
            if modifier.value
        ]

    def _matching(
        self,
        modifier_type: ModifierType,
        names: tuple[str, ...],
        query: ModifierQuery | None,
    ) -> Iterable[Modifier]:
        active_query = query or ModifierQuery()
        for name in names:
            for modifier in self._modifiers.get(name, ()):
                if modifier.modifier_type == modifier_type and self._matches_query(modifier, active_query):
                    yield modifier
        if self._parent is not None:
            yield from self._parent._matching(modifier_type, names, active_query)

    @staticmethod
    def _matches_query(modifier: Modifier, query: ModifierQuery) -> bool:
        flags_match = query.flags & modifier.flags == modifier.flags
        keyword_flags_match = (
            modifier.keyword_flags == 0
            or query.keyword_flags & modifier.keyword_flags == modifier.keyword_flags
        )
        source_match = query.source is None or (
            modifier.source is not None and modifier.source.split(":", maxsplit=1)[0] == query.source
        )
        return flags_match and keyword_flags_match and source_match

    @staticmethod
    def _numeric_value(modifier: Modifier) -> float:
        if isinstance(modifier.value, bool) or not isinstance(modifier.value, (int, float)):
            raise TypeError(f"Modifier '{modifier.name}' requires a numeric value for aggregation.")
        return float(modifier.value)