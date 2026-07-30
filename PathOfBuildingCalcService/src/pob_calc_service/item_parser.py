import re
from dataclasses import dataclass

from .modifiers import Modifier, ModifierType


_CRAFT_TAG = re.compile(r"^\{[^}]+\}")
_ADDED_STAT = re.compile(r"^\+(?P<value>\d+(?:\.\d+)?) to (?P<stat>.+)$", re.IGNORECASE)
_ADDED_PERCENT_STAT = re.compile(r"^\+(?P<value>\d+(?:\.\d+)?)% to (?P<stat>.+)$", re.IGNORECASE)
_INCREASED_STAT = re.compile(r"^(?P<value>\d+(?:\.\d+)?)% increased (?P<stat>.+)$", re.IGNORECASE)
_GEM_LEVEL = re.compile(r"^\+(?P<value>\d+) to Level of all (?P<category>Cold) Spell Skill Gems$", re.IGNORECASE)
_REGENERATE = re.compile(r"^Regenerate (?P<value>\d+(?:\.\d+)?) (?P<resource>Life|Mana|Energy Shield) per second$", re.IGNORECASE)
_QUALITY = re.compile(r"^Quality:\s*\+?(?P<value>\d+)")
_DISPLAYED_DEFENCE = re.compile(
    r"^(?P<name>Armour|Evasion Rating|Evasion|Energy Shield|Ward):\s*(?P<value>\d+(?:\.\d+)?)"
)
_BASE_PERCENTILE = re.compile(
    r"^(?P<name>Armour|Evasion|EnergyShield|Ward)BasePercentile:\s*(?P<value>-?\d+(?:\.\d+)?)"
)
_ALLOCATES_PASSIVE = re.compile(r"^Allocates (?P<name>.+)$")
_CLUSTER_NODE_COUNT = re.compile(r"^Adds (?P<count>\d+) Passive Skills$")
_CLUSTER_SOCKET_COUNT = re.compile(
    r"^(?P<count>\d+) Added Passive Skills? (?:is a|are) Jewel Sockets?$"
)
_CLUSTER_SMALL_PASSIVE = re.compile(r"^Added Small Passive Skills grant: (?P<stat>.+)$")
_CLUSTER_ADDED_STAT = re.compile(r"^Added Small Passive Skills also grant: (?P<stat>.+)$")
_CLUSTER_NOTABLE = re.compile(r"^1 Added Passive Skill is (?P<name>.+)$")
_CLUSTER_INCREASED_EFFECT = re.compile(
    r"^Added Small Passive Skills have (?P<value>\d+)% increased Effect$"
)

_FLAG_MODIFIERS: dict[str, str] = {
    "energy shield recharge instead applies to life": "EnergyShieldRechargeAppliesToLife",
}

_ADDED_STAT_NAMES: dict[str, tuple[str, ...]] = {
    "maximum life": ("Life",),
    "maximum mana": ("Mana",),
    "maximum energy shield": ("EnergyShield",),
    "armour": ("Armour",),
    "evasion rating": ("Evasion",),
    "strength": ("Str",),
    "dexterity": ("Dex",),
    "intelligence": ("Int",),
    "strength and dexterity": ("Str", "Dex"),
    "strength and intelligence": ("Str", "Int"),
    "dexterity and intelligence": ("Dex", "Int"),
    "all attributes": ("Str", "Dex", "Int"),
    "fire resistance": ("FireResist",),
    "cold resistance": ("ColdResist",),
    "lightning resistance": ("LightningResist",),
    "chaos resistance": ("ChaosResist",),
    "fire and cold resistances": ("FireResist", "ColdResist"),
    "fire and lightning resistances": ("FireResist", "LightningResist"),
    "cold and lightning resistances": ("ColdResist", "LightningResist"),
    "fire and chaos resistances": ("FireResist", "ChaosResist"),
    "cold and chaos resistances": ("ColdResist", "ChaosResist"),
    "lightning and chaos resistances": ("LightningResist", "ChaosResist"),
    "all elemental resistances": ("ElementalResist",),
    "all resistances": ("ElementalResist", "ChaosResist"),
}

_INCREASED_STAT_NAMES: dict[str, tuple[str, ...]] = {
    "maximum life": ("Life",),
    "maximum mana": ("Mana",),
    "maximum energy shield": ("EnergyShield",),
    "energy shield": ("EnergyShield",),
    "armour": ("Armour",),
    "evasion rating": ("Evasion",),
    "armour and evasion": ("ArmourAndEvasion",),
    "evasion and energy shield": ("EvasionAndEnergyShield",),
    "armour and energy shield": ("ArmourAndEnergyShield",),
    "mana regeneration rate": ("ManaRegen",),
    "life recovery rate": ("LifeRecoveryRate",),
    "mana recovery rate": ("ManaRecoveryRate",),
    "energy shield recovery rate": ("EnergyShieldRecoveryRate",),
    "recovery rate of life, mana and energy shield": (
        "LifeRecoveryRate",
        "ManaRecoveryRate",
        "EnergyShieldRecoveryRate",
    ),
}


