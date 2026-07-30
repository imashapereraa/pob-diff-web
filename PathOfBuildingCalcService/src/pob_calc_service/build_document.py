import re
from dataclasses import dataclass
from typing import Any
from xml.etree import ElementTree

from .errors import BuildValidationError


def _as_bool(value: str | None, *, default: bool = False) -> bool:
    if value is None:
        return default
    return value == "true"


def _as_int(value: str | None, *, default: int | None = None) -> int | None:
    if value is None or value == "nil":
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise BuildValidationError() from exc


def _input_value(element: ElementTree.Element) -> bool | float | str:
    attributes = element.attrib
    if "boolean" in attributes:
        return _as_bool(attributes["boolean"])
    if "number" in attributes:
        try:
            return float(attributes["number"])
        except ValueError as exc:
            raise BuildValidationError() from exc
    if "string" in attributes:
        return attributes["string"]
    raise BuildValidationError("Each calculation input needs a boolean, number, or string value.")


@dataclass(frozen=True, slots=True)
class BuildMetadata:
    level: int
    class_name: str | None
    ascendancy_name: str | None
    main_socket_group: int
    target_version: str | None


@dataclass(frozen=True, slots=True)
class Gem:
    name: str
    gem_id: str | None
    skill_id: str | None
    level: int | None
    quality: int | None
    quality_id: str | None
    enabled: bool
    count: int
    skill_part_calcs: int | None
    skill_stage_count_calcs: int | None
    skill_mine_count_calcs: int | None
    skill_minion_calcs: str | None


@dataclass(frozen=True, slots=True)
class SocketGroup:
    enabled: bool
    include_in_full_dps: bool
    label: str | None
    slot: str | None
    main_active_skill: int
    main_active_skill_calcs: int
    gems: tuple[Gem, ...]


@dataclass(frozen=True, slots=True)
class MasterySelection:
    node_id: int
    effect_id: int


@dataclass(frozen=True, slots=True)
class PassiveOverride:
    node_id: int
    name: str | None
    active_effect_image: str | None
    icon: str | None


@dataclass(frozen=True, slots=True)
class PassiveSpec:
    class_id: int | None
    ascendancy_class_id: int | None
    secondary_ascendancy_class_id: int | None
    tree_version: str | None
    cluster_hash_format_version: int
    allocated_nodes: tuple[int, ...]
    mastery_selections: tuple[MasterySelection, ...]
    jewels: dict[int, int]
    overrides: tuple[PassiveOverride, ...]


@dataclass(frozen=True, slots=True)
class ItemSet:
    identifier: int
    use_second_weapon_set: bool
    slots: dict[str, int]
    active_flasks: frozenset[str]


