"""Lane-local dependency and side-effect checks, runnable without operator fixtures."""
from __future__ import annotations

import ast
import contextlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest
from unittest.mock import patch

from research.guidance_revision_drift.__main__ import main
from research.guidance_revision_drift.contracts import load_candidate


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "research" / "guidance_revision_drift"
NEUTRAL_MODULES = {"data.hashing", "data.financial_primitives"}


class GuidanceBoundaryTests(unittest.TestCase):
    def test_transitive_local_dependencies_are_only_lane_and_neutral_primitives(self):
        pending = list(PACKAGE.rglob("*.py"))
        pending.extend([ROOT / "research/__init__.py", ROOT / "data/__init__.py"])
        visited = set()
        while pending:
            path = pending.pop()
            if path in visited:
                continue
            visited.add(path)
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    self.assertEqual(node.level, 0, "relative edges need an explicit reviewed resolver")
                    names = [node.module]
                else:
                    continue
                for name in names:
                    if name == "AlgorithmImports" and path == PACKAGE / "lean/main.py":
                        continue  # isolated unexecuted SDK source, no core edge
                    if name == "__future__" or name.split(".")[0] in sys.stdlib_module_names:
                        continue
                    self.assertTrue(
                        name in NEUTRAL_MODULES or name.startswith("research.guidance_revision_drift."),
                        f"unapproved local/third-party dependency from {path.name}: {name}",
                    )
                    dependency = ROOT.joinpath(*name.split(".")).with_suffix(".py")
                    self.assertNotEqual(dependency, PACKAGE / "lean/main.py", "offline core must not load SDK")
                    self.assertTrue(dependency.is_file(), name)
                    pending.append(dependency)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    called = node.func.id if isinstance(node.func, ast.Name) else (
                        node.func.attr if isinstance(node.func, ast.Attribute) else None
                    )
                    self.assertNotIn(called, {"__import__", "import_module", "eval", "exec"})
        self.assertIn(ROOT / "data/hashing.py", visited)
        self.assertIn(ROOT / "data/financial_primitives.py", visited)

    def test_every_package_module_is_in_the_explicit_review_bundle_inventory(self):
        # GDR-CR47-001: a module missing from bundle._MODULES makes the full
        # review bundle refuse, which only the slower bundle, release and CLI
        # suites exercised. This focused boundary check catches it directly.
        from research.guidance_revision_drift import bundle
        from research.guidance_revision_drift.reporting import source_manifest
        self.assertEqual(set(source_manifest()), bundle._SOURCE_PATHS)

    def test_fresh_process_imports_no_execution_or_provider_package(self):
        code = """
import json, sys
import research.guidance_revision_drift.contracts
import research.guidance_revision_drift.formulas
import research.guidance_revision_drift.readiness
import research.guidance_revision_drift.coverage_preflight
import research.guidance_revision_drift.input_contracts
import research.guidance_revision_drift.guidance_inputs
import research.guidance_revision_drift.guidance_dataset
import research.guidance_revision_drift.historical_market
import research.guidance_revision_drift.firstrate
import research.guidance_revision_drift.input_preparation
import research.guidance_revision_drift.guidance_decoder
import research.guidance_revision_drift.research_reference
import research.guidance_revision_drift.order_planning
import research.guidance_revision_drift.pre_qc
import research.guidance_revision_drift.execution_contract
import research.guidance_revision_drift.multi_session
import research.guidance_revision_drift.__main__
import research.guidance_revision_drift.archive
import research.guidance_revision_drift.artifacts
import research.guidance_revision_drift.assessment
import research.guidance_revision_drift.comparison
import research.guidance_revision_drift.controls
import research.guidance_revision_drift.events
import research.guidance_revision_drift.fixtures
import research.guidance_revision_drift.qc_adapter
import research.guidance_revision_drift.qc_native_quotes
import research.guidance_revision_drift.qc_quote_parity
import research.guidance_revision_drift.reporting
import research.guidance_revision_drift.scenario
import research.guidance_revision_drift.simulation
import research.guidance_revision_drift.timing
import research.guidance_revision_drift.universe
import research.guidance_revision_drift.specification
import research.guidance_revision_drift.vendor_payloads
import research.guidance_revision_drift.lineage
import research.guidance_revision_drift.market_inputs
import research.guidance_revision_drift.corporate_actions
import research.guidance_revision_drift.persistence
import research.guidance_revision_drift.recovery
import research.guidance_revision_drift.lean_bridge
import research.guidance_revision_drift.integration
import research.guidance_revision_drift.release
import research.guidance_revision_drift.qc_project
import research.guidance_revision_drift.callback_plan
import research.guidance_revision_drift.paired_bridge
import research.guidance_revision_drift.evaluation
import research.guidance_revision_drift.completion_evidence
import research.guidance_revision_drift.native_bundle
import research.guidance_revision_drift.native_observation
import research.guidance_revision_drift.trace_transport
import research.guidance_revision_drift.readable_transport
import research.guidance_revision_drift.recovery_preparation
import research.guidance_revision_drift.cloud_inventory
import research.guidance_revision_drift.evaluation_cycle
blocked = {'assistant', 'risk', 'execution', 'ml', 'config', 'requests', 'httpx', 'alpaca', 'quantconnect'}
blocked.update({'AlgorithmImports', 'clr', 'QuantConnect'})
print(json.dumps(sorted(name for name in sys.modules if name.split('.')[0] in blocked)))
"""
        completed = subprocess.run(
            [sys.executable, "-B", "-c", code], cwd=ROOT,
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(completed.stdout), [])
        self.assertEqual(completed.stderr, "")

    def test_inspection_has_only_expected_read_only_file_access(self):
        allowed = {
            PACKAGE / "specs/gdr0a.draft.json",
            ROOT / "docs/Plan/GUIDANCE_REVISION_DRIFT_RESEARCH_PLAN_2026-10-06.md",
            ROOT / "output/pdf/GUIDANCE_REVISION_DRIFT_RESEARCH_PLAN_2026-10-06.pdf",
        }
        observed = []
        original_open = os.open

        def guarded_open(path, flags, *args, **kwargs):
            path = Path(path)
            self.assertEqual(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND), 0)
            self.assertIn(path.resolve(), allowed)
            observed.append(path.resolve())
            return original_open(path, flags, *args, **kwargs)

        with patch.object(os, "open", guarded_open), \
             patch("socket.create_connection", side_effect=AssertionError("network forbidden")), \
             patch("socket.socket.connect", side_effect=AssertionError("network forbidden")), \
             patch("os.getenv", side_effect=AssertionError("environment access forbidden")), \
             patch("subprocess.run", side_effect=AssertionError("process launch forbidden")), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["preflight"]), 2)
        self.assertEqual(set(observed), allowed)
        self.assertFalse(json.loads(output.getvalue())["ready_for_orders"])

    def test_proposal_has_no_access_to_four_lane_budget_or_protected_dates(self):
        body = load_candidate().to_dict()
        self.assertIsNone(body["unresolved"]["research_family_id"])
        self.assertIsNone(body["unresolved"]["family_allocation"])
        self.assertIsNone(body["unresolved"]["authorized_evidence_windows"])
        self.assertFalse(body["authority"]["inherit_sibling_permissions"])
        self.assertEqual(body["authority"]["research_looks"], 0)
        self.assertEqual(body["evidence"]["outcome_quarantine_from"], "2026-09-01")
        self.assertEqual(body["evidence"]["existing_shared_holdout_start"], "2027-09-01")
        self.assertEqual(body["evidence"]["existing_shared_holdout_end"], "2029-08-31")

    def test_source_byte_contract_has_lane_scoped_eol_rules(self):
        attributes = (PACKAGE / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("*.json -text", attributes)
        # Content-addressed ZIP bundles must survive every checkout byte-exact;
        # Git's binary heuristic is not the contract, the attribute is.
        self.assertIn("*.zip binary", attributes)
        attributes = (ROOT / "docs/Plan/.gitattributes").read_text(encoding="utf-8")
        self.assertIn("GUIDANCE_REVISION_DRIFT_RESEARCH_PLAN_2026-10-06.md text eol=lf", attributes)

    def test_active_document_references_agree_on_lane_and_draft_sources(self):
        record_path = "docs/Strategy Description/GUIDANCE_REVISION_DRIFT_IMPLEMENTATION_RECORD.md"
        record = (ROOT / record_path).read_text(encoding="utf-8")
        for path in (ROOT / "docs/ACTION_PLAN_2026-08-20.md", PACKAGE / "README.md"):
            text = path.read_text(encoding="utf-8")
            self.assertIn(record_path, text)
            self.assertIn("GDR-0A", text)
        self.assertIn("codex/strategy-guidance-revision-drift", record)
        # Review-state phrase: rotate it in the same commit as each new review
        # or counter-review section so the status block cannot go stale.
        header = record.split("## 1.", 1)[0]
        latest = max(int(number) for number in re.findall(r"^## (\d+)\.", record, re.MULTILINE))
        self.assertIn(f"Current scope/evidence are sections 17 through {latest}.", header)
        numbers = [int(number) for number in re.findall(r"^## (\d+)\.", record, re.MULTILINE)]
        self.assertEqual(numbers, sorted(set(numbers)))
        self.assertIn("Independent Claude review of `6375401b..8c602fd1` recorded in section 79", header)
        self.assertIn("Codex counter-review of section 79 completed in section 80", header)
        self.assertNotIn("Codex counter-review of section 79 pending", header)
        self.assertIn("Codex counter-review of section 65 completed in section 66", header)
        self.assertIn("record commit `6375401b` is accepted after documentation clarification", header)
        self.assertIn("Independent Claude review of `fc07b099..01b856be` recorded in section 65", header)
        self.assertIn("two P2 fixes (GDR-CR65-001 and -002) and regression pins; no strategy rule or engine change", header)
        self.assertNotIn("Codex counter-review of section 65 pending", header)
        self.assertIn("Guidance corpus/compiler and quote-rights audit recorded in section 64", header)
        self.assertIn("Structural exploratory pairs do not certify complete history or execution readiness", header)
        self.assertIn("Original guidance and SPY source reconciliation recorded in section 63", header)
        self.assertIn("exact six-decimal issuer gross-rate evidence in a separate private overlay", header)
        self.assertIn("The acquisition-affected pair remains unaccepted", header)
        self.assertIn("Vendor files and production input acceptance remain unchanged", header)
        self.assertIn("Authenticated EODHD historical field checks recorded in section 62", header)
        self.assertIn("output-custody wording is qualified in 66.3", header)
        self.assertIn("two SPY raw-cash conflicts are reconciled at the source-fact level in section 63", header)
        self.assertIn("The lane is not backtesting ready", header)
        self.assertIn("Provider-field follow-up recorded in section 61", header)
        self.assertIn("The prior token-free SPY authentication blocker is resolved only", header)
        self.assertIn("Public-demo AAPL payment dates and four exact raw-cash USB matches", header)
        self.assertIn("Owner-directed publication of sections 61/62 is recorded in 62.5; monitor stays PAUSED", header)
        self.assertIn("Section 60 was already published once as `3e144031`", header)
        self.assertIn("FirstRate raw adapter and conservative USB reconciliation recorded in section 60", header)
        self.assertIn("No QC navigation, query or launch; no purchases or strategy evaluation", header)
        self.assertIn("USB coverage and quality audit recorded in section 59", header)
        self.assertIn("The owner reports these FirstRate files were purchased under their licence", header)
        self.assertIn("Date-gated quality checks found daily data conflicts and action-field gaps", header)
        self.assertIn("No QC access, purchase, strategy evaluation or source-data repair occurred", header)
        self.assertIn("USB FirstRate structural audit recorded in section 58", header)
        self.assertIn("historical NBBO and issuer-guidance coverage are still not established", header)
        self.assertNotIn("No market-value/outcome rows, QC access, backtest or archive ingestion occurred", header)
        self.assertIn("Coverage/licensing follow-up recorded in section 57", header)
        self.assertIn("original receipt/version proof is required for PIT/confirmation claims", header)
        self.assertIn("The section-55/56 round was published once as `7d633144`", header)
        self.assertIn("Owner-authorized section-60 final matching-lane non-force push is finished; monitor stays PAUSED", header)
        self.assertIn("Claude follow-up corrections recorded in section 54", header)
        self.assertIn("Codex counter-review of sections 53 and 54 completed in section 55", header)
        self.assertNotIn("Codex counter-review of sections 53 and 54 pending", header)
        self.assertIn("The published `fc07b099` review is consumed once", header)
        self.assertIn("The invented SPY budget reconciliation is corrected in section 56 without", header)
        self.assertIn("changing strategy rules, orders, fills or cash", header)
        self.assertIn("released price-protection reserves are accounted for separately", header)
        self.assertIn("The section-55/56 source was independently reviewed in section 65", header)
        self.assertNotIn("The new section-55/56 source awaits independent Claude review", header)
        self.assertNotIn("Codex counter-review of section 53 pending", header)
        self.assertIn("The SYN native closure changes in `simulation.py` only (section 54);", header)
        self.assertIn("the retained `c589b3dd` custody and its recovery authorization are unchanged", header)
        self.assertIn("Section 53 was published as `37bce7f2`", header)
        self.assertIn("Independent Claude review of sections 50 through 52 recorded in", header)
        self.assertIn("Sections 51 and 52 are accepted in section 53 as offline software after correction", header)
        self.assertIn("Sections 50 through 52 were published together as `2d739339`", header)
        self.assertNotIn("Claude review of section 51 is deferred at the owner's direction", header)
        self.assertNotIn("This counter-review remains local-only; no push is requested", header)
        self.assertIn("Settlement and multi-session engineering recorded in section 52", header)
        self.assertIn("One unintended passive QC screenshot", header)
        self.assertIn("Offline input-to-intent engineering recorded in section 51", header)
        self.assertIn("This is not the final step before QC", header)
        self.assertIn("Codex counter-review of section 49 completed in section 50", header)
        self.assertIn("Claude's `23d06504` test hardening is accepted", header)
        self.assertIn("Claude's `d6036b7d` review is accepted", header)
        self.assertIn("The published `d6036b7d` review is consumed once", header)
        self.assertIn("The section-48 input-layer epoch is accepted in section 49", header)
        self.assertIn("Codex counter-review of section 47 skipped at the owner's direction", header)
        self.assertIn("Claude's `c6834173` is accepted after documentation correction", header)
        self.assertIn("The published `c6834173` review is consumed once", header)
        self.assertIn("Claude's `863a0dcd` is accepted after documentation correction", header)
        self.assertIn("Monitor remains PAUSED", header)
        self.assertIn("0 KB / 3 MB at 2026-10-21", header)
        self.assertIn("The section-46 coverage-source epoch is accepted in section 47", header)
        self.assertIn("Initial Safari attachment incidentally displayed its existing QC tab", header)
        self.assertNotIn("This review commit stays local", header)
        self.assertGreater(record.index("\n## 42."), record.index("\n## 41."))
        self.assertGreater(record.index("\n## 43."), record.index("\n## 42."))
        self.assertGreater(record.index("\n## 44."), record.index("\n## 43."))
        self.assertGreater(record.index("\n## 45."), record.index("\n## 44."))
        self.assertGreater(record.index("\n## 46."), record.index("\n## 45."))
        self.assertGreater(record.index("\n## 47."), record.index("\n## 46."))
        self.assertGreater(record.index("\n## 48."), record.index("\n## 47."))
        self.assertGreater(record.index("\n## 49."), record.index("\n## 48."))
        self.assertGreater(record.index("\n## 50."), record.index("\n## 49."))
        self.assertGreater(record.index("\n## 51."), record.index("\n## 50."))
        self.assertGreater(record.index("\n## 52."), record.index("\n## 51."))
        self.assertGreater(record.index("\n## 53."), record.index("\n## 52."))
        self.assertGreater(record.index("\n## 54."), record.index("\n## 53."))
        self.assertGreater(record.index("\n## 55."), record.index("\n## 54."))
        self.assertGreater(record.index("\n## 56."), record.index("\n## 55."))
        self.assertGreater(record.index("\n## 57."), record.index("\n## 56."))
        self.assertGreater(record.index("\n## 58."), record.index("\n## 57."))
        self.assertGreater(record.index("\n## 59."), record.index("\n## 58."))
        self.assertGreater(record.index("\n## 60."), record.index("\n## 59."))
        self.assertGreater(record.index("\n## 61."), record.index("\n## 60."))
        self.assertGreater(record.index("\n## 62."), record.index("\n## 61."))
        self.assertGreater(record.index("\n## 63."), record.index("\n## 62."))
        self.assertGreater(record.index("\n## 64."), record.index("\n## 63."))
        self.assertGreater(record.index("\n## 65."), record.index("\n## 64."))
        self.assertGreater(record.index("\n## 66."), record.index("\n## 65."))
        self.assertIn("research/__init__.py`, remains unobserved", header)
        self.assertIn("paused pending platform preflight", header)
        self.assertIn("GDR-RP33 is accepted in section 34", header)
        self.assertIn("attempt ceiling remains exhausted and no manual relaunch is authorized", header)
        self.assertIn("does not mark GDR-0 complete", record)
        # Shared handoff size belongs to the project-wide active-document
        # guard, not this lane's contract/source consistency check.
        candidate = load_candidate()
        self.assertIn(candidate.sha256, record)
        for document in candidate.to_dict()["source_documents"]:
            self.assertIn(document["path"], record)
            self.assertIn(document["sha256"], record)
        self.assertIn(
            "GUIDANCE_REVISION_DRIFT_RESEARCH_PLAN_2026-10-06.md",
            (ROOT / "docs/Plan/README.md").read_text(encoding="utf-8"),
        )


if __name__ == "__main__":
    unittest.main()
