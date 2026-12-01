"""Adapter registry combining built-in M1-M16 adapters and user plugins."""
from __future__ import annotations

from adapters.base import BaseAdapter
from adapters.computation_res import M5LabCalcAdapter, M14ResourceLibAdapter, M16BatchRunAdapter
from adapters.design_tools import M3PrimerDesignAdapter, M11AssemblyAdapter, M13RbsAdapter
from adapters.optional_external import M4MetabolicAdapter, M7StructurePredAdapter, M12CircuitDesignAdapter
from adapters.seq_analysis import M1SequenceAnalysisAdapter, M2CodonOptAdapter
from adapters.structure_eval import M8StructureEvalAdapter
from adapters.verification_seq import (
    M6DesignRulesAdapter,
    M9SequencingAdapter,
    M10PlasmidMapAdapter,
    M15ConstructDiffAdapter,
)
from core.extensions import discover_custom_adapters

BUILTIN_ADAPTERS: dict[str, type[BaseAdapter]] = {
    "M1": M1SequenceAnalysisAdapter,
    "M2": M2CodonOptAdapter,
    "M3": M3PrimerDesignAdapter,
    "M4": M4MetabolicAdapter,
    "M5": M5LabCalcAdapter,
    "M6": M6DesignRulesAdapter,
    "M7": M7StructurePredAdapter,
    "M8": M8StructureEvalAdapter,
    "M9": M9SequencingAdapter,
    "M10": M10PlasmidMapAdapter,
    "M11": M11AssemblyAdapter,
    "M12": M12CircuitDesignAdapter,
    "M13": M13RbsAdapter,
    "M14": M14ResourceLibAdapter,
    "M15": M15ConstructDiffAdapter,
    "M16": M16BatchRunAdapter,
}


def get_adapter(module_id: str) -> BaseAdapter:
    if module_id in BUILTIN_ADAPTERS:
        return BUILTIN_ADAPTERS[module_id]()
    for plugin in discover_custom_adapters():
        if plugin.get("module_id") == module_id and "cls" in plugin:
            return plugin["cls"]()
    raise KeyError(f"Unknown module adapter: {module_id}")