@dataclass(frozen=True, slots=True)
class BuildDocument:
    metadata: BuildMetadata
    calculation_inputs: dict[str, bool | float | str]
    configuration_inputs: dict[str, bool | float | str]
    socket_groups: tuple[SocketGroup, ...]
    passive_spec: PassiveSpec | None
    items: dict[int, str]
    active_item_set: ItemSet | None

    @classmethod
    def from_xml(cls, xml_text: str) -> "BuildDocument":
        try:
            root = ElementTree.fromstring(xml_text)
        except ElementTree.ParseError as exc:
            raise BuildValidationError() from exc
        if root.tag != "PathOfBuilding":
            raise BuildValidationError("The XML root element must be PathOfBuilding.")

        build_element = root.find("Build")
        if build_element is None:
            raise BuildValidationError("The XML document is missing its Build element.")
        metadata = BuildMetadata(
            level=_as_int(build_element.get("level"), default=1) or 1,
            class_name=build_element.get("className"),
            ascendancy_name=build_element.get("ascendClassName"),
            main_socket_group=_as_int(build_element.get("mainSocketGroup"), default=1) or 1,
            target_version=build_element.get("targetVersion"),
        )

        calculation_inputs = cls._read_inputs(root.find("Calcs"))
        configuration_inputs = cls._read_inputs(root.find("Config"))
        socket_groups = cls._read_socket_groups(root.find("Skills"))
        passive_spec = cls._read_passive_spec(root.find("Tree"))
        items, active_item_set = cls._read_items(root.find("Items"))

        return cls(
            metadata=metadata,
            calculation_inputs=calculation_inputs,
            configuration_inputs=configuration_inputs,
            socket_groups=socket_groups,
            passive_spec=passive_spec,
            items=items,
            active_item_set=active_item_set,
        )

    @staticmethod
    def _read_inputs(section: ElementTree.Element | None) -> dict[str, bool | float | str]:
        if section is None:
            return {}
        inputs: dict[str, bool | float | str] = {}
        for element in section.findall("Input"):
            name = element.get("name")
            if not name:
                raise BuildValidationError("Each calculation input needs a name.")
            inputs[name] = _input_value(element)
        return inputs

    @staticmethod
    def _read_socket_groups(section: ElementTree.Element | None) -> tuple[SocketGroup, ...]:
        if section is None:
            return ()
        direct_skills = section.findall("Skill")
        skill_sets = section.findall("SkillSet")
        if not skill_sets:
            return BuildDocument._parse_socket_groups(direct_skills)
        if direct_skills:
            raise BuildValidationError("Skills cannot mix direct Skill and nested SkillSet elements.")

        active_set_id = _as_int(section.get("activeSkillSet"))
        if active_set_id is None:
            raise BuildValidationError("Nested skill sets require an activeSkillSet.")
        sets_by_id: dict[int, ElementTree.Element] = {}
        for skill_set in skill_sets:
            skill_set_id = _as_int(skill_set.get("id"))
            if skill_set_id is None:
                raise BuildValidationError("Each SkillSet needs an id.")
            if skill_set_id in sets_by_id:
                raise BuildValidationError(f"Duplicate SkillSet id {skill_set_id}.")
            sets_by_id[skill_set_id] = skill_set
        active_set = sets_by_id.get(active_set_id)
        if active_set is None:
            raise BuildValidationError(f"The active SkillSet {active_set_id} is missing.")
        return BuildDocument._parse_socket_groups(active_set.findall("Skill"))

    @staticmethod
    def _parse_socket_groups(skills: list[ElementTree.Element]) -> tuple[SocketGroup, ...]:
        groups: list[SocketGroup] = []
        for skill in skills:
            gems = tuple(
                Gem(
                    name=gem.get("nameSpec", ""),
                    gem_id=gem.get("gemId"),
                    skill_id=gem.get("skillId"),
                    level=_as_int(gem.get("level")),
                    quality=_as_int(gem.get("quality")),
                    quality_id=gem.get("qualityId"),
                    enabled=_as_bool(gem.get("enabled"), default=True),
                    count=_as_int(gem.get("count"), default=1) or 1,
                    skill_part_calcs=_as_int(gem.get("skillPartCalcs")),
                    skill_stage_count_calcs=_as_int(gem.get("skillStageCountCalcs")),
                    skill_mine_count_calcs=_as_int(gem.get("skillMineCountCalcs")),
                    skill_minion_calcs=gem.get("skillMinionCalcs"),
                )
                for gem in skill.findall("Gem")
            )
            groups.append(
                SocketGroup(
                    enabled=_as_bool(skill.get("enabled"), default=_as_bool(skill.get("active"))),
                    include_in_full_dps=_as_bool(skill.get("includeInFullDPS")),
                    label=skill.get("label"),
                    slot=skill.get("slot"),
                    main_active_skill=_as_int(skill.get("mainActiveSkill"), default=1) or 1,
                    main_active_skill_calcs=_as_int(skill.get("mainActiveSkillCalcs"), default=1) or 1,
                    gems=gems,
                )
            )
        return tuple(groups)

    @staticmethod
    def _read_passive_spec(section: ElementTree.Element | None) -> PassiveSpec | None:
        if section is None:
            return None
        spec = section.find("Spec")
        if spec is None:
            return None
        nodes = _parse_node_list(spec.get("nodes", ""))
        mastery_selections = _parse_mastery_selections(spec.get("masteryEffects"))
        jewels: dict[int, int] = {}
        for socket in spec.findall("./Sockets/Socket"):
            node_id = _as_int(socket.get("nodeId"))
            item_id = _as_int(socket.get("itemId"))
            if node_id is None or item_id is None:
                raise BuildValidationError("Each passive socket needs nodeId and itemId.")
            if node_id in jewels:
                raise BuildValidationError(f"Duplicate passive socket nodeId {node_id}.")
            if item_id > 0:
                jewels[node_id] = item_id
        overrides: list[PassiveOverride] = []
        for override in spec.findall("./Overrides/Override"):
            node_id = _as_int(override.get("nodeId"))
            if node_id is None:
                raise BuildValidationError("Each passive override needs a nodeId.")
            overrides.append(
                PassiveOverride(
                    node_id=node_id,
                    name=override.get("dn"),
                    active_effect_image=override.get("activeEffectImage"),
                    icon=override.get("icon"),
                )
            )
        return PassiveSpec(
            class_id=_as_int(spec.get("classId")),
            ascendancy_class_id=_as_int(spec.get("ascendClassId")),
            secondary_ascendancy_class_id=_as_int(spec.get("secondaryAscendClassId")),
            tree_version=spec.get("treeVersion"),
            cluster_hash_format_version=_as_int(
                spec.get("clusterHashFormatVersion"),
                default=1 if spec.get("nodes") is not None else 2,
            )
            or 1,
            allocated_nodes=nodes,
            mastery_selections=mastery_selections,
            jewels=jewels,
            overrides=tuple(overrides),
        )

    @staticmethod
    def _read_items(section: ElementTree.Element | None) -> tuple[dict[int, str], ItemSet | None]:
        if section is None:
            return {}, None
        items: dict[int, str] = {}
        for item in section.findall("Item"):
            item_id = _as_int(item.get("id"))
            if item_id is None:
                raise BuildValidationError("Each item needs an id.")
            items[item_id] = item.text or ""

        selected_item_set = _as_int(section.get("activeItemSet"), default=1) or 1
        item_sets = section.findall("ItemSet")
        selected_set = next(
            (item_set for item_set in item_sets if _as_int(item_set.get("id"), default=1) == selected_item_set),
            None,
        )
        slot_elements = selected_set.findall("Slot") if selected_set is not None else section.findall("Slot")
        if not slot_elements:
            return items, None
        slots: dict[str, int] = {}
        active_flasks: set[str] = set()
        for slot in slot_elements:
            slot_name = slot.get("name")
            item_id = _as_int(slot.get("itemId"), default=0) or 0
            if not slot_name:
                raise BuildValidationError("Each item slot needs a name.")
            slots[slot_name] = item_id
            if _as_bool(slot.get("active")):
                active_flasks.add(slot_name)
        item_set_container = selected_set if selected_set is not None else section
        return items, ItemSet(
            identifier=selected_item_set,
            use_second_weapon_set=_as_bool(item_set_container.get("useSecondWeaponSet")),
            slots=slots,
            active_flasks=frozenset(active_flasks),
        )


def _parse_node_list(value: str) -> tuple[int, ...]:
    if not value:
        return ()
    try:
        return tuple(int(node_id) for node_id in value.split(",") if node_id)
    except ValueError as exc:
        raise BuildValidationError("Passive node identifiers must be integers.") from exc


def _parse_mastery_selections(value: str | None) -> tuple[MasterySelection, ...]:
    if not value:
        return ()
    if re.fullmatch(r"\{\d+,\d+\}(?:,\{\d+,\d+\})*", value) is None:
        raise BuildValidationError("Passive masteryEffects has an invalid format.")
    selections = tuple(
        MasterySelection(node_id=int(node_id), effect_id=int(effect_id))
        for node_id, effect_id in re.findall(r"\{(\d+),(\d+)\}", value)
    )
    if len({selection.node_id for selection in selections}) != len(selections):
        raise BuildValidationError("Passive masteryEffects contains duplicate node ids.")
    return selections