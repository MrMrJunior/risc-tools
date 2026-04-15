from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Callable


FilenameBuilder = Callable[[dict[str, str]], str]


@dataclass(frozen=True)
class OutputDefinition:
    write_node: str
    category_dir: str
    filename_builder: FilenameBuilder


@dataclass(frozen=True)
class RuleDefinition:
    name: str
    pattern: re.Pattern[str]
    read_node: str
    outputs: tuple[OutputDefinition, ...]

    def match(self, stem: str):
        return self.pattern.fullmatch(stem)


@dataclass(frozen=True)
class ResolvedOutput:
    write_node: str
    category_dir: str
    filename_stem: str


@dataclass(frozen=True)
class ResolvedJob:
    rule_name: str
    read_node: str
    outputs: tuple[ResolvedOutput, ...]
    tokens: dict[str, str]


@dataclass(frozen=True)
class ExportProfile:
    name: str
    description: str
    rules: tuple[RuleDefinition, ...]

    def resolve_source(self, stem: str) -> ResolvedJob | None:
        for rule in self.rules:
            match = rule.match(stem)
            if match is None:
                continue

            tokens = dict(match.groupdict())
            outputs = tuple(
                ResolvedOutput(
                    write_node=output.write_node,
                    category_dir=output.category_dir,
                    filename_stem=output.filename_builder(tokens),
                )
                for output in rule.outputs
            )
            return ResolvedJob(
                rule_name=rule.name,
                read_node=rule.read_node,
                outputs=outputs,
                tokens=tokens,
            )
        return None

    def read_node_names(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(rule.read_node for rule in self.rules))

    def write_node_names(self) -> tuple[str, ...]:
        names: list[str] = []
        for rule in self.rules:
            for output in rule.outputs:
                if output.write_node not in names:
                    names.append(output.write_node)
        return tuple(names)


def _normalize_switch_variant(variant: str) -> str:
    if variant.lower().startswith("switch"):
        return "Toggle{0}".format(variant[6:])
    return variant


def _build_background_name(tokens: dict[str, str]) -> str:
    return "{0}_Background".format(tokens["prefix"])


def _build_plate_name(tokens: dict[str, str]) -> str:
    return "{0}_Plate_{1}_{2}".format(
        tokens["prefix"],
        tokens["layout"],
        tokens["finish"],
    )


def _build_switch_name(tokens: dict[str, str]) -> str:
    return "{0}_Pos{1}_{2}_{3}".format(
        tokens["prefix"],
        tokens["pos"],
        _normalize_switch_variant(tokens["variant"]),
        tokens["finish"],
    )


def _build_shadow_name(tokens: dict[str, str]) -> str:
    return "{0}_shadow".format(_build_switch_name(tokens))


def _build_reflection_name(tokens: dict[str, str]) -> str:
    return "{0}_reflection".format(_build_switch_name(tokens))


SWITCH_CONFIGURATOR_PROFILE = ExportProfile(
    name="switch_configurator",
    description="Profile-driven multi-output exporter for switch configurator EXRs.",
    rules=(
        RuleDefinition(
            name="background",
            pattern=re.compile(r"^(?P<prefix>.+)_Background$", re.IGNORECASE),
            read_node="SRC_BACKGROUND",
            outputs=(
                OutputDefinition(
                    write_node="OUT_BACKGROUND",
                    category_dir="background",
                    filename_builder=_build_background_name,
                ),
            ),
        ),
        RuleDefinition(
            name="plate",
            pattern=re.compile(
                r"^(?P<prefix>.+)_SMCPlate_(?P<layout>[^_]+)_(?P<finish>[^_]+)Plate$",
                re.IGNORECASE,
            ),
            read_node="SRC_PLATE",
            outputs=(
                OutputDefinition(
                    write_node="OUT_PLATE",
                    category_dir="plates",
                    filename_builder=_build_plate_name,
                ),
            ),
        ),
        RuleDefinition(
            name="switch",
            pattern=re.compile(
                r"^(?P<prefix>.+)_SMCPos(?P<pos>\d+)_(?P<variant>[^_]+)_(?P<finish>[^_]+)Switch$",
                re.IGNORECASE,
            ),
            read_node="SRC_SWITCH",
            outputs=(
                OutputDefinition(
                    write_node="OUT_SWITCH",
                    category_dir="switches",
                    filename_builder=_build_switch_name,
                ),
                OutputDefinition(
                    write_node="OUT_SHADOW",
                    category_dir="shadows",
                    filename_builder=_build_shadow_name,
                ),
                OutputDefinition(
                    write_node="OUT_REFLECTION",
                    category_dir="reflection",
                    filename_builder=_build_reflection_name,
                ),
            ),
        ),
    ),
)


_PROFILE_REGISTRY = {
    SWITCH_CONFIGURATOR_PROFILE.name: SWITCH_CONFIGURATOR_PROFILE,
}


def available_profiles() -> tuple[str, ...]:
    return tuple(sorted(_PROFILE_REGISTRY))


def get_profile(name: str) -> ExportProfile:
    try:
        return _PROFILE_REGISTRY[name]
    except KeyError as exc:
        raise KeyError("Unknown export profile: {0}".format(name)) from exc
