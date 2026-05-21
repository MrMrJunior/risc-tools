from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Callable


FilenameBuilder = Callable[[dict[str, str]], str]
SourcePathBuilder = Callable[[Path, dict[str, str]], Path | None]


@dataclass(frozen=True)
class OutputDefinition:
    write_node: str
    category_dir: str
    filename_builder: FilenameBuilder


@dataclass(frozen=True)
class AuxiliaryReadDefinition:
    node_name: str
    source_path_builder: SourcePathBuilder


@dataclass(frozen=True)
class RuleDefinition:
    name: str
    pattern: re.Pattern[str]
    read_node: str
    outputs: tuple[OutputDefinition, ...]
    auxiliary_reads: tuple[AuxiliaryReadDefinition, ...] = ()

    def match(self, stem: str):
        return self.pattern.fullmatch(stem)


@dataclass(frozen=True)
class ResolvedOutput:
    write_node: str
    category_dir: str
    filename_stem: str


@dataclass(frozen=True)
class ResolvedReadAssignment:
    node_name: str
    source_file: Path


@dataclass(frozen=True)
class ResolvedJob:
    rule_name: str
    primary_read_node: str
    read_assignments: tuple[ResolvedReadAssignment, ...]
    outputs: tuple[ResolvedOutput, ...]
    tokens: dict[str, str]


@dataclass(frozen=True)
class ExportProfile:
    name: str
    description: str
    rules: tuple[RuleDefinition, ...]

    def resolve_source(self, source_file: Path) -> ResolvedJob | None:
        stem = source_file.stem
        for rule in self.rules:
            match = rule.match(stem)
            if match is None:
                continue

            tokens = dict(match.groupdict())
            read_assignments = [
                ResolvedReadAssignment(
                    node_name=rule.read_node,
                    source_file=source_file,
                )
            ]
            for auxiliary_read in rule.auxiliary_reads:
                resolved_path = auxiliary_read.source_path_builder(source_file, tokens)
                if resolved_path is None:
                    continue
                read_assignments.append(
                    ResolvedReadAssignment(
                        node_name=auxiliary_read.node_name,
                        source_file=resolved_path,
                    )
                )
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
                primary_read_node=rule.read_node,
                read_assignments=tuple(read_assignments),
                outputs=outputs,
                tokens=tokens,
            )
        return None

    def read_node_names(self) -> tuple[str, ...]:
        names: list[str] = []
        for rule in self.rules:
            if rule.read_node not in names:
                names.append(rule.read_node)
            for auxiliary_read in rule.auxiliary_reads:
                if auxiliary_read.node_name not in names:
                    names.append(auxiliary_read.node_name)
        return tuple(names)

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
    background_name = "{0}_Background".format(tokens["prefix"])
    variant = (tokens.get("background_variant") or "").strip()
    if variant:
        return "{0}_{1}".format(background_name, variant)
    return background_name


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


def _build_switch_alpha_fix_path(source_file: Path, tokens: dict[str, str]) -> Path:
    variant = tokens["variant"]
    if ("dial" not in variant.lower()) and ("knob" not in variant.lower()):
        return source_file

    target_finish = "AntiqueBronze"
    if tokens["finish"].lower() == target_finish.lower():
        return source_file

    stem = "{0}_SMCPos{1}_{2}_{3}Switch".format(
        tokens["prefix"],
        tokens["pos"],
        variant,
        target_finish,
    )
    target_file = source_file.with_name("{0}{1}".format(stem, source_file.suffix))

    current_finish_dir = "{0}Switch".format(tokens["finish"])
    target_finish_dir = "{0}Switch".format(target_finish)
    parent = source_file.parent
    if parent.name.lower() == current_finish_dir.lower():
        target_file = parent.with_name(target_finish_dir) / target_file.name

    return target_file


SWITCH_CONFIGURATOR_PROFILE = ExportProfile(
    name="switch_configurator",
    description="Profile-driven multi-output exporter for switch configurator EXRs.",
    rules=(
        RuleDefinition(
            name="background",
            pattern=re.compile(
                r"^(?P<prefix>.+?)_Background(?:_(?P<background_variant>.+))?$",
                re.IGNORECASE,
            ),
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
            auxiliary_reads=(
                AuxiliaryReadDefinition(
                    node_name="SRC_SWITCH_ALPHA_FIX",
                    source_path_builder=_build_switch_alpha_fix_path,
                ),
            ),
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
