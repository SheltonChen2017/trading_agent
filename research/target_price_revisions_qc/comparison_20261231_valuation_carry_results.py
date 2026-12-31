"""Fixed accounting replay for the separately authorized valuation carry variant."""

from __future__ import annotations

import json
import re

from . import comparison_20261107_sid_cash_single_base_results as predecessor
from . import comparison_20261231_valuation_carry_bundle as bundle

MODULE = bundle.PREFIX + "comparison_20261231_valuation_carry_results.py"
SOURCE_EPOCH = "TPR-SID-CASH-VALUATION-CARRY-NATIVE-RESULTS-20261231-v1"
PREDECESSOR_SHA256 = "8c3fa795d594c71c04cd7c4b64df928596a5a997ba0a4334e8e0ada2b3083263"
BUNDLE_SHA256 = "dbe49080808ea375f947303b1fbf443482ce43250cc6414a9ce6f9112ff1db78"
PINS = {**predecessor.PINS, **bundle.PINS, predecessor.MODULE: PREDECESSOR_SHA256,
    bundle.MODULE: BUNDLE_SHA256}
REQUIRED_SOURCES = frozenset(PINS) | {MODULE}

CompletionRefusal = predecessor.CompletionRefusal
STUDY = predecessor.STUDY
METADATA_HELPER = predecessor.METADATA_HELPER
PRIMITIVES_HELPER = predecessor.PRIMITIVES_HELPER
REPLAY_HELPER = predecessor.REPLAY_HELPER


def _regenerate(public_sources, project_bindings_raw, registry_sha256, spec):
    """Bind the private job artifacts to the regenerated carry candidate."""
    files, report_raw = bundle.build_cash_candidate(
        public_sources={name: public_sources[name] for name in bundle.REQUIRED_SOURCES},
        project_bindings_raw=project_bindings_raw, expected_project_bindings_sha256=registry_sha256,
        **spec)
    report = json.loads(report_raw)
    if report.get("schema") != bundle.REPORT_SCHEMA or report.get("source_epoch") != bundle.SOURCE_EPOCH:
        predecessor._fail()
    config = bundle.preflight._config(files["comparison_20261028_config.py"])
    expected = {**{key: config[key] for key in ("study_id", "candidate_id", "arm", "operation_id",
        "attempt", "project_id", "policy_sha256", "calendar_sha256", "source_template_closure_sha256",
        "prior_attempts_looks_sha256")},
        "valuation_carry_policy": predecessor._CARRY_POLICY,
        "config_sha256": report["config_sha256"], "template_source_hashes": report["template_source_hashes"],
        "rendered_source_hashes": report["cloud_source_hashes"],
        "rendered_source_closure_sha256": report["rendered_source_closure_sha256"]}
    return expected, bundle._wire(config)


def _pinned_sources(public_sources):
    if type(public_sources) is not dict or set(public_sources) != REQUIRED_SOURCES:
        predecessor._fail()
    for path, pin in PINS.items():
        raw = public_sources[path]
        if type(raw) is not bytes or not 0 < len(raw) <= 131072 or predecessor._sha(raw) != pin:
            predecessor._fail()
    local = public_sources[MODULE]
    if type(local) is not bytes or not 0 < len(local) <= 131072:
        predecessor._fail()


def build_runtime_helpers(*, public_sources, project_bindings_raw,
        expected_project_bindings_sha256, financial_spec, parent_job_id, terminal_evidence_sha256):
    """Produce the same private replay interface with the carry policy pinned."""
    try:
        _pinned_sources(public_sources)
        selected, needed = predecessor._runtime_nodes(public_sources)
        if predecessor._runtime_ast_digest(selected) != predecessor.RUNTIME_AST_SHA256:
            predecessor._fail()
        predecessor._closed(financial_spec, ("arm", "operation_id", "attempt",
            "prior_attempts_looks_sha256", "latest_owner_instruction_sha256"))
        if (financial_spec["latest_owner_instruction_sha256"] != bundle.OWNER_SHA256
                or type(parent_job_id) is not str or re.fullmatch("[0-9a-f]{32}", parent_job_id) is None):
            predecessor._fail()
        predecessor._hash(terminal_evidence_sha256)
        expected, config_raw = _regenerate(public_sources, project_bindings_raw,
            expected_project_bindings_sha256, financial_spec)
        return predecessor._assemble_runtime(selected, needed, public_sources, config_raw, expected,
            parent_job_id, terminal_evidence_sha256, SOURCE_EPOCH)
    except CompletionRefusal:
        raise
    except Exception:
        predecessor._fail()


def audit_evidence(summary_raw, index_raw, config_raw, calendar_raw, source_calendar_raw, *,
        binding, chunks, public_sources, project_bindings_raw, expected_project_bindings_sha256):
    """Replay supplied evidence only in the carry candidate's exact context."""
    try:
        _pinned_sources(public_sources)
        financial_spec = {**{key: binding[key] for key in ("arm", "operation_id", "attempt",
            "prior_attempts_looks_sha256")}, "latest_owner_instruction_sha256": bundle.OWNER_SHA256}
        expected, _ = _regenerate(public_sources, project_bindings_raw,
            expected_project_bindings_sha256, financial_spec)
        return predecessor._audit_accounting(summary_raw, index_raw, config_raw, calendar_raw,
            source_calendar_raw, binding=binding, chunks=chunks, expected=expected)
    except CompletionRefusal:
        raise
    except Exception:
        predecessor._fail()
