"""Deterministic source bundle for the approved one-session valuation variant."""

from __future__ import annotations

import json
import re

from . import comparison_20261107_sid_cash_single_base_bundle as predecessor
from . import comparison_20261231_valuation_carry_render as overlay

PREFIX = predecessor.PREFIX
MODULE = PREFIX + "comparison_20261231_valuation_carry_bundle.py"
PREDECESSOR_MODULE = predecessor.MODULE
PREDECESSOR_SHA256 = "fb75e8cde2f99b1ace170e42d74d00b77714b3611a1dc7c117f5ec3f614e0dd1"
RUNTIME_PATH = PREFIX + "valuation_carry_20261231.py"
RENDER_PATH = PREFIX + "comparison_20261231_valuation_carry_render.py"
SOURCE_EPOCH = "TPR-SID-CASH-VALUATION-CARRY-20261231-v1"
REPORT_SCHEMA = "tpr-sid-cash-valuation-carry-project-bundle-v1"
STUDY_ID = predecessor.STUDY_ID
PARENT_STUDY_ID = predecessor.PARENT_STUDY_ID
PARENT_SOURCE_EPOCH = predecessor.SOURCE_EPOCH
PREFLIGHT_MODULE = predecessor.PREFLIGHT_MODULE
EXCLUDED_SID_SHA256 = predecessor.EXCLUDED_SID_SHA256
REGISTRY_CREATION_OWNER_SHA256 = predecessor.REGISTRY_CREATION_OWNER_SHA256
ARMS = predecessor.ARMS
CANDIDATES = dict(predecessor.CANDIDATES)
MAX_SOURCE_BYTES = predecessor.MAX_SOURCE_BYTES
MAX_CLOUD_FILE_BYTES = predecessor.MAX_CLOUD_FILE_BYTES
MAX_TOTAL_SOURCE_BYTES = predecessor.MAX_TOTAL_SOURCE_BYTES + 2 * MAX_SOURCE_BYTES

bundle, preflight = predecessor.bundle, predecessor.preflight
_wire, _sha = predecessor._wire, predecessor._sha
_packet, _policy_metadata = predecessor._packet, predecessor._policy_metadata

OWNER_INSTRUCTION = (
    "ok, implement the one-session carry-forward for valuation only across all five arms. "
    "once QuantConnect is active, test OFF first and run the other arms only after OFF "
    "passes the accounting checks."
)
OWNER_SHA256 = _sha(OWNER_INSTRUCTION.encode("utf-8"))

PINS = {
    **predecessor.PINS,
    PREDECESSOR_MODULE: PREDECESSOR_SHA256,
    RENDER_PATH: "24be80309a6e0172dac445e609191bc24a8a38a36da414c923469164460049a9",
    RUNTIME_PATH: "e7d3c2b3f43c2653260a8bb9cde2b8fe3a3771fc5a89f5acad7cfbb741419f9f",
}
REQUIRED_SOURCES = frozenset(PINS)


class CarryBundleRefusal(ValueError):
    """Fixed-purpose variant source or provenance mismatch."""


def _fail():
    raise CarryBundleRefusal("valuation carry bundle refused") from None


def _sources(public_sources):
    if type(public_sources) is not dict or set(public_sources) != REQUIRED_SOURCES:
        _fail()
    total = 0
    for name, expected in PINS.items():
        raw = public_sources[name]
        if type(raw) is not bytes or not 0 < len(raw) <= MAX_SOURCE_BYTES or _sha(raw) != expected:
            _fail()
        total += len(raw)
    if total > MAX_TOTAL_SOURCE_BYTES:
        _fail()


def _operation_prefix(arm):
    return "TPR-CMP28-" + ("OFF-" if arm == "cap_off" else "") + "SID-CASH-20261107-VCARRY-"