@dataclass(frozen=True, slots=True)
class ItemDefenceMetadata:
    armour: float | None = None
    evasion: float | None = None
    energy_shield: float | None = None
    ward: float | None = None
    armour_base_percentile: float | None = None
    evasion_base_percentile: float | None = None
    energy_shield_base_percentile: float | None = None
    ward_base_percentile: float | None = None

    def displayed(self, name: str) -> float | None:
        return {
            "Armour": self.armour,
            "Evasion": self.evasion,
            "EnergyShield": self.energy_shield,
            "Ward": self.ward,
        }[name]

    def percentile(self, name: str) -> float | None:
        return {
            "Armour": self.armour_base_percentile,
            "Evasion": self.evasion_base_percentile,
            "EnergyShield": self.energy_shield_base_percentile,
            "Ward": self.ward_base_percentile,
        }[name]


@dataclass(frozen=True, slots=True)
class ClusterJewelItemData:
    node_count: int
    socket_count: int
    small_passive_stats: tuple[str, ...]
    added_small_passive_stats: tuple[str, ...]
    notables: tuple[str, ...]
    increased_effect: int


@dataclass(frozen=True, slots=True)
class ParsedItem:
    rarity: str | None
    name: str | None
    base_type: str | None
    quality: int
    defences: ItemDefenceMetadata
    allocated_passives: tuple[str, ...]
    cluster_jewel: ClusterJewelItemData | None
    modifiers: tuple[Modifier, ...]
    unsupported_lines: tuple[str, ...]


def parse_item(raw_item: str, *, source: str) -> ParsedItem:
    lines = [line.strip() for line in raw_item.splitlines() if line.strip()]
    rarity: str | None = None
    name: str | None = None
    base_type: str | None = None
    modifier_start = 0

    if lines and lines[0].lower().startswith("rarity:"):
        rarity = lines[0].split(":", maxsplit=1)[1].strip()
        if len(lines) > 1:
            name = lines[1]
        if len(lines) > 2:
            base_type = lines[2]
        modifier_start = 3

    quality, defences = _parse_item_metadata(lines[modifier_start:])
    cluster_jewel = _parse_cluster_jewel_data(base_type, lines[modifier_start:])
    allocated_passives: list[str] = []
    modifiers: list[Modifier] = []
    unsupported_lines: list[str] = []
    for original_line in lines[modifier_start:]:
        line = _CRAFT_TAG.sub("", original_line).strip()
        allocated_passive = _ALLOCATES_PASSIVE.match(line)
        if allocated_passive:
            allocated_passives.append(allocated_passive["name"])
            continue
        if cluster_jewel is not None and _is_cluster_jewel_line(line):
            continue
        if _is_metadata_line(line):
            continue
        parsed_modifiers = parse_modifier_line(line, source=source)
        if parsed_modifiers:
            modifiers.extend(parsed_modifiers)
        else:
            unsupported_lines.append(original_line)

    return ParsedItem(
        rarity=rarity,
        name=name,
        base_type=base_type,
        quality=quality,
        defences=defences,
        allocated_passives=tuple(allocated_passives),
        cluster_jewel=cluster_jewel,
        modifiers=tuple(modifiers),
        unsupported_lines=tuple(unsupported_lines),
    )


def _is_metadata_line(line: str) -> bool:
    metadata_prefixes = (
        "Unique ID:", "Item Level:", "Quality:", "Sockets:", "LevelReq:", "Implicits:",
        "Armour:", "Evasion Rating:", "Evasion:", "Energy Shield:", "Ward:",
        "ArmourBasePercentile:", "EvasionBasePercentile:",
        "EnergyShieldBasePercentile:", "WardBasePercentile:",
    )
    return line.startswith(metadata_prefixes) or line == "Corrupted"


