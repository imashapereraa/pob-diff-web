from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from .build_document import BuildDocument, Gem, SocketGroup
from .game_data import GameDataError
from .skill_data import SkillCatalog, SkillDefinition


@dataclass(frozen=True, slots=True)
class ActiveSkill:
    socket_group_index: int
    slot: str | None
    label: str | None
    skill: SkillDefinition
    gem: Gem
    supports: Mapping[str, Gem]
    support_definitions: Mapping[str, SkillDefinition]

    @property
    def level(self) -> int:
        return self.gem.level or 1

    @property
    def quality(self) -> int:
        return self.gem.quality or 0


def select_active_skills(document: BuildDocument, catalog: SkillCatalog | None = None) -> tuple[ActiveSkill, ...]:
    active_catalog = catalog or SkillCatalog.load()
    tree_version = document.passive_spec.tree_version if document.passive_spec is not None else None
    skills: list[ActiveSkill] = []
    for index, group in enumerate(document.socket_groups, start=1):
        if not group.enabled:
            continue
        selected = _select_group_skill(group, active_catalog, tree_version)
        if selected is not None:
            gem = _main_gem(group, active_catalog, tree_version)
            supports = _supports(group, active_catalog, tree_version)
            skills.append(
                ActiveSkill(
                    socket_group_index=index,
                    slot=group.slot,
                    label=group.label,
                    skill=selected,
                    gem=gem,
                    supports=supports,
                    support_definitions={
                        identifier: active_catalog.require(identifier, tree_version)
                        for identifier in supports
                    },
                )
            )
    return tuple(skills)


def _select_group_skill(
    group: SocketGroup,
    catalog: SkillCatalog,
    version: str | None,
) -> SkillDefinition | None:
    active_gems = _active_gems(group, catalog, version)
    if not active_gems:
        return None
    selected_index = group.main_active_skill_calcs - 1
    if selected_index >= len(active_gems):
        raise GameDataError(f"Socket group main active skill index {group.main_active_skill_calcs} is out of range.")
    return active_gems[selected_index][1]


def _main_gem(group: SocketGroup, catalog: SkillCatalog, version: str | None) -> Gem:
    active_gems = _active_gems(group, catalog, version)
    return active_gems[group.main_active_skill_calcs - 1][0]


def _active_gems(
    group: SocketGroup,
    catalog: SkillCatalog,
    version: str | None,
) -> list[tuple[Gem, SkillDefinition]]:
    result: list[tuple[Gem, SkillDefinition]] = []
    for gem in group.gems:
        if not gem.enabled or gem.skill_id is None:
            continue
        definition = catalog.require(gem.skill_id, version)
        if not definition.support:
            result.append((gem, definition))
    return result


def _supports(group: SocketGroup, catalog: SkillCatalog, version: str | None) -> Mapping[str, Gem]:
    supports: dict[str, Gem] = {}
    for gem in group.gems:
        if not gem.enabled or gem.skill_id is None:
            continue
        if catalog.require(gem.skill_id, version).support:
            supports[gem.skill_id] = gem
    return supports