def build_cash_candidate(*, public_sources, project_bindings_raw,
        expected_project_bindings_sha256, arm, operation_id, attempt,
        prior_attempts_looks_sha256, latest_owner_instruction_sha256):
    """Render the carry variant while preserving the existing financial input bytes."""
    try:
        if (arm not in ARMS or type(operation_id) is not str or len(operation_id) > 125
                or re.fullmatch(re.escape(_operation_prefix(arm)) + r"[A-Za-z0-9][A-Za-z0-9_.-]*",
                    operation_id) is None
                or latest_owner_instruction_sha256 != OWNER_SHA256):
            _fail()
        _sources(public_sources)
        prior_files, prior_raw = predecessor.build_cash_candidate(
            public_sources={name: public_sources[name] for name in predecessor.REQUIRED_SOURCES},
            project_bindings_raw=project_bindings_raw,
            expected_project_bindings_sha256=expected_project_bindings_sha256,
            arm=arm, operation_id=operation_id, attempt=attempt,
            prior_attempts_looks_sha256=prior_attempts_looks_sha256,
            latest_owner_instruction_sha256=predecessor.OWNER_SHA256)
        prior_report = json.loads(prior_raw)
        config = preflight._config(prior_files["comparison_20261028_config.py"])
        sources = {name: _sha(raw) for name, raw in sorted(public_sources.items())}
        closure = _sha(_wire({
            "schema": "tpr-sid-cash-valuation-carry-template-v1",
            "source_epoch": SOURCE_EPOCH,
            "previous_closure_sha256": config["source_template_closure_sha256"],
            "source_hashes": sources,
            "owner_instruction_sha256": OWNER_SHA256,
            "valuation_carry_max_trading_sessions": 1,
            "carry_for_execution": False,
        }))
        config["source_template_closure_sha256"] = closure
        config_raw = _wire(config)
        config_sha = _sha(config_raw)
        files = dict(prior_files)
        files["comparison_20261028_config.py"] = (
            "CONFIG_JSON = " + repr(config_raw.decode("ascii")) + "\n").encode("ascii")
        driver = prior_report["single_base_class_shape"]["candidate_module"] + ".py"
        files[driver] = bundle._assignment(files[driver], "EXPECTED_CONFIG_SHA256",
            repr(prior_report["config_sha256"]), repr(config_sha))
        files = overlay.render(files, arm=arm, runtime_raw=public_sources[RUNTIME_PATH])
        if set(files) != set(prior_files):
            _fail()
        changed = {name for name in files if files[name] != prior_files[name]}
        # The carry transform may change these algorithm files and the rendered
        # main, plus the one line of the cash ledger that keeps a split's
        # cash-in-lieu price. Policy, inputs, calendar and journal storage
        # modules are pinned byte for byte.
        permitted = {"main.py", "extended_core.py", "extended_algorithm_successor.py", "comparison_20261028_config.py",
            "comparison_20261028_algorithm.py", "comparison_20261028_multi_algorithm.py"}
        if (not {"main.py", driver, "comparison_20261028_config.py"} <= changed
                or not changed <= permitted):
            _fail()
        predecessor.predecessor._checked_cloud(files)
        hashes = {name: _sha(raw) for name, raw in sorted(files.items())}
        shape = dict(prior_report["single_base_class_shape"])
        shape["source_class_chain"].insert(2, "_ValuationCarryLayer")
        shape["all_methods_and_global_helpers_preserved"] = False
        shape["all_other_top_level_statements_preserved"] = False
        shape["candidate_import_immediately_before_resource_class"] = False
        report = dict(prior_report, schema=REPORT_SCHEMA, source_epoch=SOURCE_EPOCH,
            main_class="Main(_ResourceRecoveryLayer)", single_base_class_shape=shape,
            latest_owner_instruction_sha256=OWNER_SHA256,
            predecessor_source_epoch=predecessor.SOURCE_EPOCH,
            predecessor_builder_source_sha256=PREDECESSOR_SHA256,
            predecessor_config_sha256=prior_report["config_sha256"],
            predecessor_rendered_source_closure_sha256=prior_report["rendered_source_closure_sha256"],
            predecessor_source_template_closure_sha256=prior_report["source_template_closure_sha256"],
            config_sha256=config_sha, source_template_closure_sha256=closure,
            template_source_hashes=sources, cloud_source_hashes=hashes,
            cloud_source_bytes={name: len(raw) for name, raw in sorted(files.items())},
            rendered_source_closure_sha256=_sha(_wire(hashes)), changed_from_v2_files=sorted(changed),
            source_load_correction_only=False, additional_strategy_economics_changed_vs_v1=True,
            v1_financial_function_bodies_unchanged=False,
            v1_global_helpers_and_cooperative_super_order_preserved=False,
            cloud_layout="fixed-single-base-valuation-carry-v1",
            valuation_carry_max_trading_sessions=1, carry_for_execution=False,
            accepted_performance=None)
        report.pop("changed_from_v1_files")
        return files, _wire(report) + b"\n"
    except CarryBundleRefusal:
        raise
    except (AttributeError, KeyError, TypeError, ValueError, SyntaxError,
            UnicodeError, OverflowError, RecursionError):
        _fail()