def _parse_cluster_jewel_data(
    base_type: str | None,
    lines: list[str],
) -> ClusterJewelItemData | None:
    if base_type not in {"Small Cluster Jewel", "Medium Cluster Jewel", "Large Cluster Jewel"}:
        return None
    cleaned_lines = tuple(_CRAFT_TAG.sub("", line).strip() for line in lines)
    node_counts = tuple(
        int(match["count"])
        for line in cleaned_lines
        if (match := _CLUSTER_NODE_COUNT.fullmatch(line))
    )
    small_passive_stats = tuple(
        match["stat"]
        for line in cleaned_lines
        if (match := _CLUSTER_SMALL_PASSIVE.fullmatch(line))
    )
    if len(node_counts) != 1 or not small_passive_stats:
        return None
    socket_counts = tuple(
        int(match["count"])
        for line in cleaned_lines
        if (match := _CLUSTER_SOCKET_COUNT.fullmatch(line))
    )
    effect_values = tuple(
        int(match["value"])
        for line in cleaned_lines
        if (match := _CLUSTER_INCREASED_EFFECT.fullmatch(line))
    )
    return ClusterJewelItemData(
        node_count=node_counts[0],
        socket_count=socket_counts[0] if len(socket_counts) == 1 else 0,
        small_passive_stats=small_passive_stats,
        added_small_passive_stats=tuple(
            match["stat"]
            for line in cleaned_lines
            if (match := _CLUSTER_ADDED_STAT.fullmatch(line))
        ),
        notables=tuple(
            match["name"]
            for line in cleaned_lines
            if (match := _CLUSTER_NOTABLE.fullmatch(line))
            and match["name"] != "a Jewel Socket"
        ),
        increased_effect=effect_values[0] if len(effect_values) == 1 else 0,
    )


def _is_cluster_jewel_line(line: str) -> bool:
    return any(
        pattern.fullmatch(line)
        for pattern in (
            _CLUSTER_NODE_COUNT,
            _CLUSTER_SOCKET_COUNT,
            _CLUSTER_SMALL_PASSIVE,
            _CLUSTER_ADDED_STAT,
            _CLUSTER_NOTABLE,
            _CLUSTER_INCREASED_EFFECT,
        )
    )


def _parse_item_metadata(lines: list[str]) -> tuple[int, ItemDefenceMetadata]:
    quality = 0
    displayed: dict[str, float] = {}
    percentiles: dict[str, float] = {}
    displayed_names = {
        "Armour": "armour", "Evasion Rating": "evasion", "Evasion": "evasion",
        "Energy Shield": "energy_shield", "Ward": "ward",
    }
    percentile_names = {
        "Armour": "armour_base_percentile", "Evasion": "evasion_base_percentile",
        "EnergyShield": "energy_shield_base_percentile", "Ward": "ward_base_percentile",
    }
    for original_line in lines:
        line = _CRAFT_TAG.sub("", original_line).strip()
        quality_match = _QUALITY.match(line)
        if quality_match:
            quality = int(quality_match["value"])
            continue
        displayed_match = _DISPLAYED_DEFENCE.match(line)
        if displayed_match:
            displayed[displayed_names[displayed_match["name"]]] = float(displayed_match["value"])
            continue
        percentile_match = _BASE_PERCENTILE.match(line)
        if percentile_match:
            percentiles[percentile_names[percentile_match["name"]]] = float(percentile_match["value"])
    return quality, ItemDefenceMetadata(**displayed, **percentiles)


def parse_modifier_line(line: str, *, source: str) -> tuple[Modifier, ...]:
    flag_name = _FLAG_MODIFIERS.get(line.lower())
    if flag_name is not None:
        return (Modifier(flag_name, ModifierType.FLAG, True, source=source),)

    gem_level = _GEM_LEVEL.match(line)
    if gem_level:
        category = gem_level["category"].title()
        return (
            Modifier(
                f"GemLevel{category}Spell",
                ModifierType.BASE,
                float(gem_level["value"]),
                source=source,
            ),
        )

    regenerate = _REGENERATE.match(line)
    if regenerate:
        return (
            Modifier(
                _resource_modifier_name(regenerate["resource"], "Regen"),
                ModifierType.BASE,
                float(regenerate["value"]),
                source=source,
            ),
        )

    added_stat = _ADDED_STAT.match(line)
    if added_stat:
        names = _ADDED_STAT_NAMES.get(added_stat["stat"].lower())
        if names:
            return tuple(
                Modifier(name, ModifierType.BASE, float(added_stat["value"]), source=source)
                for name in names
            )

    added_percent_stat = _ADDED_PERCENT_STAT.match(line)
    if added_percent_stat:
        names = _ADDED_STAT_NAMES.get(added_percent_stat["stat"].lower())
        if names:
            return tuple(
                Modifier(name, ModifierType.BASE, float(added_percent_stat["value"]), source=source)
                for name in names
            )

    increased_stat = _INCREASED_STAT.match(line)
    if increased_stat:
        names = _INCREASED_STAT_NAMES.get(increased_stat["stat"].lower())
        if names:
            return tuple(
                Modifier(name, ModifierType.INCREASED, float(increased_stat["value"]), source=source)
                for name in names
            )
    return ()


def _resource_modifier_name(resource: str, suffix: str) -> str:
    return f"{resource.title().replace(' ', '')}{suffix}"