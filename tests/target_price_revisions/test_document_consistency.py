"""Target-owned documentation guards for the Target-Price Revisions lane."""
from __future__ import annotations

import hashlib
import json
import re
from decimal import Decimal
import subprocess

import pytest
from pathlib import Path

from research.target_price_revisions import PRIMARY_CELL_ID, PRIMARY_LOOK_ID
from research.target_price_revisions.preregistration import (
    POLICY_CODE_REPO_PATHS,
    load_algorithm_candidate,
)


ROOT = Path(__file__).resolve().parents[2]
STRATEGY_DIR = ROOT / "docs" / "Strategy Description"
LANE_BRANCH = "codex/strategy-target-price-revisions"
BLUEPRINT = "TARGET_PRICE_REVISION_ETF_ALPHA_RESEARCH_QC_BLUEPRINT_V2_EN.pdf"
RECORD = "TARGET_PRICE_REVISION_IMPLEMENTATION_RECORD.md"
LANE_BRANCH_REF = "refs/heads/" + LANE_BRANCH
WORKTREE_RESOLUTION = "git worktree list"
SPEC_PATH = (
    ROOT / "research" / "target_price_revisions" / "specs"
    / "tpr_round0a.candidate.json"
)
BLUEPRINT_CONTENT_SHA256 = (
    "f6e98eef0dd5d54a0deb45718d64b00a8e9b0c3d211ffbe0edebdb4e80eec30b"
)
MALFORMED_SUBMITTED_SOURCE_PIN = (
    "53c549aef18aa1a63e6db8deb184bd654eb8ec637bb4ff3ae03f29abc4a2df0"
)
CANDIDATE_RELATIVE = Path(
    "research/target_price_revisions/specs/tpr_round0a.candidate.json"
)
EXPECTED_CANDIDATE_ID = "tpr-round0a-candidate-74b096af24c8d481"
EXPECTED_CANDIDATE_HASH = (
    "74b096af24c8d48196054f56deb562924380884c1b14b747ba432cc57658df2c"
)
EXPECTED_CANDIDATE_ARTIFACT_SHA256 = (
    "17a2a902060031ee9680c7d07f6102b0da47b0b593a2c89569d782023942650a"
)
# Convention, clarified TPR-CR6-002: each role's pointer names the other
# role's completed commits. A round cannot name its own final commit -- that
# hash does not exist until the commit is written -- so a Codex counter-review
# pins the exact Claude range it just reviewed.
LATEST_COUNTERREVIEWED_CLAUDE_BASE = (
    "5f98c3aa757f420efac13f682f4e210fa9688e5b"
)
LATEST_COUNTERREVIEWED_CLAUDE_HEAD = (
    "1981233424f25b48ebec2273fa4822c249e2a041"
)
LATEST_COUNTERREVIEWED_CLAUDE_RANGE = (
    f"{LATEST_COUNTERREVIEWED_CLAUDE_BASE}.."
    f"{LATEST_COUNTERREVIEWED_CLAUDE_HEAD}"
)
LATEST_COUNTERREVIEWED_CLAUDE_SHORT_RANGE = "5f98c3aa..19812334"
LATEST_CLAUDE_REVIEWED_CODEX_RANGE = (
    "25c1c378448bf41a60c31a81e11ca398354c36d0.."
    "5f98c3aa757f420efac13f682f4e210fa9688e5b"
)
LATEST_COUNTERREVIEWED_CLAUDE_COMMITS = (
    "26a4fc6fb85af492ef34a3f5a93b84b9f037a665",
    "34aa8eda2432d05a6a955fe3dbf4cf9a3fd98724",
    "1981233424f25b48ebec2273fa4822c249e2a041",
)
# A Claude round cannot pin its own head either, so it pins the Codex range
# it just reviewed and routes the counter-review that follows it.
LATEST_REVIEWED_CODEX_BASE = (
    "1981233424f25b48ebec2273fa4822c249e2a041"
)
LATEST_REVIEWED_CODEX_HEAD = (
    "49caa886a63c4a24b6be0a4d8dbd71d9d95e9ad3"
)
LATEST_REVIEWED_CODEX_RANGE = (
    f"{LATEST_REVIEWED_CODEX_BASE}.."
    f"{LATEST_REVIEWED_CODEX_HEAD}"
)
LATEST_REVIEWED_CODEX_SHORT_RANGE = "19812334..49caa886"
LATEST_REVIEWED_CODEX_COMMITS = (
    "7f55652403660b8fa8e8c5d57bd7b4669032a3c8",
    "49caa886a63c4a24b6be0a4d8dbd71d9d95e9ad3",
)
# The current Codex round received one exact Claude review commit followed by
# an owner-directed integration/main-merge series.  Do not infer a reviewer
# role from author metadata: section 40 records the two provenance classes and
# dispositions every commit in the cumulative Git range.
LATEST_COUNTERREVIEWED_RECEIVED_BASE = (
    "49caa886a63c4a24b6be0a4d8dbd71d9d95e9ad3"
)
LATEST_COUNTERREVIEWED_RECEIVED_HEAD = (
    "d54ce1b2c6816532ef82906c49998a93574172fc"
)
LATEST_COUNTERREVIEWED_RECEIVED_RANGE = (
    f"{LATEST_COUNTERREVIEWED_RECEIVED_BASE}.."
    f"{LATEST_COUNTERREVIEWED_RECEIVED_HEAD}"
)
LATEST_COUNTERREVIEWED_RECEIVED_SHORT_RANGE = "49caa886..d54ce1b2"
LATEST_CLAUDE_CORRECTION_COMMIT = (
    "dff9b11238f35c5c411669197bc078936fbf9c9a"
)
CURRENT_MAIN_SYNC_LANE_HEAD = (
    "e74da9ef34fac111cef838dbbe9814030daf3cf4"
)
CURRENT_MAIN_SYNC_MAIN_HEAD = (
    "9e834713cd8be0f184af730118199b2cab90336a"
)
CURRENT_MAIN_SYNC_MERGE_BASE = (
    "df388ce64cd705f2ed26fab3442a0229f52a447b"
)
CURRENT_MAIN_SYNC_MERGE_COMMIT = (
    "6590d890509f75d8b7b87fa9b665b48fa1dbd0aa"
)
CURRENT_MAIN_IMPORTED_CLOSURE_COMMITS = (
    "e53ba26bec6f12861edeaff4383dce4db2ccd37e",
    "37dc424fee28fd71fbd23951e267c6997088a889",
    "3aedfffc05a3108f554555d3d22d7b58d8299175",
    "89f385cd442ea16f39ae7599c738797c64a2fba1",
    "64edf355cc5afce4df770100ef2772d024dc3649",
    "c83218c7583c9cbfc7840f02324a431ab00a33ad",
    "6baa13d2acbeac48e9dec3f81acbdeb1cae8c370",
    "b3b202d2a8bf0ecc8a3613dcbfdb3690483ad767",
    "2c392cd30ce4979d4f36d0b6e1b8b7323f8bc6ef",
    "726c4dcf85fd71e0e175e5e01be5f614c76dab66",
    "66f0fef4ac66f7d8f8805fa02ec0b918fbb10463",
    "143b18859c923d183e657531d17d88833c995006",
    "35c467e53a788d7a6416ee22c1d2ad53901cd2b1",
    "0ebce0132b4cc60e518dff089ab982be74f14e89",
    "d774195d4c62fc93c81e02b3887cd58bfa918629",
    "9047375ece396ce39c48dec088e233313446daa3",
    "22a889d03879b74c09bbccc80c6d4ef07a061bcf",
)
LATEST_RECEIVED_FIRST_PARENT_COMMITS = (
    "dff9b11238f35c5c411669197bc078936fbf9c9a",
    "e0270c8bbf425f85af43b13eda6cb6bb59b252f4",
    "09c296ee14c3beb6f81d4f887040a4814e1dab3c",
    "1e3757c241948609edf598388dd64e711d925810",
    "38ca96fefb38cc0fa859e51adb6d5914bd8ac5ee",
    "636b8dd0467f7f068f0d4dd1546462e4afe18b5d",
    "06f61dfa908f6bf43acfe0475f373fa548d63075",
    "55df4ebdb14b824e005e32706a09a3ef3fd4f8ac",
    "16b3435bcf83a76ebee04679c4c266b6f2daeab4",
    "522da19881f03c1c80c216b1618ab2005612a5db",
    "47103e4a3299d0707725d75729fcd8da35e23831",
    "c71dcd9b3c2eea26deb11c3ee0d3eaa2189705f1",
    "ce5d355f9ce23b005f6a021e6330f346986ce31f",
    "e989872988a943b476502bd5573abbc0e0406122",
    "4e4840df4bb323a3a4dbe9854d5909996f754771",
    "2f4e087cd29d635bbc2dad215dac05c4a0f490ca",
    "c78f3451c569970b554a948606bfce063ee71ac0",
    "f6ed271b0b67af1161f3cd2823dde53413e4cbb7",
    "6a673d0ab226e29d3ed1911aa38644599591557d",
    "903a857455c4525097b60aa18d06c8e9ef8d2111",
    "f67c633208d238b960919024ae910385065c3def",
    "7e1f18b61b91774caf4b7bcf55df0f2d33495da3",
    "15bedb56ad7238d70a2cbea78b8e30ba37b2aea0",
    "9ee3b3ed8a62b4533b44c038dbcdac16c3d899e0",
    "d54ce1b2c6816532ef82906c49998a93574172fc",
)
# The one commit section 40 rejects; every other first-parent row is accepted,
# accepted after correction, or accepted after qualification.
LATEST_RECEIVED_REJECTED_COMMIT = "903a857455c4525097b60aa18d06c8e9ef8d2111"
# Claude's 2026-10-02 review (section 42) covers the cumulative Codex range
# that followed the mixed-role interval: the counter-review, its validation
# record, the main merge, and the two synchronization-record commits.
CURRENT_CLAUDE_REVIEWED_CODEX_BASE = (
    "d54ce1b2c6816532ef82906c49998a93574172fc"
)
CURRENT_CLAUDE_REVIEWED_CODEX_HEAD = (
    "ea97bd4fc03779b7947cf35cd8e4432b0b9fa516"
)
CURRENT_CLAUDE_REVIEWED_CODEX_RANGE = (
    f"{CURRENT_CLAUDE_REVIEWED_CODEX_BASE}.."
    f"{CURRENT_CLAUDE_REVIEWED_CODEX_HEAD}"
)
CURRENT_CLAUDE_REVIEWED_CODEX_SHORT_RANGE = "d54ce1b2..ea97bd4f"
CURRENT_COUNTERREVIEWED_CLAUDE_BASE = "ea97bd4fc03779b7947cf35cd8e4432b0b9fa516"
CURRENT_COUNTERREVIEWED_CLAUDE_HEAD = "3de5bbef3a25d8a37647869ad840808543927a82"
CURRENT_COUNTERREVIEWED_CLAUDE_RANGE = (
    f"{CURRENT_COUNTERREVIEWED_CLAUDE_BASE}..{CURRENT_COUNTERREVIEWED_CLAUDE_HEAD}"
)
CURRENT_COUNTERREVIEWED_CLAUDE_SHORT_RANGE = "ea97bd4f..3de5bbef"
CURRENT_COUNTERREVIEWED_CLAUDE_COMMITS = (
    "174a546c2d3ea6c8d9f41a38f42ecf2a197f6437",
    "299492af461d4f611bb4a32f899b6d5f94de92ed",
    "3de5bbef3a25d8a37647869ad840808543927a82",
)
# Claude's second 2026-10-02 review (section 45) covers the counter-review
# snapshot and the owner-scoped shared remediation that followed it.
SECTION45_REVIEWED_CODEX_BASE = "3de5bbef3a25d8a37647869ad840808543927a82"
SECTION45_REVIEWED_CODEX_HEAD = "9958a459f5cd56c29cb9a0de13d38737e2c3412d"
SECTION45_REVIEWED_CODEX_RANGE = (
    f"{SECTION45_REVIEWED_CODEX_BASE}..{SECTION45_REVIEWED_CODEX_HEAD}"
)
SECTION45_REVIEWED_CODEX_SHORT_RANGE = "3de5bbef..9958a459"
SECTION45_REVIEWED_CODEX_COMMITS = (
    "b639ea46c8d184eb7971de67dcdc091659ad4d65",
    "37598fa5b686a14e906c92dcea4c17b9d9b933b7",
    "a8e4afefe3232f6515c17e9dbde1ae9781fe0776",
    "9958a459f5cd56c29cb9a0de13d38737e2c3412d",
)
SECTION45_OWNER_INPUT_IDS = tuple(f"TPR-OWN-{index}" for index in range(1, 6))
# The Codex range this Claude round (section 48) reviewed.
SECTION48_CODEX_BASE = "c0bfb21393180d44c16c10be1e667ea741098531"
SECTION48_CODEX_HEAD = "c5c060e6712afa75c0eeb05482ef469322d311cf"
SECTION48_CODEX_RANGE = f"{SECTION48_CODEX_BASE}..{SECTION48_CODEX_HEAD}"
SECTION48_CODEX_SHORT_RANGE = "c0bfb213..c5c060e6"
SECTION48_CODEX_COMMITS = (
    "cf11788f39a2148d7bc3b801e88807bd2caca5ea",
    "8dcfb71851ff22db6f0727395e18292c19f080ef",
    "c5c060e6712afa75c0eeb05482ef469322d311cf",
)
SECTION49_CLAUDE_BASE = "c5c060e6712afa75c0eeb05482ef469322d311cf"
SECTION49_CLAUDE_HEAD = "c15dfee552eafb5489bdc545d0150b85ca96ef52"
SECTION49_CLAUDE_RANGE = f"{SECTION49_CLAUDE_BASE}..{SECTION49_CLAUDE_HEAD}"
SECTION49_CLAUDE_SHORT_RANGE = "c5c060e6..c15dfee5"
SECTION49_CLAUDE_COMMITS = (
    "ff05d6b2fdf7fc56bd7164de5192ad72ec3581db",
    "c15dfee552eafb5489bdc545d0150b85ca96ef52",
)
# Claude's 2026-10-05 review (section 51) of the Codex counter-review and the
# fixture-only TPR-D1 candidate.
SECTION51_CODEX_BASE = "c15dfee552eafb5489bdc545d0150b85ca96ef52"
SECTION51_CODEX_HEAD = "01e703906df838fd9cbb91a2d1fd03ce7d18f288"
SECTION51_CODEX_RANGE = f"{SECTION51_CODEX_BASE}..{SECTION51_CODEX_HEAD}"
SECTION51_CODEX_SHORT_RANGE = "c15dfee5..01e70390"
SECTION51_CODEX_COMMITS = (
    "1e6365917c292c2e1ada5b1f837ed8d069cc697d",
    "7baddbbc303e76ef91850b3e4a53cfe4030f4fea",
    "01e703906df838fd9cbb91a2d1fd03ce7d18f288",
)
SECTION51_CODEX_DISPOSITIONS = (
    "accepted", "accepted after correction", "accepted after correction",
)
SECTION52_CLAUDE_BASE = "01e703906df838fd9cbb91a2d1fd03ce7d18f288"
SECTION52_CLAUDE_HEAD = "67aade0e47d6f4d6c6290018bbe7b52831a465c7"
SECTION52_CLAUDE_RANGE = f"{SECTION52_CLAUDE_BASE}..{SECTION52_CLAUDE_HEAD}"
SECTION52_CLAUDE_SHORT_RANGE = "01e70390..67aade0e"
SECTION52_CLAUDE_COMMITS = (
    "3e2be6bcaf06ff4b1f806a04d61bf8895e83ce38",
    "40f849b2d1a956ea3abf6a2c60f453f3b703f302",
    "67aade0e47d6f4d6c6290018bbe7b52831a465c7",
)
SECTION52_OWNER_REVIEW_SCOPE = (
    "Claude reviewed, start the counterreview before moving to the next milestone"
)
SECTION52_OWNER_HANDOFF_SCOPE = (
    "when you are done. push. then arm a monitor for Claude's subsequent review"
)
SECTION52_SCOPE_BOUNDARIES = {
    "Counter-review": "Every incoming Claude commit and cumulative tree",
    "Next milestone": "Not authorized",
    "Data inputs": "Synthetic fixtures and committed D0 aggregate report only",
    "Additional data access": "Forbidden",
    "Trust provisioning": "Forbidden",
    "Outcome/QC/trading": "Forbidden",
    "Publication": "One matching-lane non-force push",
    "Monitor": "One completed Claude review of this published counter-review",
}
# Claude's 2026-10-06 review (section 53) of the section-52 counter-review.
SECTION53_CODEX_BASE = "67aade0e47d6f4d6c6290018bbe7b52831a465c7"
SECTION53_CODEX_HEAD = "38f52a95b64fc765ca1075863b8986774b9eb705"
SECTION53_CODEX_RANGE = f"{SECTION53_CODEX_BASE}..{SECTION53_CODEX_HEAD}"
SECTION53_CODEX_SHORT_RANGE = "67aade0e..38f52a95"
SECTION53_CODEX_COMMITS = (
    "9bb1e775321fa014341209a8c20fa240e4a243df",
    "38f52a95b64fc765ca1075863b8986774b9eb705",
)
SECTION54_CLAUDE_BASE = "38f52a95b64fc765ca1075863b8986774b9eb705"
SECTION54_CLAUDE_HEAD = "d4fac0fbef680cc49dcd548bf1e2f26f357b40ed"
SECTION54_CLAUDE_RANGE = f"{SECTION54_CLAUDE_BASE}..{SECTION54_CLAUDE_HEAD}"
SECTION54_CLAUDE_SHORT_RANGE = "38f52a95..d4fac0fb"
SECTION54_CLAUDE_COMMITS = ("d4fac0fbef680cc49dcd548bf1e2f26f357b40ed",)
SECTION54_SCOPE_BOUNDARIES = {
    "Counter-review": "Every incoming Claude commit and cumulative tree",
    "Next milestone": "Not authorized",
    "Data inputs": "Synthetic fixtures and committed D0 aggregate report only",
    "Additional data access": "Forbidden",
    "Trust provisioning": "Forbidden",
    "Outcome/QC/trading": "Forbidden",
    "Publication": "One matching-lane non-force push",
    "Monitor": "Paused; do not rearm",
}
# Claude's 2026-10-06 review (section 55) of the section-54 counter-review.
SECTION55_CODEX_BASE = "d4fac0fbef680cc49dcd548bf1e2f26f357b40ed"
SECTION55_CODEX_HEAD = "fa2838de5acfa66d37f65305c88ed35534f4f572"
SECTION55_CODEX_RANGE = f"{SECTION55_CODEX_BASE}..{SECTION55_CODEX_HEAD}"
SECTION55_CODEX_SHORT_RANGE = "d4fac0fb..fa2838de"
SECTION55_CODEX_COMMITS = (
    "f5b54bb6be4fbcdea79ce60fdb4ac0b289f804ff",
    "fa2838de5acfa66d37f65305c88ed35534f4f572",
)
SECTION56_CLAUDE_BASE = "fa2838de5acfa66d37f65305c88ed35534f4f572"
SECTION56_CLAUDE_HEAD = "b78c51385a321b80404e484b3b161d8516f07138"
SECTION56_CLAUDE_RANGE = f"{SECTION56_CLAUDE_BASE}..{SECTION56_CLAUDE_HEAD}"
SECTION56_CLAUDE_SHORT_RANGE = "fa2838de..b78c5138"
SECTION56_CLAUDE_COMMITS = ("b78c51385a321b80404e484b3b161d8516f07138",)
SECTION66_CODEX_BASE = "b78c51385a321b80404e484b3b161d8516f07138"
SECTION66_CODEX_HEAD = "002a5cc648a0c10a369ba79a42728aa75c7051d3"
SECTION66_CODEX_RANGE = f"{SECTION66_CODEX_BASE}..{SECTION66_CODEX_HEAD}"
SECTION66_CODEX_SHORT_RANGE = "b78c5138..002a5cc6"
SECTION66_CODEX_COMMITS = (
    "896c66727de488f28779d76842c04d81a64a815f",
    "f0bd94934063d09ab18c1ea88b02f915b2bdb4dd",
    "56e056c758a5825beaa5b913a5e7b4bdfd7178e3",
    "683bdc4a21c4374d0091d5958d8ddb98b9f00d3a",
    "3e02974e30effade24bae9095235e106863c6bb9",
    "9cc45dd5ca2a4de68d441e0c9871c4d016468889",
    "7aec62f5a9eca921531f677ab6b06ca5fcb95db8",
    "82461d40aae88fba4f928a94552245c4b9000fed",
    "9ebed06ba32feef8a91fbed581b63709f1e38cbe",
    "95767305d0a5b4b69aa10edbf62754b8a2a84616",
    "3df960bf5895a263ab970d7ac849a7404b3e641e",
    "331cfbb4183e56318a5c1e2b72f1f226c2ae4068",
    "30341bbb853ab82d03f088d0273e412424910265",
    "3e3183ffd32b48a396ef7b63079f37bf1bd89a97",
    "002a5cc648a0c10a369ba79a42728aa75c7051d3",
)
SECTION66_DISPOSITIONS = tuple(
    "accepted after correction" if commit in SECTION66_CODEX_COMMITS[10:13:2] else "accepted"
    for commit in SECTION66_CODEX_COMMITS
)
SECTION67_CLAUDE_BASE = "002a5cc648a0c10a369ba79a42728aa75c7051d3"
SECTION67_CLAUDE_HEAD = "530e95a554a9d06e954cf86df44d3a591d6d4996"
SECTION67_CLAUDE_RANGE = f"{SECTION67_CLAUDE_BASE}..{SECTION67_CLAUDE_HEAD}"
SECTION67_CLAUDE_SHORT_RANGE = "002a5cc6..530e95a5"
SECTION67_CLAUDE_COMMITS = (
    "e5bbdf3f997e41c4637e6abc3ad34d86651355f4",
    "5af0897f6cbfd158e32b836a42dba1f34e60bb48",
    "530e95a554a9d06e954cf86df44d3a591d6d4996",
)
SECTION69_CODEX_BASE = "530e95a554a9d06e954cf86df44d3a591d6d4996"
SECTION69_CODEX_HEAD = "505f7a3da265214cc3c0b7e6c2238cbd1c9c1d78"
SECTION69_CODEX_RANGE = f"{SECTION69_CODEX_BASE}..{SECTION69_CODEX_HEAD}"
SECTION69_CODEX_SHORT_RANGE = "530e95a5..505f7a3d"
SECTION69_CODEX_COMMITS = ("505f7a3da265214cc3c0b7e6c2238cbd1c9c1d78",)
SECTION70_CLAUDE_RANGE = "505f7a3da265214cc3c0b7e6c2238cbd1c9c1d78..32016848bc9ce4dfab3f52ddb5bb34e105e445dc"
SECTION70_CLAUDE_SHORT_RANGE = "505f7a3d..32016848"
SECTION70_CLAUDE_COMMITS = (
    "6c8ebdef04b9fa276c9e645d6c14028e8fea8eba",
    "30ad18a5b620d74acad5e623affa608d415761f0",
    "597a3902c58275625af51acc86e52a2c0b96c86d",
    "32016848bc9ce4dfab3f52ddb5bb34e105e445dc",
)
SECTION73_CODEX_BASE = "32016848bc9ce4dfab3f52ddb5bb34e105e445dc"
SECTION73_CODEX_HEAD = "77b156ecf4d71df1f69678fcfe7a275c59cb4f28"
SECTION73_CODEX_RANGE = f"{SECTION73_CODEX_BASE}..{SECTION73_CODEX_HEAD}"
SECTION73_CODEX_SHORT_RANGE = "32016848..77b156ec"
SECTION73_CODEX_COMMITS = (
    "3dbcceafd78536708f7f18013f1381d8ebd64f64",
    "db5c9017b219deffb22c5f0d8005bffe1101dd88",
    "017cb0108094bd42ecdeed9f9d9980ef7a39652f",
    "f10a3e3f07287969e72c09d51a340ff2b0f2cf25",
    "fa78dacddb0061c305f040fb66487c72c432f3a0",
    "82012b68164c33092fd17c690199e9b3035a6f21",
    "c0197ef6a2811d897560174353fae48ae3a8ad65",
    "c0b48fe1783c2393fe40ea4f245a26d1558e0e26",
    "48a1422ae4a5c2c78c817fc8ca08d067fcdf818a",
    "60ed255c1f341b5e0cce3df4d1be37e1bdb4dd07",
    "77b156ecf4d71df1f69678fcfe7a275c59cb4f28",
)
SECTION73_DISPOSITIONS = tuple(
    "accepted after correction" if index in (0, 5) else "accepted"
    for index in range(len(SECTION73_CODEX_COMMITS))
)
SECTION74_CLAUDE_BASE = "77b156ecf4d71df1f69678fcfe7a275c59cb4f28"
SECTION74_CLAUDE_HEAD = "9a2753867cda373db634a35ad051b5c9386cc3c4"
SECTION74_CLAUDE_RANGE = f"{SECTION74_CLAUDE_BASE}..{SECTION74_CLAUDE_HEAD}"
SECTION74_CLAUDE_SHORT_RANGE = "77b156ec..9a275386"
SECTION74_CLAUDE_COMMITS = (
    "1cab57bb4ecf0bcf5bd508edee90e5d21df7c2fc",
    "d99b4ffbe0f5cd9743f947e44bfa059039ac6c5b",
    SECTION74_CLAUDE_HEAD,
)
SECTION77_CODEX_BASE = "9a2753867cda373db634a35ad051b5c9386cc3c4"
SECTION77_CODEX_HEAD = "ad5af50612b80afb5e20e928f0b44adbbecc117f"
SECTION77_CODEX_RANGE = f"{SECTION77_CODEX_BASE}..{SECTION77_CODEX_HEAD}"
SECTION77_CODEX_SHORT_RANGE = "9a275386..ad5af506"
SECTION77_CODEX_COMMITS = (
    "5cd1a7bed6e27c121cbdf0c60d4e61a44536018a",
    "e6619ea9bfaa0236b6abfada9a2800d8b0796ef0",
    "aab3a91f2d9ecadb01b949a17a83d2f7f96f249b",
    "f99b4920e13fd1e4f5d70f9ce9ce93842f67c1ae",
    "43910cebf90a40b7217bdb30b432c0ccde903904",
    "05a55efdf6f3792da6ce8e47e0fe1f5d059c43c4",
    "01f0bb13f78a64e55abc56f54d25f26991939bdc",
    "02b26bbc378a57ab281e45565c44806fd46a6e3a",
    "3ddc30edc1941528a399b9d736e6bc2efb282f49",
    "75cf9c07472dc6851bdd411aacb35c84261a394c",
    "c524083248209dd5b2860721603a28887cbe216c",
    "61a4e5a98c50051c8c2c161644c111c4dffa497c",
    "d4263c039b1f389fa08979380eb5e8f695513923",
    "911511ba6007b3c6737717dbe7a877107d5d35f5",
    "46845591ef3d932b94d02ae097965ff06e24389a",
    "d37e6c34489b910c91d2bf35b8f43c6ec1194bdd",
    "4a4d7fe3c280b39e5b6657ec267b4635327a2fb2",
    "08e3fe79d2bce538692f51cf0903bdcab18cd354",
    "5354fdffff79f673f48b47c401e027a8819053ad",
    "f00a69172ffe153a0f7b9e50d8f854d835998dcf",
    "c45f7ffc0cc0d4c3f25384d590b6f97450e73381",
    "b1693bb6d2c46970a1b5d75289578c05b0e167ef",
    "c520e8c30aaa5357d83bf3082a41f260449fb6d7",
    "ad5af50612b80afb5e20e928f0b44adbbecc117f",
)
SECTION77_DISPOSITIONS = tuple(
    "accepted after correction" if commit.startswith("aab3a91f") else "accepted"
    for commit in SECTION77_CODEX_COMMITS
)
SECTION78_CLAUDE_BASE = "ad5af50612b80afb5e20e928f0b44adbbecc117f"
SECTION78_CLAUDE_HEAD = "9e5ed66e822f9119feb0db22866a1770fae7f606"
SECTION78_CLAUDE_RANGE = f"{SECTION78_CLAUDE_BASE}..{SECTION78_CLAUDE_HEAD}"
SECTION78_CLAUDE_SHORT_RANGE = "ad5af506..9e5ed66e"
SECTION78_CLAUDE_COMMITS = (
    "1434d0ddd96a5c41cecd1fb9827a0427c4c9c3de",
    "a0e0a794f96099e42dc57b95933e8499ecae9976",
    SECTION78_CLAUDE_HEAD,
)
SECTION78_DISPOSITIONS = (
    "accepted after correction", "accepted after correction", "accepted",
)
SECTION78_SCOPE_BOUNDARIES = {
    "Frozen arms": "ON0/OFF3; no reset or new candidate",
    "New QC launches": "0",
    "New research looks": "0",
    "Accepted paired performance": "none",
    "Monitor": "PAUSED; no automatic rearm",
    "Canonical admission and trading": "not authorized",
}
SECTION79_CODEX_BASE = "9e5ed66e822f9119feb0db22866a1770fae7f606"
SECTION79_CODEX_HEAD = "f998144df14c6a669628a128142f6424402067c1"
SECTION79_CODEX_RANGE = f"{SECTION79_CODEX_BASE}..{SECTION79_CODEX_HEAD}"
SECTION79_CODEX_SHORT_RANGE = "9e5ed66e..f998144d"
SECTION79_CODEX_COMMITS = (
    "b7e3903e54c3e1b3028a8ae14b8ff5b08301a904",
    SECTION79_CODEX_HEAD,
)
SECTION79_DISPOSITIONS = ("accepted after correction", "accepted")
SECTION80_CLAUDE_BASE = SECTION79_CODEX_HEAD
SECTION80_CLAUDE_HEAD = "2726b5ba87b4eab9282682d41b252c7ad1db91c2"
SECTION80_CLAUDE_RANGE = f"{SECTION80_CLAUDE_BASE}..{SECTION80_CLAUDE_HEAD}"
SECTION80_CLAUDE_SHORT_RANGE = "f998144d..2726b5ba"
SECTION80_CLAUDE_COMMITS = (
    "bbbf57d1f72864e340d70d58c19976b4beabedd4",
    "535e8b54554e82ece52ef55cbae82ef9e220b7de",
    SECTION80_CLAUDE_HEAD,
)
SECTION80_DISPOSITIONS = ("accepted", "accepted after correction", "accepted")
SECTION81_CODEX_BASE = SECTION80_CLAUDE_HEAD
SECTION81_CODEX_HEAD = "61a81d9a6a93c1a548a903414f767178b9b1ac65"
SECTION81_CODEX_RANGE = f"{SECTION81_CODEX_BASE}..{SECTION81_CODEX_HEAD}"
SECTION81_CODEX_SHORT_RANGE = "2726b5ba..61a81d9a"
SECTION81_CODEX_COMMITS = (
    "591c3407cf48ad9de469482908f4ad8b93521dcb",
    SECTION81_CODEX_HEAD,
)
SECTION81_DISPOSITIONS = ("accepted", "accepted after correction")
SECTION81_OWNER_PRECONDITION = (
    "A fresh diagnosis-only Mia scope still waits on the owner unlocking the Mac "
    "and reopening authenticated built-in Mia for OFF37650980"
)
SECTION82_CLAUDE_BASE = SECTION81_CODEX_HEAD
SECTION82_CLAUDE_HEAD = "ed558300d00a569be3ecc79195a610d6e9e6059f"
SECTION82_CLAUDE_RANGE = f"{SECTION82_CLAUDE_BASE}..{SECTION82_CLAUDE_HEAD}"
SECTION82_CLAUDE_SHORT_RANGE = "61a81d9a..ed558300"
SECTION82_NEXT_ROLE = "Claude next reviews section 82 and this Codex round independently"
SECTION85_BASE = "2726b5ba87b4eab9282682d41b252c7ad1db91c2"
SECTION85_HEAD = "62d4fc32da3d8b0360e96cf70f53a3bcba2d910b"
SECTION85_RANGE = f"{SECTION85_BASE}..{SECTION85_HEAD}"
SECTION85_SHORT_RANGE = "2726b5ba..62d4fc32"
SECTION85_COMMITS = (
    "591c3407cf48ad9de469482908f4ad8b93521dcb",
    "61a81d9a6a93c1a548a903414f767178b9b1ac65",
    "b28d07f6139dc0460e927b152fb4a87f6f2915e9",
    "0455fc2534f5951bc3d0eca35dc581cef9cca5f4",
    "fcf5b792cc7daf30aec58681159eec84fe7cb852",
    "e6bf9b0972a73d715e3094ca6c7cdb071e70ed0f",
    "70cef49e7394f4d1be0e72471d035d07c3a5c3ca",
    "ed558300d00a569be3ecc79195a610d6e9e6059f",
    "420e354ba90f871fd0133fe8f2bfb5e5137b19eb",
    "8db2aaa6f0858696442c7f9db97ac2e740f9752b",
    "49a7e8afb88ebcdb9baee3826baa07e11c189e60",
    "62d4fc32da3d8b0360e96cf70f53a3bcba2d910b",
)
SECTION85_DISPOSITIONS = (
    "accepted",
    "accepted after correction",
    "accepted",
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted",
    "noted",
    "accepted",
    "accepted",
    "noted",
    "noted",
)
SECTION85_NEXT_ROLE = "Codex next counter-reviews section 85 and this round's Claude commits"
SECTION86_BASE = "8db2aaa6f0858696442c7f9db97ac2e740f9752b"
SECTION86_HEAD = "30e5ae34984b898addfea01e681a36ce340452e6"
SECTION86_RANGE = f"{SECTION86_BASE}..{SECTION86_HEAD}"
SECTION86_SHORT_RANGE = "8db2aaa6..30e5ae34"
SECTION86_NEXT_ROLE = "Claude next reviews the complete counter-review and owner-Mia reconciliation round"
SECTION91_BASE = "30e5ae34984b898addfea01e681a36ce340452e6"
SECTION91_HEAD = "1bc751f878c083836dd9bd967231144fb52acd87"
SECTION91_RANGE = f"{SECTION91_BASE}..{SECTION91_HEAD}"
SECTION91_SHORT_RANGE = "30e5ae34..1bc751f8"
SECTION91_COMMITS = (
    "e8be333327c04261de1c179bbe705e6d359ed92f",
    "b8d1b0a9df28e001ed9f828d53b7e4ac61d421e9",
    "7d22451463a307866e751a33e8de79390df50f90",
    "5abafcae2e24b2a14d79a53d724e81426a529483",
    "98695a75db5d6c326b59f505fe7deb10b3ded8e2",
    "492c96298e5930d6606dd533ebf9a986c84c814e",
    "f57294780ae6a9b4a6039d1995a0ee62a34523b6",
    "49c90ebd6c98a12dc3503af01cdb96b71506099b",
    "0d57de8b80b93b2f064ca4893a369f8a105473e2",
    "01991d2a4bd61a8df5db850faf685d67df495fbf",
    "db6046120536fd2db5f3554dbd1f1ffc9b319f02",
    "3d68b1b4bb89564dbbe6c21bd5b141f7c9d68f65",
    "189e388b5f37eaf2adbe43a0fd2d543c4f18b755",
    "1d1e9635b7f2341e23f9dcc23595a613efe52857",
    "8fa322b862537efa6e9617b9964e9d9041343845",
    "3da96e618a651f5334e702919d16f56554fd1b85",
    "a7b4178214b8015945013614b9785f64f0fcdc0a",
    "2de2668c35c5b6fc75604e5f06c5795421dffb94",
    "fbb6a64539ae370d40b5f37b393ceb788c40ef2c",
    "f47a5d11e87c3bbba3ec64b25a7666fada75f51c",
    "7f1f03615fdbcbf154476538767cb2aeec96ae4d",
    "fa21a9cf6dd8cb8f08364cc0afeacf2692aa2a28",
    "a09795e172e863b8c1ef8ae290ecb5c009a26db8",
    "3dfa7d1ef070e58ebdbd54860a614a8c5b821d81",
    "066463fa5ff678c4336e582d9f08e8a248eba1d1",
    "3f305f1e07f550bce48805c0a5400c76d45e1f82",
    "a4f9e3e2eb45d7403bd6f0366ce931e75d0b9317",
    "e75e4542a47d35f94d95af0198629845122b3759",
    "4a27440baffb7c393c23aa9a6f5d1ed979f416e0",
    "b3a4ed74116b6225c2bf9e3b5ce1e18fe1305496",
    "1bc751f878c083836dd9bd967231144fb52acd87",
)
SECTION91_DISPOSITIONS = (
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted after correction",
    "accepted",
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted",
    "accepted after correction",
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted",
)
SECTION91_NEXT_ROLE = "Codex next counter-reviews section 91 and this round's Claude commits"
SECTION92_RANGE = "1bc751f878c083836dd9bd967231144fb52acd87..557b2250aa82f330a995362ebd75c4f30ab03a34"
SECTION92_SHORT_RANGE = "1bc751f8..557b2250"
SECTION92_NEXT_ROLE = "Claude next reviews this counter-review snapshot"
# The owner skips that next checkpoint for ONE bounded continuation, not
# historical review or future independent review. Keep section92's constants
# immutable for its own disposition/scope guards below.
SECTION93_BASE = "2a46f41aa780237d8d13785c28cdd0ab28d356b3"
SECTION93_LAST_REVIEWED_RANGE = SECTION92_RANGE
SECTION93_LAST_REVIEWED_SHORT_RANGE = SECTION92_SHORT_RANGE
SECTION93_NEXT_ROLE = "Claude next reviews this owner-skipped OFF verification and Mia-source recovery round"
SECTION94_BASE = "557b2250aa82f330a995362ebd75c4f30ab03a34"
SECTION94_HEAD = "510292a54a4878d0c3e51f0bfb9f49de4f07632d"
SECTION94_RANGE = f"{SECTION94_BASE}..{SECTION94_HEAD}"
SECTION94_SHORT_RANGE = "557b2250..510292a5"
SECTION94_COMMITS = (
    "498e437d8da3688b05b7c36cc12125f90ba95fb2",
    "2a46f41aa780237d8d13785c28cdd0ab28d356b3",
    "5aafea1ec375ce09495a5be7493a56cf47bff23d",
    "7c04c53d64707b5ee3f652727753b80a2bc519c7",
    "d59e508f7bb779c5dc6a25348d1c9bdfe0bc154e",
    "70c221e34c041f033d201cbfbc3aff4c7391b684",
    "8dffc99044e0a26e288acb90af448888e6c40a12",
    "70fb45065e6916b09e60dcd04e2265ab9c2ff3cf",
    "fe310de73fb0ab72876131da5a3b7380ac15a783",
    "5763c969b4ece20b4796389ae5baf0658fe510cd",
    "c82802ff41b01e29e92fb430f5d84729029b9b7a",
    "2fd7e13a207fde0fb40355587f5d617d5108d4f3",
    "b23601625c5bbadcdeeb4c8e25c2146e0e38eee2",
    "ceaa1f3af8252f5c0db7f19185202ab87efe090a",
    "9bacf2d09fcbbf709197e1ed0f5dda6ee1b386b7",
    "f592ef25f143368f30c9b1d821ff6d8206811812",
    "a301422c0b36ef5135efd48ea44f70baaa52c43f",
    "70623a5f19e47a4d1c2550f27c19a30d3c6600c4",
    "d32f0ee859442945e2ae8b93c8d07a42329a31bc",
    "700ba355b74966c7941a5a78171739d6a2cb4ded",
    "296ae4a16c244c5b255e7e51bdfd9d610f3be1f7",
    "4dcf6393935f4bf4c8c9ca3b325ede6c266364de",
    "be9ea5b13cf01bb758d608cc71d114b581100150",
    "d3faefc51eab9fc33d7ab494651c0a719a0991ae",
    "580d8511537c50db60f2203f060774ba9a408412",
    "74ec7144918d6f89c7366971ff8db63ee2fee061",
    "f026cb965473dec6fb68f3568c5ee197b86f1a5c",
    "510292a54a4878d0c3e51f0bfb9f49de4f07632d",
)
SECTION94_DISPOSITIONS = (
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted",
    "accepted after correction",
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted",
)
SECTION94_NEXT_ROLE = "Codex next counter-reviews section 94 and this round's Claude commits"
SECTION93_CURRENT_FACTS = (
    "Section 94 reviewed the owner-skipped continuation of section 93",
    "33 observed looks now (31cloud+2historical local)",
    "OFF has consumed all three Codex attempts",
    "ON has consumed zero attempts and remains unlaunched",
    "All accepted extended metrics remain NULL",
    "Looks31/32 Runtime Error; look33 Completed, source/economics/accounting unaccepted",
    "F025/F026 are corrected only in the current active main path; historical job33 remains unaccepted",
    "All14 saved Python files compile only; the eight syntax failures are historical",
    "Mia source-only nonce001 received one deliberate Send after owner-confirmed draft custody",
    "Fresh current main.py matches the registered 60658-byte source exactly; other15files are unchanged",
    "F017/F018/F019 and CR23-001 remain OPEN; full-window OFF accounting remains unproved",
    "No new job was observed after the source-only restoration",
    "Fresh Mac lock blocked the empty-notebook request; no new notebook, cell execution or native witness is claimed",
    "All native-read/create UI scopes are closed with no automatic retry",
    "Analyst-push monitor was deleted at owner request; future Claude checkpoints are waived until further notice",
)
SECTION86_COMMITS = (
    "b28d07f6139dc0460e927b152fb4a87f6f2915e9",
    "0455fc2534f5951bc3d0eca35dc581cef9cca5f4",
    "fcf5b792cc7daf30aec58681159eec84fe7cb852",
    "e6bf9b0972a73d715e3094ca6c7cdb071e70ed0f",
    "70cef49e7394f4d1be0e72471d035d07c3a5c3ca",
    "49a7e8afb88ebcdb9baee3826baa07e11c189e60",
    "62d4fc32da3d8b0360e96cf70f53a3bcba2d910b",
    "7d432b0a0648c8fd3d14fac3f99820d082fc3d0c",
    "30e5ae34984b898addfea01e681a36ce340452e6",
)
SECTION74_SCOPE_BOUNDARIES = {
    "Accepted object": "Corrected incoming review tests and record only",
    "Extended study": "Not launched; fresh attempt allowance unanswered",
    "Original cap attempts": "ON3/OFF1 retained; no automatic reset",
    "Historical observed looks": "16 retained; 0 new empirical looks",
    "Authenticated provider/QC operations": "0 in this counter-review",
    "Private market rows/results/operator state": "Not read in this counter-review",
    "Historical executed artifacts": "Byte-identical; use successors for corrections",
    "Canonical admission and trading": "Not authorized",
    "Monitor": "Paused; do not rearm",
}
SECTION57_OWNER_D2_SCOPE = (
    "After an accepted counter-review, implement one fixture-only TPR-D2 candidate "
    "using synthetic fixtures and the committed D0 aggregate report only. "
    "No additional data, outcomes or QuantConnect access. Push once and stop for Claude review."
)
SECTION57_OWNER_CONTINUATION_SCOPE = (
    'and by "build towards until project completion or the lane is ready for backtesting", '
    "i mean no interruptions. just build in single round until done"
)
SECTION57_SCOPE_BOUNDARIES = {
    "Development": "One continuous pre-backtest software round",
    "Inputs": "Synthetic fixtures and committed D0 aggregate report only",
    "Additional data access": "Forbidden",
    "Retained audit": "Spent; not renewed",
    "Outcomes/QuantConnect/trading": "Forbidden",
    "Owner choices": "Delegated; record evidence and scope",
    "Intermediate push/review": "Forbidden in this round",
    "Final publication": "One matching-lane non-force push",
    "Final handoff": "Stop for independent Claude review",
    "Monitor": "Paused during development and at final handoff",
}
SECTION50_OWNER_SCOPE = (
    "Counter-review both Claude commits. If accepted, implement one fixture-only "
    "TPR-D1 candidate using synthetic fixtures and the committed D0 aggregate "
    "report. No additional data access. Stop for Claude review."
)
SECTION50_D0_REPORT_SHA256 = (
    "fbe99ce620689c61052330a220b9f989b29a8ea732a45204d88b02e6f5648148"
)
SECTION50_SCOPE_BOUNDARIES = {
    "Inputs": "Synthetic fixtures and the committed D0 aggregate report only",
    "Additional data access": "Forbidden",
    "Retained-row processing": "Forbidden",
    "Provider requests": "Forbidden",
    "Price/outcome access": "Forbidden",
    "QuantConnect": "Forbidden",
    "Trust provisioning": "Forbidden",
    "Real raw/normalized row publication": "Forbidden",
    "TPR-D2": "Not authorized",
    "Review handoff": "Stop for independent Claude review",
}
# TPR-CR16-002: commit identities section 8 may name besides its own range.
# Stable identities change only when that artifact changes; branch-relation
# commits change only when the lane is synchronized with main.  Both are
# deliberate, reviewed edits -- never a per-round routing update.
SECTION8_STABLE_COMMITS = frozenset({
    "20e20d7f68d39d17af84d6a5c65e22b78dc57eb1",  # TPR-TR0-I code checkpoint
    "bb8dfb6e8d718f9371bbbd85b30f5f9a769f396e",  # reviewed TPR-0A snapshot
    "fa78dacddb0061c305f040fb66487c72c432f3a0",  # unreviewed, explicit new owner scope start
})
SECTION8_BRANCH_RELATION_COMMITS = frozenset({"9e834713", "6590d890", "15bedb56"})
SECTION8_ROLE_STATEMENT = (
    r"\b(?:Claude|Codex) (?:has )?(?:independently )?(?:reviewed|counter-reviewed)\b"
)
SECTION8_NEXT_ACTION_STATEMENT = (
    r"\b(?:(?:Claude|Codex) next (?:reviews|counter-reviews)|"
    r"Codex next captures a fresh all-file source baseline and registers diagnosis-only Mia work|"
    r"Codex next submits source-bound diagnosis-only work to authenticated built-in Mia|"
    r"Codex next verifies the owner-reported Mia repair under fresh bounded scopes|"
    r"Codex next monitors the existing QC backtest under fresh bounded scopes|"
    r"Owner next unlocks the Mac and reopens authenticated built-in Mia for OFF37650980|"
    r"The next bounded (?:work|action) is|"
    r"Offline implementation continues under the owner's one-round review waiver; QC access remains forbidden|"
    r"Codex continues bounded QC recovery after the Analyst Revisions release; further Claude checkpoints are waived|"
    r"Codex stops before QC setup; resume only after a fresh owner resource release, with no mandatory Claude checkpoint|"
    r"Codex proceeds with owner-released OFF recovery and the five-arm full-window comparison, without a Claude checkpoint|"
    r"Codex continues without Claude review stops)\b"
)
SECTION46_CLAUDE_BASE = "9958a459f5cd56c29cb9a0de13d38737e2c3412d"
SECTION46_CLAUDE_HEAD = "c0bfb21393180d44c16c10be1e667ea741098531"
SECTION46_CLAUDE_RANGE = f"{SECTION46_CLAUDE_BASE}..{SECTION46_CLAUDE_HEAD}"
SECTION46_CLAUDE_SHORT_RANGE = "9958a459..c0bfb213"
SECTION46_CLAUDE_COMMITS = (
    "1a4fd3778ec3caa43c794eb08be4ef901da5c706",
    "c2c0672feb3d33069c553d861481591d556dca29",
    "29c87ae75d777e4b071f93f476596e1724aac636",
    "c0bfb21393180d44c16c10be1e667ea741098531",
)
CURRENT_CLAUDE_REVIEWED_FIRST_PARENT_COMMITS = (
    "059c93e73cc17b4bc0b01c1d14ab637acf285b7e",
    "e74da9ef34fac111cef838dbbe9814030daf3cf4",
    "6590d890509f75d8b7b87fa9b665b48fa1dbd0aa",
    "0d070266d84a05dc73a2c7b405c0f337ca7c3c97",
    "ea97bd4fc03779b7947cf35cd8e4432b0b9fa516",
)
CURRENT_OWNER_DECISION_IDS = (
    "TPR-OD-001",
    "TPR-OD-002",
    "TPR-OD-003",
    "TPR-OD-004",
)
# Role-pending wording that makes a shared, non-per-round surface go stale the
# moment the named role acts (TPR-CR14-003).
PER_ROUND_PENDING_PHRASES = (
    "awaits independent claude review",
    "awaits claude review",
    "awaits codex counter-review",
    "claude next reviews",
    "codex next counter-reviews",
)
# The superseded pointer token that must no longer appear in current blocks.
PREVIOUS_COUNTERREVIEWED_CLAUDE_HEAD = (
    "e1e074aaeb0c616a0e9ecba7d5b78db22bc77863"
)
PREVIOUS_COUNTERREVIEWED_CLAUDE_SHORT_HEAD = "e1e074aa"
EXPECTED_POLICY_CODE_REPO_PATHS = (
    "research/__init__.py",
    "research/target_price_revisions/__init__.py",
    "research/target_price_revisions/canonical.py",
    "research/target_price_revisions/import_firewall.py",
    "research/target_price_revisions/preregistration.py",
    "research/target_price_revisions/trust_root.py",
    "research/target_price_revisions/windows_acl.py",
    "research/target_price_revisions/specs/.gitattributes",
)


def _doc(name: str) -> str:
    return (ROOT / "docs" / name).read_text(encoding="utf-8")


def _bounded(text: str, start: str, end: str, name: str) -> str:
    """Return one explicitly bounded block and fail if either anchor is absent."""
    if text.count(start) != 1:
        raise AssertionError(f"{name} must contain exactly one opening anchor")
    tail = text.partition(start)[2]
    if end not in tail:
        raise AssertionError(f"{name} is missing its closing anchor")
    return tail.partition(end)[0]


def _action_current() -> str:
    return _bounded(
        _doc("ACTION_PLAN_2026-08-20.md"),
        "**Current bounded status,",
        "**Owner multiplicity amendment, 2026-08-30",
        "Action Plan current target block",
    )


def _action_tpr_row() -> str:
    return next(
        line
        for line in _doc("ACTION_PLAN_2026-08-20.md").splitlines()
        if line.startswith("| Target-Price Revisions (TPR) |")
    )


def _handoff_current() -> str:
    return _bounded(
        _doc("SESSION_HANDOFF.md"),
        "## 0. Target-Price Revision fourth-lane planning addition",
        "\n## ",
        "Session Handoff target section",
    )


def _handoff_current_review() -> str:
    section = _handoff_current()
    return _bounded(
        section,
        "- **Current review state,",
        "\n- ",
        "Session Handoff current review bullet",
    )


def _handoff_target_summary() -> str:
    return _bounded(
        _doc("SESSION_HANDOFF.md"),
        "### Target-Price Revisions",
        "\n## ",
        "Session Handoff target summary",
    )


def _record_preamble() -> str:
    record = _doc(f"Strategy Description/{RECORD}")
    return record[: record.index("## 1. Decision and canonical strategy boundary")]


def test_blueprint_is_pinned_to_the_lane_record() -> None:
    """Bind the exact binary PDF content to the lane record."""
    record = (STRATEGY_DIR / RECORD).read_text(encoding="utf-8")
    raw = (STRATEGY_DIR / BLUEPRINT).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()

    assert digest == BLUEPRINT_CONTENT_SHA256
    assert digest in record.lower()
    assert "Governing plan page count: **29**." in record
    assert LANE_BRANCH in record
    assert "docs/ACTION_PLAN_2026-08-20.md" in record
    assert "docs/SESSION_HANDOFF.md" in record
    for name in ("ACTION_PLAN_2026-08-20.md", "SESSION_HANDOFF.md"):
        assert LANE_BRANCH in _doc(name)


def test_blueprint_resolves_as_binary_in_git() -> None:
    """TPR-CR1-001: prevent checkout filters from rewriting the PDF."""
    relative = f"docs/Strategy Description/{BLUEPRINT}"
    completed = subprocess.run(
        ["git", "check-attr", "binary", "diff", "merge", "text", "--", relative],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    resolved = {
        line.rsplit(": ", 2)[-2]: line.rsplit(": ", 1)[-1]
        for line in completed.stdout.splitlines()
    }

    assert resolved == {
        "binary": "set",
        "diff": "unset",
        "merge": "unset",
        "text": "unset",
    }


SHARED_POLICY_PATH = "research/__init__.py"


def test_policy_code_is_checked_out_as_exact_bytes() -> None:
    """TPR-CR4-001/TPR-CCR5-001: keep the anchor exact on Windows.

    `_review_anchor` compares every `POLICY_CODE_REPO_PATHS` entry's working
    bytes against its committed blob.  The inventory here is intentionally
    independent of the runtime tuple so a path cannot disappear from both the
    loader and this guard in one edit.  Direct blob comparison catches every
    byte difference, not only CRLF translation.  Lane text is normalized to
    LF on checkout and add; the tracked migration markers force ordinary
    fast-forwards from the defective tree to rewrite the five nonempty files.

    `research/__init__.py` is shared surface outside this lane's attribute
    scope, so it is covered only while it stays empty.  This guard turns red
    rather than passing silently if that stops being true.
    """
    assert POLICY_CODE_REPO_PATHS == EXPECTED_POLICY_CODE_REPO_PATHS
    for policy_path in EXPECTED_POLICY_CODE_REPO_PATHS:
        working = (ROOT / policy_path).read_bytes()
        committed = subprocess.run(
            ["git", "show", f"HEAD:{policy_path}"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        ).stdout
        assert working == committed, (
            f"{policy_path} differs from its HEAD blob, so the reviewed-"
            "algorithm anchor cannot accept this checkout"
        )
        if policy_path == SHARED_POLICY_PATH:
            assert working == b"", (
                f"{policy_path} is outside this lane's attribute scope and is "
                f"safe only while empty; route a shared .gitattributes change "
                f"to the owner before giving it content"
            )
            continue
        completed = subprocess.run(
            ["git", "check-attr", "text", "eol", "--", policy_path],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        resolved = {
            line.rsplit(": ", 2)[-2]: line.rsplit(": ", 1)[-1]
            for line in completed.stdout.splitlines()
        }
        assert resolved == {"text": "set", "eol": "lf"}, (
            f"{policy_path} must normalize to LF on checkout and add; got "
            f"{resolved}"
        )


def _git_lines(*args: str) -> list[str]:
    completed = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return completed.stdout.splitlines()


def test_git_document_output_is_utf8_under_a_non_utf8_locale(monkeypatch) -> None:
    """The same UTF-8 Git blob must decode identically on Windows and POSIX."""
    monkeypatch.setattr(subprocess, "_text_encoding", lambda: "cp1252")
    lines = _git_lines("show", f"{CURRENT_MAIN_SYNC_MERGE_COMMIT}:docs/ACTION_PLAN_2026-08-20.md")
    assert "**Owner multiplicity amendment, 2026-08-30 \u2014 affects all four strategy lanes:**" in lines


def _registered_lane_worktree() -> Path | None:
    """Return the worktree Git registers for the lane branch, or None."""
    path: str | None = None
    for line in _git_lines("worktree", "list", "--porcelain"):
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line.strip() == "branch " + LANE_BRANCH_REF and path is not None:
            return Path(path)
    return None


def test_lane_documents_resolve_the_worktree_from_git() -> None:
    """TPR-CR4-002, superseding TPR-CR1-005 and TPR-CR2-003.

    The lane is developed from more than one host, so pinning one absolute
    directory made the resume instruction wrong everywhere except the host
    that wrote it, and this guard previously enforced that wrong name.  The
    owner directed that the worktree be resolved from `git worktree list`
    instead.

    So the invariant is machine-independent and target-scoped: each current
    target block must carry the resolution instruction and pin no directory
    name, while sibling-lane text elsewhere in shared documents remains out of
    this guard's scope.  The instruction must actually resolve when this
    checkout is on the lane branch.
    """
    current_surfaces = {
        "ACTION_PLAN_2026-08-20.md target block": _action_current(),
        "SESSION_HANDOFF.md target section": _handoff_current(),
        f"Strategy Description/{RECORD} preamble": _record_preamble(),
    }
    for name, content in current_surfaces.items():
        assert WORKTREE_RESOLUTION in content, (
            f"{name} must tell the reader to resolve the lane worktree with "
            f"`{WORKTREE_RESOLUTION}` instead of naming a directory"
        )

    for name, content in current_surfaces.items():
        directories = set(re.findall(r"trading_agent_[A-Za-z0-9_]+", content))
        assert not directories, (
            f"{name} pins a machine-specific lane worktree {sorted(directories)}; "
            f"resolve it with `{WORKTREE_RESOLUTION}` instead"
        )

    # The instruction has to work, not merely be written down.  A detached
    # historical clone may have no registered lane branch, but an active lane
    # checkout must always resolve itself.
    on_lane = _git_lines("rev-parse", "--abbrev-ref", "HEAD") == [LANE_BRANCH]
    registered = _registered_lane_worktree()
    if on_lane:
        assert registered is not None, (
            f"this checkout is on {LANE_BRANCH}, but `{WORKTREE_RESOLUTION}` "
            "does not register that branch"
        )
    if registered is None:
        return
    assert registered.is_dir(), (
        f"`{WORKTREE_RESOLUTION}` registers {registered} for {LANE_BRANCH}, "
        f"but that directory does not exist"
    )
    if on_lane:
        assert registered.resolve() == ROOT.resolve(), (
            f"this checkout is on {LANE_BRANCH} but Git registers the lane "
            f"worktree at {registered}, not {ROOT}"
        )


def test_target_documents_do_not_present_the_malformed_source_pin_as_valid() -> None:
    """TPR-CR1-004: retire the unavailable proposal as a gate or authority."""
    record = (STRATEGY_DIR / RECORD).read_text(encoding="utf-8")
    handoff = _doc("SESSION_HANDOFF.md")
    normalized_record = " ".join(record.lower().split())
    normalized_handoff = " ".join(handoff.lower().split())

    assert MALFORMED_SUBMITTED_SOURCE_PIN not in record.lower()
    assert MALFORMED_SUBMITTED_SOURCE_PIN not in handoff.lower()
    assert "historical, and non-authoritative" in normalized_record
    assert "63 hexadecimal characters" in record
    assert "63-character value is historical evidence" in normalized_handoff
    for document in (normalized_record, normalized_handoff):
        assert "sole normative" in document
        assert "cannot satisfy or block" in document
        assert "until the owner re-supplies" not in document


def test_tpr0a_candidate_identity_and_zero_authority_handoff_are_exact() -> None:
    """Bind current TPR-0A bytes, inventory, and handoff status to target docs."""
    candidate_path = ROOT / CANDIDATE_RELATIVE
    payload = candidate_path.read_bytes()
    raw = json.loads(payload)
    candidate = load_algorithm_candidate(candidate_path)
    cells = {cell["cell_id"]: cell["value"] for cell in raw["cells"]}
    empirical = cells["empirical_binding_contract"]["required_bindings"]

    assert raw["spec_id"] == candidate.spec_id == EXPECTED_CANDIDATE_ID
    assert raw["spec_hash"] == candidate.spec_hash == EXPECTED_CANDIDATE_HASH
    assert (
        hashlib.sha256(payload).hexdigest()
        == EXPECTED_CANDIDATE_ARTIFACT_SHA256
    )
    assert len(raw["cells"]) == 24
    assert len(empirical) == 39
    assert all(value is None for value in empirical.values())
    assert len(candidate.pending_bindings) == 48
    assert len(raw["looks"]) == 1
    look = raw["looks"][0]
    assert look["state"] == "planned_unbound"
    for field in (
        "dataset_id",
        "code_identity",
        "structural_binding_id",
        "structural_binding_sha256",
    ):
        assert look[field] is None

    for authority_name in (
        "research_source_authority.json",
        "permanent_look_authority.json",
    ):
        authority = json.loads(
            (candidate_path.parent / authority_name).read_bytes()
        )
        assert authority["authority_mode"] == "zero_access"
        assert authority["entries"] == []
    registry = json.loads(
        (candidate_path.parent / "reviewed_spec_registry.json").read_bytes()
    )
    assert registry["schema"] == "tpr-reviewed-algorithm-registry-v2"
    assert registry["signature_policy"] == {
        "allowed_signers_path_id": (
            "windows-programdata-customizedagent-trust-tpr-allowed-signers-v1"
        ),
        "format": "ssh",
        "key_type": "ssh-ed25519",
        "namespace": "git",
        "principal": "shelton-tpr-reviewer",
    }
    assert registry["entries"] == []

    record = (STRATEGY_DIR / RECORD).read_text(encoding="utf-8").lower()
    handoff = _doc("SESSION_HANDOFF.md").lower()
    for document in (record, handoff):
        assert EXPECTED_CANDIDATE_ID in document
        assert EXPECTED_CANDIDATE_HASH in document
        assert EXPECTED_CANDIDATE_ARTIFACT_SHA256 in document
        assert "39 null empirical" in document
        assert "48 total pending" in document
        assert "planned_unbound" in document
        assert "no look is authorized or spent" in document
        assert "reviewed-spec registry remains empty" in document
        assert "candidate remains unreviewed for its own registry" in document


def test_shared_family_alpha_allocation_is_exact_and_unrecycled() -> None:
    """Bind the document-level guard to the authenticated v2.2 candidate.

    The four named slots remain fixed even if a lane is unused or withdrawn;
    its 1/80 expires rather than being recomputed or redistributed.  Explicit
    per-cell/look allocations make the within-lane ceiling summable instead of
    inferring it from inventory length.
    """
    candidate = load_algorithm_candidate(SPEC_PATH)
    multiplicity = candidate.cell("family_multiplicity")

    family_count = multiplicity["shared_family_count"]
    shared = Decimal(multiplicity["shared_family_wise_alpha"])
    assigned = Decimal(multiplicity["assigned_family_alpha"])
    ceiling = Decimal(multiplicity["within_lane_confirmatory_alpha_ceiling"])
    allocations = multiplicity["confirmatory_alpha_allocations"]

    assert multiplicity["fixed_lane_ids"] == (
        "analyst-revisions-v2",
        "insider-buying",
        "short-interest",
        "target-price-revisions",
    )
    assert multiplicity["assigned_lane_id"] == "target-price-revisions"
    assert family_count == 4, "the shared selection family has four attempts"
    assert shared == Decimal("0.05"), "total two-sided FWER is 0.05"
    assert assigned * family_count == shared, (
        f"fixed-slot equal allocation requires {assigned} x {family_count} "
        f"== {shared}; unused alpha may not be redistributed"
    )
    assert assigned == ceiling == Decimal("0.0125")
    assert multiplicity["slot_reallocation"] == {
        "transferable": False,
        "unused": "EXPIRES",
        "withdrawn": "EXPIRES",
        "redistribution": "PROHIBITED",
    }

    allocated = sum(
        (Decimal(entry["two_sided_alpha"]) for entry in allocations),
        start=Decimal("0"),
    )
    assert allocated <= ceiling
    assert allocated == assigned
    assert tuple(entry["look_id"] for entry in allocations) == (
        PRIMARY_LOOK_ID,
    )
    assert tuple(entry["primary_cell_id"] for entry in allocations) == (
        PRIMARY_CELL_ID,
    )
    assert multiplicity["look_budget"] == len(allocations) == 1
    assert multiplicity["external_append_only_authority_required"] is True


def _record_section(heading: str) -> str:
    """The text of one numbered record section, up to the next `## ` heading."""
    text = (STRATEGY_DIR / RECORD).read_text(encoding="utf-8")
    start = text.index(heading)
    nxt = text.find("\n## ", start + len(heading))
    return text[start:] if nxt == -1 else text[start:nxt]


def _current_qualification(section: str) -> str:
    """Return only section 8's explicitly current block, not its history."""
    start = section.index("**Current qualification,")
    end = section.index("\n### Historical progression", start)
    return section[start:end]


def _current_integration_state(section: str) -> str:
    """Return section 8's current topology block, including both hard anchors."""
    return _bounded(
        section,
        "**Integration state, 2026-10-02.**",
        # Date-independent: this heading carries the review date and moved
        # every round, so pinning it re-broke the extractor each time. The
        # opening anchor keeps its date because it names a fixed merge event.
        "**Current qualification,",
        "record current integration state",
    )


def _assert_section93_current_facts(text: str) -> None:
    """Positive, bounded current facts; never scan old sections for stale dates."""
    normalized = " ".join(text.split()).lower()
    # TPR-CR34-010: the section-93 facts are checked first so a fact mutant is
    # refused with its own message before the later scope helpers run.
    for required in (*SECTION93_CURRENT_FACTS, SECTION106_NEXT_ROLE, SECTION118_NEXT_ROLE,
                     "last completed counter-review", "skip 1, proceed to 2 and 3 directly"):
        assert required.lower() in normalized, required
    _assert_section106_current_scope(text)
    _assert_section118_current_facts(text)
    _assert_section113_current_facts(text)
    assert SECTION92_NEXT_ROLE.lower() not in normalized, "section92-only routing is superseded for this round"
    assert SECTION93_NEXT_ROLE.lower() not in normalized, "section93 routing is reviewed, not current"
    assert SECTION94_NEXT_ROLE.lower() not in normalized, "section94 routing is counter-reviewed, not current"
    assert SECTION95_NEXT_ROLE.lower() not in normalized, "section95 routing is reviewed, not current"
    assert SECTION97_NEXT_ROLE.lower() not in normalized, "owner waived the current counter-review checkpoint"
    assert SECTION98_NEXT_ROLE.lower() not in normalized, "section98 waiver round is reviewed, not current"
    assert SECTION99_NEXT_ROLE.lower() not in normalized, "section99 has been counter-reviewed, not current"
    assert SECTION100_NEXT_ROLE.lower() not in normalized, "section100 routing is reviewed, not current"
    assert SECTION101_NEXT_ROLE.lower() not in normalized, "section101 review is counter-reviewed, not pending"
    assert SECTION102_NEXT_ROLE.lower() not in normalized, "section102 is historical counter-review, not the current offline build"
    assert SECTION103_NEXT_ROLE.lower() not in normalized, "section103 resource wait is superseded by the direct owner release"
    assert SECTION104_NEXT_ROLE.lower() not in normalized, "section104 execution round is reviewed, not current"
    assert SECTION105_NEXT_ROLE.lower() not in normalized, "section105 owner-wait routing is superseded by the explicit continuation"


@pytest.mark.parametrize("missing", ["opening", "closing"])
def test_current_document_extractors_fail_closed_on_missing_anchor(missing: str) -> None:
    """TPR-CCR7-003: an absent boundary cannot silently widen a current block."""
    text = "before <start> current <end> after"
    if missing == "opening":
        text = text.replace("<start>", "")
    else:
        text = text.replace("<end>", "")
    with pytest.raises(AssertionError):
        _bounded(text, "<start>", "<end>", "probe")


def test_exact_next_step_names_the_current_artifacts() -> None:
    """TPR-CCR4-001/002: bind exact current identities and resume state.

    Exact labeled-value sets reject a stale candidate that coexists with the
    current one, while the explicit block boundary lets section 8 retain its
    clearly marked historical progression.
    """
    section = _record_section("## 8. Exact next step")
    current = _current_qualification(section)
    normalized_current = " ".join(current.split())

    assert re.findall(
        r"raw SHA-256\s+`([0-9a-f]{64})`", current, flags=re.IGNORECASE
    ) == [BLUEPRINT_CONTENT_SHA256], (
        "the current block must name exactly one current blueprint digest"
    )
    assert re.findall(
        r"spec ID\s+`(tpr-round0a-candidate-[0-9a-f]{16})`",
        current,
        flags=re.IGNORECASE,
    ) == [EXPECTED_CANDIDATE_ID], (
        "the current block must name exactly one current candidate spec id"
    )
    assert re.findall(
        r"semantic hash\s+`([0-9a-f]{64})`", current, flags=re.IGNORECASE
    ) == [EXPECTED_CANDIDATE_HASH], (
        "the current block must name exactly one current candidate semantic hash"
    )
    assert re.findall(
        r"artifact SHA-256\s+`([0-9a-f]{64})`",
        current,
        flags=re.IGNORECASE,
    ) == [EXPECTED_CANDIDATE_ARTIFACT_SHA256], (
        "the current block must name exactly one current candidate artifact digest"
    )
    assert "29-page v2.2" in normalized_current
    assert re.findall(
        r"`([0-9a-f]{40}\.{2}[0-9a-f]{40})`", normalized_current
    ) == [SECTION119_RANGE]
    assert PREVIOUS_COUNTERREVIEWED_CLAUDE_HEAD not in normalized_current
    assert PREVIOUS_COUNTERREVIEWED_CLAUDE_SHORT_HEAD not in normalized_current
    assert (
        "Claude has independently reviewed the exact Codex range"
        in normalized_current
    )
    assert SECTION118_NEXT_ROLE in normalized_current
    assert SECTION117_NEXT_ROLE not in normalized_current
    assert SECTION116_NEXT_ROLE not in normalized_current
    assert SECTION110_NEXT_ROLE not in normalized_current
    assert SECTION109_NEXT_ROLE not in normalized_current
    assert SECTION108_NEXT_ROLE not in normalized_current
    assert (
        "the non-authorizing tpr-tr0-i implementation candidate is checkpointed but remains incomplete"
        in normalized_current.lower()
    )
    assert "no key provisioning or positive authority is authorized" in (
        normalized_current.lower()
    )
    assert "TPR-TR0" in normalized_current
    assert "TPR-1 remains blocked" in normalized_current
    assert "reviewed-spec registry remains empty" in normalized_current
    assert "Claude next reviews this Codex round independently" not in normalized_current
    assert SECTION106_NEXT_ROLE in normalized_current
    assert SECTION105_NEXT_ROLE not in normalized_current
    assert SECTION104_NEXT_ROLE not in normalized_current
    assert SECTION103_NEXT_ROLE not in normalized_current
    assert SECTION102_NEXT_ROLE not in normalized_current
    assert SECTION101_NEXT_ROLE not in normalized_current
    assert SECTION100_NEXT_ROLE not in normalized_current
    assert SECTION99_NEXT_ROLE not in normalized_current
    assert SECTION98_NEXT_ROLE not in normalized_current
    assert SECTION97_NEXT_ROLE not in normalized_current
    assert SECTION95_NEXT_ROLE not in normalized_current
    assert SECTION94_NEXT_ROLE not in normalized_current
    assert SECTION93_NEXT_ROLE not in normalized_current
    _assert_section93_current_facts(current)
    assert SECTION91_NEXT_ROLE not in normalized_current
    assert SECTION86_NEXT_ROLE not in normalized_current
    assert SECTION85_NEXT_ROLE not in normalized_current
    assert SECTION82_NEXT_ROLE not in normalized_current
    assert "Codex next counter-reviews section 81" not in normalized_current
    assert SECTION81_OWNER_PRECONDITION not in normalized_current
    assert "Owner next unlocks the Mac and reopens authenticated built-in Mia for OFF37650980" not in normalized_current
    assert "The next bounded work is fresh all-file source baseline capture" not in normalized_current
    assert "Codex next counter-reviews section 80" not in normalized_current
    assert "Codex next submits source-bound diagnosis-only work to authenticated built-in Mia" not in normalized_current
    assert "Codex next captures a fresh all-file source baseline and registers diagnosis-only Mia work" not in normalized_current
    assert "Codex next counter-reviews section 79" not in normalized_current
    assert "Codex next counter-reviews section 77" not in normalized_current
    assert "Codex next counter-reviews section 73" not in normalized_current
    assert "no 2021-now QC run has launched" not in normalized_current
    for current_fact in (
        "OFF has consumed all three Codex attempts",
        "ON has consumed zero attempts",
        "33 observed looks now",
        "no accepted paired result exists",
        "the owner-reported Mia fix requires independent result/source verification",
    ):
        assert current_fact in normalized_current, current_fact
    assert "Original ON3/OFF1 and16observed looks remain permanently consumed/recorded" in normalized_current
    assert "Codex next counter-reviews section 69" not in normalized_current
    assert "comprehensive whole-lane audit remains complete" in normalized_current.lower()
    assert CURRENT_MAIN_SYNC_MERGE_COMMIT[:8] in current
    # The owner directly selected bounded D0 decisions on 2026-10-05.
    # Historical wait states cannot override that scope or widen it to outcomes.
    assert "Fixture-only TPR-D1 candidate awaits independent Claude review" not in normalized_current
    assert "fixture-only TPR-D1 candidate is accepted" in normalized_current
    assert "Claude next reviews sections 43 and 44" not in normalized_current
    assert "Codex next counter-reviews section 42" not in normalized_current
    assert "Codex next counter-reviews section 45" not in normalized_current
    assert "Claude next reviews sections 46 and 47" not in normalized_current
    assert "Claude next reviews sections 49 and 50" not in normalized_current
    assert "Codex next counter-reviews section 51" not in normalized_current
    assert "Claude next reviews section 52" not in normalized_current
    assert "Codex next counter-reviews section 53" not in normalized_current
    assert "Claude next reviews section 54" not in normalized_current
    assert "Codex next counter-reviews section 55" not in normalized_current
    assert "Claude next reviews sections 56 and 57" not in normalized_current
    assert "five verified order-based QC runs and one zero-trade REMX diagnostic" in normalized_current
    assert "Codex continues without Claude review stops" not in normalized_current
    assert "Codex next counter-reviews section 66" not in normalized_current
    assert "latest six-universe QC instruction in section 67" in normalized_current
    assert "section 58" in normalized_current
    assert "TPR-D1 is authorized only as a fixture-only candidate" in normalized_current
    assert "D0's one completed audit is not renewed" in normalized_current
    assert "TPR-D2 is authorized only as a fixture-only candidate" in normalized_current
    assert "TPR-D2 is not authorized" not in normalized_current
    assert "TPR-D0 is not authorized" not in normalized_current
    assert "No next implementation milestone is authorized" not in normalized_current
    assert "remain historical proposals" in normalized_current
    assert "owner working assumption" in normalized_current
    assert "2026-10-12" in normalized_current
    assert "`TPR-CR15-001`" in normalized_current
    assert "`TPR-OWN-1` through `TPR-OWN-5`" in normalized_current
    for decision in CURRENT_OWNER_DECISION_IDS:
        assert f"`{decision}`" in normalized_current

    routing_row = next(
        line
        for line in _record_section("## 9. Out-of-lane findings ledger").splitlines()
        if "`TPR-OOL-001-R1`" in line
    )
    assert "29-page v2.2" in routing_row
    assert BLUEPRINT_CONTENT_SHA256 in routing_row.lower()

    # The shared Session Handoff is frozen for lanes, while the Action Plan is
    # changed only by an owner-coordinated concise status amendment. Section 8
    # of this record remains the only per-round current-state pointer.

    for summary_pointer in (
        _record_preamble(),
        # the shared handoff remains frozen; Action Plan changes require owner coordination
    ):
        normalized_summary = " ".join(summary_pointer.split())
        normalized_summary_lower = normalized_summary.lower()
        assert re.findall(
            r"`([0-9a-f]{8}\.{2}[0-9a-f]{8})`", normalized_summary
        ) == [SECTION119_SHORT_RANGE]
        assert PREVIOUS_COUNTERREVIEWED_CLAUDE_SHORT_HEAD not in normalized_summary
        assert SECTION118_NEXT_ROLE.lower() in normalized_summary_lower
        assert SECTION117_NEXT_ROLE.lower() not in normalized_summary_lower
        assert SECTION116_NEXT_ROLE.lower() not in normalized_summary_lower
        assert SECTION110_NEXT_ROLE.lower() not in normalized_summary_lower
        assert SECTION109_NEXT_ROLE.lower() not in normalized_summary_lower
        assert SECTION108_NEXT_ROLE.lower() not in normalized_summary_lower
        _assert_section93_current_facts(summary_pointer)
        assert SECTION91_NEXT_ROLE.lower() not in normalized_summary_lower
        assert SECTION86_NEXT_ROLE.lower() not in normalized_summary_lower
        assert SECTION85_NEXT_ROLE.lower() not in normalized_summary_lower
        assert SECTION82_NEXT_ROLE.lower() not in normalized_summary_lower
        assert "codex next counter-reviews section 81" not in normalized_summary_lower
        assert SECTION81_OWNER_PRECONDITION.lower() not in normalized_summary_lower
        assert "owner next unlocks the mac and reopens authenticated built-in mia for off37650980" not in normalized_summary_lower
        assert "codex next submits source-bound diagnosis-only work to authenticated built-in mia" not in normalized_summary_lower
        assert "codex next captures a fresh all-file source baseline and registers diagnosis-only mia work" not in normalized_summary_lower
        assert "codex next counter-reviews section 79" not in normalized_summary_lower
        assert "codex next counter-reviews section 77" not in normalized_summary_lower
        assert "fixture-only tpr-d1 candidate awaits claude review" not in normalized_summary_lower
        assert "claude next reviews the counter-review and tpr-d0" not in normalized_summary_lower
        assert "claude next reviews sections 49 and 50" not in normalized_summary_lower
        assert "codex next counter-reviews section 51" not in normalized_summary_lower
        assert "claude next reviews section 52" not in normalized_summary_lower
        assert "codex next counter-reviews section 53" not in normalized_summary_lower
        assert "claude next reviews section 54" not in normalized_summary_lower
        assert "codex next counter-reviews section 55" not in normalized_summary_lower
        assert "claude next reviews sections 56 and 57" not in normalized_summary_lower
        assert "codex continues without claude review stops" not in normalized_summary_lower
        assert "claude next reviews this codex round independently" not in normalized_summary_lower
        assert "codex next counter-reviews section 73" not in normalized_summary_lower
        assert "codex next counter-reviews section 69" not in normalized_summary_lower
        assert "codex next counter-reviews section 66" not in normalized_summary_lower
        assert "tpr-d2 is not authorized" not in normalized_summary_lower
        assert "tpr-d0 is not authorized" not in normalized_summary_lower
        assert "no next implementation milestone is authorized" not in normalized_summary_lower
        assert (
            "the non-authorizing tpr-tr0-i implementation candidate is checkpointed but remains incomplete"
            in normalized_summary_lower
        )
        assert "no key provisioning or positive authority is authorized" in normalized_summary_lower
        assert "comprehensive claude whole-lane audit remains complete" in (
            normalized_summary_lower
        )


def test_section93_current_routing_keeps_historical_claims_in_their_own_scopes():
    """Condensing Status must not erase the old evidence or mint new authority.

    Sections50/51/57/58/67-77 and their dedicated guards retain the detailed
    fixture/continuous-round/six-case/study evidence. A compact current Status
    must not repeat all those expired stages as if each were the resume step.
    """
    assert "Fixture-only candidate" in _record_section("## 50.")
    assert "TPR-D1" in _record_section("## 51.")
    assert SECTION57_OWNER_CONTINUATION_SCOPE in " ".join(_record_section("## 57.").split())
    assert "review" in _record_section("## 58.").lower()
    assert "REMX" in _record_section("## 68.")
    assert "three" in _record_section("## 75.").lower()
    assert "OFF has consumed" in _record_section("## 76.")


def test_latest_counterreview_records_the_exact_claude_output() -> None:
    """TPR-CCR12-001/002: preserve the exact multi-host review handoff."""
    section = _record_section(
        "## 37. Codex counter-review of Claude's TPR-TR0-I checkpoint review"
    )
    assert LATEST_CLAUDE_REVIEWED_CODEX_RANGE in section
    assert LATEST_COUNTERREVIEWED_CLAUDE_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if line.startswith("| Claude commit ")
    )
    assert ordered_commits == LATEST_COUNTERREVIEWED_CLAUDE_COMMITS
    assert "Cumulative disposition: accepted after correction" in section
    assert "No next implementation milestone is authorized" in section


def test_current_counterreview_records_every_received_commit_and_provenance() -> None:
    """TPR-CCR13-001: pin the mixed-role range without author inference."""
    section = _record_section(
        "## 40. Codex counter-review of the recent mixed-role range"
    )
    assert LATEST_COUNTERREVIEWED_RECEIVED_RANGE in section
    assert LATEST_CLAUDE_CORRECTION_COMMIT in section
    first_parent = _bounded(
        section,
        "### 40.2 First-parent commit dispositions",
        "### 40.3 Merge-inherited commit dispositions",
        "section 40 first-parent dispositions",
    )
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in first_parent.splitlines()
        if line.startswith("| `")
    )
    assert ordered_commits == LATEST_RECEIVED_FIRST_PARENT_COMMITS
    assert "Cumulative disposition: rejected" in section
    assert "No next implementation milestone is authorized" in section

    # TPR-CR14-004: the order pin above let a flipped disposition and a deleted
    # merge-inherited row through.  Pin the one rejection and derive the
    # inherited set from Git so "every received commit" is checked, not named.
    first_parent_dispositions = {
        match.group(1): match.group(2).lower()
        for line in first_parent.splitlines()
        if (
            match := re.match(
                r"\| `([0-9a-f]{40})` \| \*\*([a-z ]+)\*\* \|", line
            )
        )
    }
    assert set(first_parent_dispositions) == set(
        LATEST_RECEIVED_FIRST_PARENT_COMMITS
    )
    assert {
        commit
        for commit, disposition in first_parent_dispositions.items()
        if disposition == "rejected"
    } == {LATEST_RECEIVED_REJECTED_COMMIT}
    admitted_dispositions = {
        "accepted",
        "accepted after correction",
        "accepted after qualification",
        "rejected",
    }
    assert set(first_parent_dispositions.values()) <= admitted_dispositions

    inherited = _bounded(
        section,
        "### 40.3 Merge-inherited commit dispositions",
        "### 40.4 P0-P3 ledger",
        "section 40 merge-inherited dispositions",
    )
    inherited_rows = [
        re.match(r"\| `([0-9a-f]{40})` \|", line).group(1)
        for line in inherited.splitlines()
        if line.startswith("| `")
    ]
    reachable = set(_git_lines("rev-list", LATEST_COUNTERREVIEWED_RECEIVED_RANGE))
    assert len(inherited_rows) == len(set(inherited_rows))
    assert set(inherited_rows) == reachable - set(
        LATEST_RECEIVED_FIRST_PARENT_COMMITS
    )
    # The rejected shared patch also arrives through the merge.  Its row must
    # retain the same disposition as the first-parent twin, not merely its ID.
    inherited_dispositions = {
        match.group(1): match.group(2).lower()
        for line in inherited.splitlines()
        if (
            match := re.match(
                r"\| `([0-9a-f]{40})` \| \*\*([a-z ]+)\*\* \|", line
            )
        )
    }
    assert set(inherited_dispositions) == set(inherited_rows)
    assert set(inherited_dispositions.values()) <= admitted_dispositions
    assert {
        commit
        for commit, disposition in inherited_dispositions.items()
        if disposition == "rejected"
    } == {"f4764671b9f3ee0de50ab36a7cf61854bca72c4f"}


def test_current_main_sync_records_exact_merge_and_safe_conflict_union() -> None:
    """The owner-directed sync must preserve both intended Action Plan updates."""
    section = _record_section("## 41. Codex synchronization with current main")
    for identity in (
        CURRENT_MAIN_SYNC_LANE_HEAD,
        CURRENT_MAIN_SYNC_MAIN_HEAD,
        CURRENT_MAIN_SYNC_MERGE_BASE,
        CURRENT_MAIN_SYNC_MERGE_COMMIT,
        *CURRENT_MAIN_IMPORTED_CLOSURE_COMMITS,
    ):
        assert identity in section

    merge_base = subprocess.run(
        [
            "git",
            "merge-base",
            CURRENT_MAIN_SYNC_LANE_HEAD,
            CURRENT_MAIN_SYNC_MAIN_HEAD,
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.strip()
    assert merge_base == CURRENT_MAIN_SYNC_MERGE_BASE

    parents = subprocess.run(
        ["git", "show", "-s", "--format=%P", CURRENT_MAIN_SYNC_MERGE_COMMIT],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.split()
    assert parents == [CURRENT_MAIN_SYNC_LANE_HEAD, CURRENT_MAIN_SYNC_MAIN_HEAD]
    assert subprocess.run(
        [
            "git",
            "merge-base",
            "--is-ancestor",
            CURRENT_MAIN_SYNC_MERGE_COMMIT,
            "HEAD",
        ],
        cwd=ROOT,
        capture_output=True,
    ).returncode == 0
    for commit in CURRENT_MAIN_IMPORTED_CLOSURE_COMMITS:
        assert subprocess.run(
            [
                "git",
                "merge-base",
                "--is-ancestor",
                commit,
                CURRENT_MAIN_SYNC_MAIN_HEAD,
            ],
            cwd=ROOT,
            capture_output=True,
        ).returncode == 0

    target_paths = (
        "research/target_price_revisions",
        "tests/target_price_revisions",
        "docs/Strategy Description/TARGET_PRICE_REVISION_IMPLEMENTATION_RECORD.md",
        "docs/Strategy Description/TARGET_PRICE_REVISION_ETF_ALPHA_RESEARCH_QC_BLUEPRINT_V2_EN.pdf",
    )
    assert subprocess.run(
        [
            "git",
            "diff",
            "--quiet",
            CURRENT_MAIN_SYNC_LANE_HEAD,
            CURRENT_MAIN_SYNC_MERGE_COMMIT,
            "--",
            *target_paths,
        ],
        cwd=ROOT,
        capture_output=True,
    ).returncode == 0

    merge_blobs = {
        relative: subprocess.run(
            ["git", "show", f"{CURRENT_MAIN_SYNC_MERGE_COMMIT}:{relative}"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        ).stdout
        for relative in (
            "docs/ACTION_PLAN_2026-08-20.md",
            "docs/SESSION_HANDOFF.md",
        )
    }
    merge_action_plan = merge_blobs["docs/ACTION_PLAN_2026-08-20.md"]
    assert merge_action_plan.count(
        "**Owner-directed Insider paper-stage sequencing amendment, 2026-09-18:**"
    ) == 1
    assert merge_action_plan.count("**Current bounded status, 2026-09-04:**") == 1
    assert "**Current bounded status, 2026-08-30:**" not in merge_action_plan
    assert merge_action_plan.count(
        "**Owner multiplicity amendment, 2026-08-30 — affects all four strategy lanes:**"
    ) == 1

    # TPR-CR14-003: the merge blob above is immutable, but the working Action
    # Plan is a shared document that is frozen on lanes (parallel workflow
    # section 2; owner direction 2026-09-04, record section 39).  Section 42
    # restored it to the merge result.  Pin only what must stay true across a
    # later owner-coordinated amendment: one target block, no revived stale
    # block, and no role-pending sentence that the next round falsifies.
    action_plan = _doc("ACTION_PLAN_2026-08-20.md")
    assert action_plan.count("**Current bounded status,") == 1
    assert "**Current bounded status, 2026-08-30:**" not in action_plan
    for name, surface in (
        ("Action Plan target block", _action_current()),
        ("Action Plan target row", _action_tpr_row()),
    ):
        normalized_surface = " ".join(surface.lower().split())
        for phrase in PER_ROUND_PENDING_PHRASES:
            assert phrase not in normalized_surface, (
                f"{name} carries per-round role state: {phrase!r}"
            )

    for text in (*merge_blobs.values(), action_plan, _doc("SESSION_HANDOFF.md")):
        assert not re.search(r"^(?:<<<<<<< |=======|>>>>>>> )", text, flags=re.MULTILINE)


def test_out_of_lane_current_disposition_index_matches_integration_closures() -> None:
    """TPR-CCR13-001: historical rows cannot masquerade as current routing."""
    section = _record_section("## 9. Out-of-lane findings ledger")
    index_heading = (
        "### Current disposition index (successor qualification, 2026-10-02)"
    )
    assert section.count(index_heading) == 1
    index = section.partition(index_heading)[2]
    dispositions = {
        match.group(1): match.group(2).lower()
        for line in index.splitlines()
        if (
            match := re.fullmatch(
                r"\| `(TPR-OOL-[0-9]{3}(?:-R[0-9]+)?)` \| \*\*(Open|Closed)\*\* \|.*",
                line,
            )
        )
    }
    assert set(dispositions) == {
        "TPR-OOL-001",
        "TPR-OOL-002",
        "TPR-OOL-003",
        "TPR-OOL-004",
        "TPR-OOL-005",
        "TPR-OOL-006",
        "TPR-OOL-007",
        "TPR-OOL-008",
        "TPR-OOL-009",
        "TPR-OOL-010",
        "TPR-OOL-011",
        "TPR-OOL-012",
        "TPR-OOL-013",
        "TPR-OOL-014",
        "TPR-OOL-015",
        "TPR-OOL-016",
        "TPR-OOL-017",
        "TPR-OOL-018",
    }
    assert {identifier for identifier, status in dispositions.items() if status == "closed"} == {
        "TPR-OOL-001",
        "TPR-OOL-002",
        "TPR-OOL-003",
        "TPR-OOL-004",
        "TPR-OOL-005",
        "TPR-OOL-006",
        "TPR-OOL-007",
        "TPR-OOL-008",
        "TPR-OOL-009",
        "TPR-OOL-010",
    }


def test_out_of_lane_ledger_has_unique_well_formed_ids() -> None:
    """TPR-CCR8-003/004: keep the owner-routing ledger unambiguous."""
    section = _record_section("## 9. Out-of-lane findings ledger")
    details = section.partition(
        "### Current disposition index (successor qualification, 2026-10-02)"
    )[0]
    rows = [
        line
        for line in details.splitlines()
        if line.startswith("| `TPR-OOL-")
    ]
    assert rows
    for row in rows:
        assert row.count("|") == 6, (
            "each out-of-lane ledger row must have exactly five columns: "
            f"{row}"
        )
    identifiers = [row.split("|")[1].strip().strip("`") for row in rows]
    assert len(identifiers) == len(set(identifiers)), (
        "out-of-lane ledger identifiers must be unique"
    )
    for identifier in identifiers:
        assert re.fullmatch(r"TPR-OOL-\d{3}(?:-R\d+)?", identifier), (
            f"malformed out-of-lane identifier: {identifier}"
        )
    assert "TPR-OOL-009" in identifiers
    assert "TPR-OOL-009-C" not in _doc(
        "Strategy Description/TARGET_PRICE_REVISION_IMPLEMENTATION_RECORD.md"
    )


def test_closed_cr7_findings_are_not_described_as_current_residuals() -> None:
    """TPR-CCR8-005: a closed design finding is not an open blocker."""
    section = _record_section(
        "## 26. Claude independent review - 2026-09-01 "
        "(TPR-TR0 trust-root design freeze)"
    )
    assert "The residual is exactly `TPR-CR7-001`" not in section


def test_current_state_blocks_do_not_call_the_lane_unmerged() -> None:
    """TPR-CR5-001/TPR-CCR6-002/004: keep current routing truthful.

    "Deliberately unmerged" was true when the propagation routing was written
    and is now false, so it is exactly the shape this module's docstring calls
    durable: a phrase that should never be true again in current state. Merge
    visibility does not supersede the owner's per-lane branch/review rule.

    Scoped to the current-state surfaces only. Historical sections keep their
    original wording under an explicit supersession note, which is how this
    record retains evidence without misrouting the next role.
    """
    record = (STRATEGY_DIR / RECORD).read_text(encoding="utf-8")
    stale = "deliberately unmerged"
    branch_rule = (
        "sibling-lane changes and their independent reviews remain on their "
        "respective branches"
    )
    unauthorized_routing = (
        "one coordinated change instead of four isolated branch rounds"
    )

    preamble = record[: record.index("\n## 1.")]
    next_step = _current_qualification(_record_section("## 8. Exact next step"))
    current_surfaces = {
        "record preamble": preamble,
        "record section 8 current qualification": next_step,
        # SESSION_HANDOFF.md is deliberately absent because it is frozen for
        # this lane. The Action Plan may receive owner-coordinated concise
        # status amendments, but remains outside the per-round pointer set.
    }
    for name, block in current_surfaces.items():
        assert stale not in block.lower(), (
            f"{name} still calls this lane unmerged; all four lanes are in main"
        )
        assert branch_rule in " ".join(block.lower().split()), (
            f"{name} must preserve the owner-directed per-lane correction rule"
        )
        assert unauthorized_routing not in " ".join(block.lower().split()), (
            f"{name} must not infer cross-lane edit authority from integration"
        )

    # The historical block must not silently lose its supersession marker.
    propagation_tail = record[record.index("### 15.4"):]
    next_subsection = propagation_tail.find("\n### ", len("### 15.4"))
    propagation = (
        propagation_tail
        if next_subsection == -1
        else propagation_tail[:next_subsection]
    )
    if stale in propagation.lower():
        assert "superseded in part" in propagation.lower(), (
            "section 15.4 keeps the stale branch premise without marking it superseded"
        )


def test_a_present_tense_sync_claim_matches_real_ancestry() -> None:
    """TPR-CR6-001. Being behind `main` is normal; claiming otherwise is not.

    An absolute "the lane must contain main" assertion would be wrong: a lane
    is routinely behind `main` mid-round, and such a guard would be red for
    ordinary reasons and get weakened. The durable rule is conditional -- a
    current surface may say the lane is synchronized only while it actually
    contains `origin/main`.

    This caught a claim written by the reviewer who added the surrounding
    guards: the lane was fast-forwarded onto `main`, `main` then advanced, and
    the present-tense sentence survived the divergence.
    """
    mainline = None
    for ref in ("origin/main", "main"):
        probe = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
            cwd=ROOT, capture_output=True,
        )
        if probe.returncode == 0:
            mainline = ref
            break
    if mainline is None:  # pragma: no cover - export or detached checkout
        pytest.skip("no mainline ref available")

    lane_ref = None
    for ref in (LANE_BRANCH_REF, f"origin/{LANE_BRANCH}"):
        probe = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
            cwd=ROOT, capture_output=True,
        )
        if probe.returncode == 0:
            lane_ref = ref
            break
    if lane_ref is None:  # pragma: no cover - export without lane refs
        pytest.skip("no target-price lane ref available")

    contains_main = subprocess.run(
        ["git", "merge-base", "--is-ancestor", mainline, lane_ref],
        cwd=ROOT, capture_output=True,
    ).returncode == 0
    main_contains_lane = subprocess.run(
        ["git", "merge-base", "--is-ancestor", lane_ref, mainline],
        cwd=ROOT, capture_output=True,
    ).returncode == 0

    claims = (
        "is now synchronized to",
        "is synchronized to the integrated",
        "now contains every sibling lane",
    )
    surfaces = {
        "record preamble": _record_preamble(),
        "record section 8 integration state": _current_integration_state(
            _record_section("## 8. Exact next step")
        ),
        "record section 8 current qualification": _current_qualification(
            _record_section("## 8. Exact next step")
        ),
        "SESSION_HANDOFF.md target section": _handoff_current(),
        "SESSION_HANDOFF.md target summary": _handoff_target_summary(),
        "ACTION_PLAN_2026-08-20.md target block": _action_current(),
    }
    for name, block in surfaces.items():
        normalized = " ".join(block.lower().split())
        assert not re.search(r"\b\d+\s+(?:commits?\s+)?(?:ahead|behind)\b", normalized), (
            f"{name} contains a self-invalidating live topology count"
        )
        if "neither contains the other" in normalized or "have diverged" in normalized:
            assert not contains_main and not main_contains_lane, (
                f"{name} claims divergence, but {lane_ref} and {mainline} are "
                "now in an ancestor relationship"
            )
        if not contains_main:
            for claim in claims:
                assert claim not in normalized, (
                    f"{name} claims present-tense synchronization with {mainline}, "
                    f"but {lane_ref} does not contain it"
                )


def test_policy_inventory_equals_the_verifier_import_closure() -> None:
    """TPR-CR7-001. The signed policy set must be import-closed, not enumerated.

    TPR-TR0 binds an *enumerated* policy-path set to the signed registry
    anchor, and its test matrix checks only that the set matches and includes
    the verifier. Nothing requires the set to cover everything the verifier
    actually imports. A future internal module that the verifier depends on but
    that nobody adds to the tuple would stay mutable after the signed anchor --
    reintroducing the self-mutable-inventory class `TPR-CCR5-004` exists to
    close, one level out.

    The closure machinery already exists, so the requirement is enforceable
    today rather than left as design prose. This test is deliberately two-way:
    an unlisted internal dependency and a stale listed module both fail.
    """
    from research.target_price_revisions.import_firewall import (
        validate_transitive_import_closure,
    )
    from research.target_price_revisions.preregistration import (
        POLICY_CODE_REPO_PATHS,
    )

    # Non-module policy members are declared, not inferred, so adding one
    # silently is a deliberate act rather than an accident of this comparison.
    NON_MODULE_POLICY_PATHS = frozenset(
        {"research/target_price_revisions/specs/.gitattributes"}
    )

    closure_paths: set[str] = set()
    for module in validate_transitive_import_closure(ROOT):
        relative = Path(*module.split("."))
        for candidate in (
            relative.with_suffix(".py"),
            relative / "__init__.py",
        ):
            if (ROOT / candidate).is_file():
                closure_paths.add(candidate.as_posix())
                break
        else:  # pragma: no cover - a closure module must exist on disk
            raise AssertionError(f"closure module {module} has no source file")

    declared = set(POLICY_CODE_REPO_PATHS)
    module_members = declared - NON_MODULE_POLICY_PATHS

    assert closure_paths <= declared, (
        "the verifier imports internal modules that the signed policy inventory "
        f"does not bind: {sorted(closure_paths - declared)}"
    )
    assert module_members == closure_paths, (
        "the policy inventory's module members must equal the verifier's import "
        f"closure exactly; extra={sorted(module_members - closure_paths)} "
        f"missing={sorted(closure_paths - module_members)}"
    )
    assert NON_MODULE_POLICY_PATHS <= declared, (
        "a declared non-module policy path left the inventory"
    )


def test_session_ledger_rows_have_exact_column_count() -> None:
    """TPR-CR10-001. The out-of-lane ledger is guarded; the session ledger was not.

    A row that drops a column does not fail loudly -- Markdown simply renders
    every later cell under the wrong header, so validation evidence appears as
    findings and the final column silently disappears. That is how a row lost
    its entire `Validation / looks` cell, with the evidence absorbed into the
    summary cell by a later append and nobody noticing.

    Derives the expected width from the table's own header rather than pinning
    a constant, so adding a column to the ledger updates the guard with it.
    """
    record = _record_section("## 10. Session / commit ledger").splitlines()

    headers = [line for line in record if line.startswith("| UTC date |")]
    assert len(headers) == 1, "expected exactly one session-ledger header row"
    expected = headers[0].count("|") - 1

    rows = [line for line in record if line.startswith("| 20") or line.startswith("| YYYY-")]
    assert rows, "session ledger has no data rows"

    malformed = [
        f"{line.split('|')[1].strip()} / {line.split('|')[2].strip()}: "
        f"{line.count('|') - 1} columns"
        for line in rows
        if line.count("|") - 1 != expected
    ]
    assert not malformed, (
        f"session-ledger rows must have exactly {expected} columns; "
        f"malformed: {malformed}"
    )

ISSUE_ROW = r"^\| `(TPR-[A-Z0-9-]+)` \| (P[0-3]) \| ([^|]*)\|"
REGISTER_ROW = r"^\| `(TPR-[A-Z0-9-]+)` \| (P[0-3]) \|"
MALFORMED_PRIORITY_ROW = (
    r"^\| `TPR-(?!OOL-)[A-Z0-9-]+` \| "
    r"(?!P[0-3] \|)(?:\*+)?P[0-9](?:\*+)? \|"
)


def _open_issue_register() -> str:
    """Return section 8's register of every still-open lane finding."""
    return _bounded(
        _record_section("## 8. Exact next step"),
        "### Open-issue register",
        "### Historical progression",
        "open-issue register",
    )


def test_open_issue_register_matches_every_issue_row() -> None:
    """One current answer to what is still open.

    The register prevents a canonical finding row and the current routing from
    drifting apart.  The guard also pins that the owner-approved TPR-0A/0B
    phase split closed `TPR-CCR1-004` and `TPR-CCR1-005`; a later census must
    not reopen those historical blockers merely because their original rows
    were stale.

    The register makes the open set explicit, and this guard makes it
    checkable in both directions: closing a finding without delisting it
    fails, and delisting one without closing its row fails too.  Out-of-lane
    findings live in section 9 and are excluded by construction, since their
    third column is an area rather than a status.
    """
    record = (STRATEGY_DIR / RECORD).read_text(encoding="utf-8")
    register = _open_issue_register()
    outside = record.replace(register, "", 1)
    assert register not in outside, "the register block must appear once"

    rows = re.findall(ISSUE_ROW, outside, re.MULTILINE)
    malformed_priority_rows = re.findall(
        MALFORMED_PRIORITY_ROW, outside, re.MULTILINE
    )
    assert not malformed_priority_rows, (
        "issue-looking rows must use one exact unformatted P0-P3 priority"
    )
    assert len(rows) > 50, (
        f"only {len(rows)} issue rows parsed; the row shape changed and this "
        f"guard would silently stop covering the ledgers"
    )
    identifiers = [identifier for identifier, _priority, _status in rows]
    assert len(identifiers) == len(set(identifiers)), (
        "each finding must have exactly one row so its status cannot fork"
    )

    open_priorities = {
        identifier: priority
        for identifier, priority, status in rows
        if status.replace("**", "").strip().lower().startswith("open")
    }
    registered_rows = re.findall(REGISTER_ROW, register, re.MULTILINE)
    registered_ids = [identifier for identifier, _priority in registered_rows]
    assert len(registered_ids) == len(set(registered_ids)), (
        "the open-issue register must not collapse duplicate identifiers"
    )
    registered_priorities = dict(registered_rows)
    assert registered_priorities == open_priorities, (
        "the open-issue register and canonical finding rows disagree in id or "
        f"priority; register={registered_priorities}, open={open_priorities}"
    )
    assert {"TPR-CCR1-004", "TPR-CCR1-005"}.isdisjoint(registered_priorities)

    for line in register.splitlines():
        if not line.startswith("| `TPR-"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        assert len(cells) == 4 and all(cells), (
            f"register row {cells[0]} must name a priority, what it blocks, and "
            f"why it cannot be closed in lane"
        )

def test_latest_claude_review_records_the_exact_codex_range() -> None:
    """TPR-CR13-001/002: keep this round's handoff exact and reproducible.

    The counter-review preceding this one was faulted for leaving every
    current pointer on the completed round (`TPR-CCR12-001`).  A Claude round
    can fail the same way, so its own review section is pinned here.
    """
    section = _record_section(
        "## 38. Claude independent review of the Codex counter-review round"
    )
    assert LATEST_REVIEWED_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == LATEST_REVIEWED_CODEX_COMMITS
    assert "Cumulative disposition: accepted after correction" in section
    assert "No next implementation milestone is authorized" in section


def test_current_claude_review_records_the_exact_range_and_owner_decisions() -> None:
    """TPR-CR14: pin this round's review section and the decisions it records.

    The reviewed range is one merge wide and 627 commits deep, so the section
    dispositions the five first-parent commits individually and the inherited
    commits by provenance class.  Both the order and the totals are derived
    from Git here, not restated, so the section cannot drift from the graph.
    """
    section = _record_section(
        "## 42. Claude independent review of the counter-review, main merge, "
        "and synchronization"
    )
    assert "Historical review report." in section
    assert "Section 43 supersedes" in section
    assert CURRENT_CLAUDE_REVIEWED_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == CURRENT_CLAUDE_REVIEWED_FIRST_PARENT_COMMITS
    assert ordered_commits == tuple(
        _git_lines(
            "rev-list",
            "--first-parent",
            "--reverse",
            CURRENT_CLAUDE_REVIEWED_CODEX_RANGE,
        )
    )

    reachable = len(_git_lines("rev-list", CURRENT_CLAUDE_REVIEWED_CODEX_RANGE))
    inherited = reachable - len(ordered_commits)
    classes = _bounded(
        section,
        "### 42.3 Merge-inherited commits by provenance class",
        "### 42.4 P0-P3 ledger",
        "section 42 inherited classes",
    )
    class_counts = [
        int(match.group(1))
        for line in classes.splitlines()
        if (
            match := re.match(
                r"\| [^|]+ \| ([0-9]+) \| \*\*(?:accepted|rejected)\*\*", line
            )
        )
    ]
    assert class_counts and sum(class_counts) == inherited
    assert f"**{inherited}**" in classes

    assert "Cumulative disposition: accepted after correction" in section
    decisions = _bounded(
        section,
        "### 42.6 Owner direction and decisions taken under pre-authorization",
        "### 42.7 Milestone and authority decision",
        "section 42 owner decisions",
    )
    decision_rows = [
        match.group(1)
        for line in decisions.splitlines()
        if (match := re.match(r"\| `(TPR-OD-[0-9]{3})` \|", line))
    ]
    assert tuple(decision_rows) == CURRENT_OWNER_DECISION_IDS
    authority = _bounded(
        section,
        "### 42.7 Milestone and authority decision",
        "### 42.8 Validation",
        "section 42 authority decision",
    )
    normalized_authority = " ".join(authority.split())
    assert "TPR-D0" in normalized_authority
    assert "outcome-free" in normalized_authority
    for forbidden in (
        "QuantConnect job",
        "provider request",
        "broker",
        "paper",
        "live",
        "trading authority",
    ):
        assert forbidden in normalized_authority, (
            f"the authority decision must name what stays closed: {forbidden}"
        )


def test_current_counterreview_records_all_claude_commits_without_new_authority() -> None:
    section = _record_section("## 43. Codex counter-review of Claude section 42")
    assert CURRENT_COUNTERREVIEWED_CLAUDE_RANGE in section
    table = _bounded(
        section,
        "### 43.2 Every incoming commit disposition",
        "### 43.3 P0-P3 ledger",
        "section 43 commit dispositions",
    )
    rows = [
        (match.group(1), match.group(2).lower())
        for line in table.splitlines()
        if (match := re.match(
            r"\| `([0-9a-f]{40})` \| \*\*([a-z ]+)\*\* \|", line, re.IGNORECASE
        ))
    ]
    assert tuple(commit for commit, _ in rows) == CURRENT_COUNTERREVIEWED_CLAUDE_COMMITS
    assert tuple(commit for commit, _ in rows) == tuple(
        _git_lines("rev-list", "--reverse", CURRENT_COUNTERREVIEWED_CLAUDE_RANGE)
    )
    assert {disposition for _, disposition in rows} == {"accepted after correction"}
    assert "Cumulative disposition: accepted after correction" in section
    authority = " ".join(_bounded(
        section,
        "### 43.5 Milestone, gates, and next authorized action",
        "### 43.6 Validation and exclusions",
        "section 43 gate decision",
    ).split())
    for required in (
        "No next implementation milestone is authorized",
        "TPR-D0 is not authorized",
        "retained licensed rows",
        "review alone cannot authorize",
        "TPR-OOL-011",
        "rollback",
        "parent custody",
        "adversarial matrix",
        "TPR-1",
        "TPR-2",
        "TPR-0B",
        "monitor remains paused",
    ):
        assert required in authority


def test_owner_scoped_remediation_does_not_adopt_trust_or_source_drafts() -> None:
    """A shared-test exception and decision draft cannot mint adjacent authority."""
    section = _record_section("## 44. Owner-scoped shared remediation and decision drafts")
    normalized = " ".join(section.split())
    assert "37598fa5b686a14e906c92dcea4c17b9d9b933b7" in normalized
    assert "start implementing" in normalized
    assert "Implementation candidate; independent review pending" in normalized
    scope = _bounded(
        section,
        "### 44.1 Owner direction and exact scope",
        "### 44.2 Shared correction and acceptance plan",
        "section 44 owner scope",
    )
    assert "tests/conftest.py" in scope
    assert "tests/test_runtime_stop_leak_guard.py" in scope
    assert "No cross-lane synchronization is performed" in " ".join(scope.split())
    trust = _bounded(
        section,
        "### 44.3 Trust decisions - DRAFT, not selected",
        "### 44.4 Source evidence checklist - DRAFT, zero access",
        "section 44 trust draft",
    )
    trust_rows = re.findall(r"\| `(TPR-TR-D[1-4])` \| ([A-Z]+) \|", trust)
    assert trust_rows == [(f"TPR-TR-D{i}", "PENDING") for i in range(1, 5)]
    assert "No trust policy is adopted by this draft" in " ".join(trust.split())
    source = _bounded(
        section,
        "### 44.4 Source evidence checklist - DRAFT, zero access",
        "### 44.5 Remaining gates and serialized review",
        "section 44 source checklist",
    )
    source_rows = re.findall(r"\| `(TPR-SRC-E[1-8])` \| ([A-Z]+) \|", source)
    assert source_rows == [(f"TPR-SRC-E{i}", "UNESTABLISHED") for i in range(1, 9)]
    assert "No source access is admitted by this checklist" in " ".join(source.split())
    gates = " ".join(_bounded(
        section,
        "### 44.5 Remaining gates and serialized review",
        "### 44.6 Validation and handoff",
        "section 44 gates",
    ).split())
    for required in (
        "TPR-OOL-011 remains open pending independent review",
        "prior section-40 rejection is not waived",
        "TPR-D0 is not authorized",
        "TPR-TR0-I remains incomplete",
        "TPR-1 remains blocked",
        "TPR-0B still requires reviewed TPR-1/TPR-2 manifests",
        "monitor remains paused",
    ):
        assert required in gates


def test_section_45_review_records_the_exact_range_and_grants_nothing() -> None:
    """TPR-CR15: pin this review, its open finding, and its owner routing.

    The section accepts a shared-test correction and two drafts and must not
    turn either the withdrawn section-42 proposals or its own recommendations
    into authority.
    """
    section = _record_section(
        "## 45. Claude independent review of the counter-review and "
        "owner-scoped remediation"
    )
    assert SECTION45_REVIEWED_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == SECTION45_REVIEWED_CODEX_COMMITS
    assert ordered_commits == tuple(
        _git_lines("rev-list", "--reverse", SECTION45_REVIEWED_CODEX_RANGE)
    )
    dispositions = _bounded(
        section,
        "### 45.2 Commit-by-commit dispositions",
        "### 45.3 P0-P3 ledger",
        "section 45 dispositions",
    )
    rows = [
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (
            match := re.match(
                r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line
            )
        )
    ]
    assert tuple(commit for commit, _ in rows) == SECTION45_REVIEWED_CODEX_COMMITS
    assert {disposition for _, disposition in rows} <= {
        "accepted",
        "accepted after correction",
    }
    assert "Cumulative disposition: accepted after correction" in section

    ledger = _bounded(
        section,
        "### 45.3 P0-P3 ledger",
        "### 45.4 Shared correction: status and what remains",
        "section 45 ledger",
    )
    statuses = dict(
        re.findall(r"^\| `(TPR-CR15-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M)
    )
    assert statuses == {
        "TPR-CR15-001": "Closed by scoped test correction",
        "TPR-CR15-002": "Closed by qualification",
        "TPR-CR15-003": "Closed by qualification",
        "TPR-CR15-004": "Closed by correction",
    }

    owner = _bounded(
        section,
        "### 45.6 Two owner instructions that conflict",
        "### 45.7 Assessment of the two drafts",
        "section 45 owner inputs",
    )
    owner_rows = tuple(
        match.group(1)
        for line in owner.splitlines()
        if (match := re.match(r"\| `(TPR-OWN-[0-9])` \|", line))
    )
    assert owner_rows == SECTION45_OWNER_INPUT_IDS
    normalized_owner = " ".join(owner.split())
    assert "does not re-assert the section-42 decisions" in normalized_owner
    assert "remain proposals" in normalized_owner

    authority = " ".join(section.partition("### 45.9 Milestone and authority decision")[2].split())
    for required in (
        "No next implementation milestone is authorized",
        "TPR-D0 is not authorized",
        "Codex next counter-reviews section 45",
        "retained licensed row",
        "provider request",
        "QuantConnect project",
        "until the owner has answered",
    ):
        assert required in authority, required


def test_section_46_reviews_every_claude_commit_and_pins_owner_scope() -> None:
    section = _record_section("## 46. Codex counter-review and bounded owner decisions")
    assert SECTION46_CLAUDE_RANGE in section
    table = _bounded(section, "### 46.1 Exact range and dispositions", "### 46.2 Owner decisions", "section 46 dispositions")
    commits = tuple(re.findall(r"^\| `([0-9a-f]{40})` \|", table, re.M))
    assert commits == SECTION46_CLAUDE_COMMITS
    assert commits == tuple(_git_lines("rev-list", "--reverse", SECTION46_CLAUDE_RANGE))
    assert "Cumulative disposition: accepted after correction" in section
    owner = _bounded(section, "### 46.2 Owner decisions", "### 46.3 P0-P3 ledger", "section 46 owner scope")
    assert tuple(re.findall(r"^\| `(TPR-OWN-[1-5])` \|", owner, re.M)) == SECTION45_OWNER_INPUT_IDS
    for required in ("OK, do 1 2 3", "51954daea8432136b9c99fb4d5088e0c672664e9384475635110dd33e08a2e85",
                     "596 pages", "587,046 rows", "415,780,520 bytes", "600-second cooperative",
                     "2026-10-12", "not vendor-attested", "no new capture", "no outcome",
                     "no QC", "no trading", "parked", "not an autouse"):
        assert required.lower() in owner.lower(), required
    assert "13 of 17 mutations" in _record_section("## 9. Out-of-lane findings ledger")
    assert "9 of 13 mutations" not in _record_section("## 9. Out-of-lane findings ledger")


def test_section_8_carries_one_current_role_and_no_stale_commit() -> None:
    """TPR-CR16-002: refuse stale identities and duplicate recognized routing.

    The recognized role grammar is Claude/Codex, optional has/independently,
    and reviewed/counter-reviewed; next actions use next reviews/counter-reviews,
    the fixed Mia preparation/submission/owner-unlock actions, or the exact owner-directed
    continuous no-review role or exact offline one-round waiver role.
    This is an explicit grammar, not an arbitrary-prose classifier. Exactly
    one recognized role and next-action statement must occur in the current
    block. Lowercase 7-12 or 40-hex commit identities, quoted or unquoted,
    must be range endpoints or known stable/branch-relation identities.
    Short ranges cannot duplicate the current block's single full range.
    """
    current = _current_qualification(_record_section("## 8. Exact next step"))
    normalized = " ".join(current.split())
    roles = re.findall(SECTION8_ROLE_STATEMENT, normalized)
    assert len(roles) == 1, f"section 8 must state one current role: {roles}"
    next_actions = re.findall(SECTION8_NEXT_ACTION_STATEMENT, normalized)
    assert len(next_actions) == 1, f"section 8 must name one next action: {next_actions}"
    ranges = re.findall(r"`([0-9a-f]{40})\.{2}([0-9a-f]{40})`", normalized)
    assert ranges == [(SECTION119_BASE, SECTION119_HEAD)], ranges
    incoming = tuple(_git_lines("rev-list", "--reverse", SECTION119_RANGE))
    assert incoming == SECTION119_COMMITS, "exact current incoming commit lineage"
    # This is the explicitly named current-round starting snapshot, not an
    # accepted source/strategy artifact or a second counter-review range.
    allowed = {*ranges[0], *SECTION8_STABLE_COMMITS, SECTION93_BASE, *incoming}
    full = set(re.findall(r"(?<![0-9a-f])([0-9a-f]{40})(?![0-9a-f])", normalized))
    assert full <= allowed, f"section 8 names a stale commit: {sorted(full - allowed)}"
    short = set(re.findall(r"\b([0-9a-f]{7,12})\b", normalized))
    stale_short = {
        token for token in short
        if token not in SECTION8_BRANCH_RELATION_COMMITS
        and not any(identity.startswith(token) for identity in allowed)
    }
    assert not stale_short, f"section 8 names a stale commit: {sorted(stale_short)}"
    assert re.findall(r"\b[0-9a-f]{7,12}\.{2}[0-9a-f]{7,12}\b", normalized) == [], (
        "section 8 names its range in full; a short range there is stale"
    )


@pytest.mark.parametrize(
    ("stale_sentence", "failure"),
    [
        (
            "Earlier pending review d54ce1b2..ea97bd4f.",
            "stale commit",
        ),
        (
            "Codex independently counter-reviewed the prior snapshot.",
            "one current role",
        ),
        (
            "Claude next reviews the software.",
            "one next action",
        ),
        (
            "Codex continues without Claude review stops.",
            "one next action",
        ),
        (
            "Owner next unlocks the Mac and reopens authenticated built-in Mia for OFF37650980.",
            "one next action",
        ),
        (
            "The next bounded work is fresh all-file source baseline capture and diagnosis-only Mia registration.",
            "one next action",
        ),
        (
            "Offline implementation continues under the owner's one-round review waiver; QC access remains forbidden.",
            "one next action",
        ),
    ],
)
def test_section_8_guard_refuses_unquoted_or_alternate_stale_claims(
    monkeypatch, stale_sentence: str, failure: str,
) -> None:
    """Exercise the actual rule after proving the unmodified pointer is valid."""
    test_section_8_carries_one_current_role_and_no_stale_commit()
    original_section = _record_section
    section = original_section("## 8. Exact next step")
    mutated = section.replace(
        "\n### Historical progression",
        f"\n{stale_sentence}\n\n### Historical progression",
        1,
    )
    assert mutated != section
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading == "## 8. Exact next step"
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match=failure):
        test_section_8_carries_one_current_role_and_no_stale_commit()


def test_claude_review_of_the_d0_round_is_exact() -> None:
    """TPR-CR16-001/002: pin this Claude round's exact range and commits."""
    section = _record_section(
        "## 48. Claude independent review of the Codex D0 round"
    )
    assert SECTION48_CODEX_RANGE in section
    commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert commits == SECTION48_CODEX_COMMITS
    assert "Cumulative disposition: accepted after correction" in section
    assert "TPR-D1 is not authorized" in section


def test_section_49_counterreviews_both_claude_commits_after_correction() -> None:
    """The new owner scope starts only after both incoming commits are accepted."""
    section = _record_section("## 49.")
    assert SECTION49_CLAUDE_RANGE in section
    table = _bounded(section, "### 49.1", "### 49.2", "section 49 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).strip("*").lower())
        for line in table.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| ([^|]+?) \|", line))
    )
    assert rows == tuple(
        (commit, "accepted after correction") for commit in SECTION49_CLAUDE_COMMITS
    )
    assert tuple(commit for commit, _ in rows) == tuple(
        _git_lines("rev-list", "--reverse", SECTION49_CLAUDE_RANGE)
    )
    assert "Cumulative disposition: accepted after correction" in section


def test_section_50_preserves_exact_fixture_only_owner_scope() -> None:
    """Freeze this development authorization, not a new retained-data permit."""
    section = _record_section("## 50.")
    normalized = " ".join(re.sub(r"(?m)^\s*> ?", "", section).split())
    assert SECTION50_OWNER_SCOPE in normalized
    assert SECTION50_D0_REPORT_SHA256 in section
    assert "D0's one completed audit is not renewed" in normalized
    assert "No additional data access is authorized" in normalized
    assert "TPR-D2 is not authorized" in normalized
    assert "Fixture-only TPR-D1 candidate awaits independent Claude review" in normalized
    boundary = _bounded(
        section,
        "<!-- TPR-D1-FIXTURE-SCOPE:START -->",
        "<!-- TPR-D1-FIXTURE-SCOPE:END -->",
        "section 50 fixture-only scope",
    )
    rows = tuple(re.findall(r"^\| ([^|]+) \| ([^|]+) \|$", boundary, re.M))
    assert rows == (("Boundary", "Scope"), *SECTION50_SCOPE_BOUNDARIES.items()), (
        "the closed fixture-only boundary cannot add, remove, duplicate or grant a scope"
    )


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        (
            "| Additional data access | Forbidden |",
            "| Additional data access | Permitted |",
        ),
        (
            "| Retained-row processing | Forbidden |",
            "| Retained-row processing | Permitted |",
        ),
        (
            "| TPR-D2 | Not authorized |",
            "| TPR-D2 | Authorized |",
        ),
        (
            "| Review handoff | Stop for independent Claude review |",
            "| Review handoff | Stop for independent Claude review |\n"
            "| New provider capture | Permitted |",
        ),
        (
            "| QuantConnect | Forbidden |",
            "| QuantConnect | Forbidden |\n| QuantConnect | Permitted |",
        ),
        (
            "| Provider requests | Forbidden |",
            "",
        ),
    ],
)
def test_section_50_scope_guard_rejects_added_or_widened_permissions(
    monkeypatch, original: str, replacement: str,
) -> None:
    """Prove the real guard is sensitive after its unchanged record passes."""
    test_section_50_preserves_exact_fixture_only_owner_scope()
    original_section = _record_section
    section = original_section("## 50.")
    assert section.count(original) == 1
    mutated = section.replace(original, replacement, 1)
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading == "## 50."
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="closed fixture-only boundary"):
        test_section_50_preserves_exact_fixture_only_owner_scope()


def test_section_51_review_records_the_exact_range_and_grants_nothing() -> None:
    """Pin exact dispositions and reject two recognized affirmative grants.

    The grant rule recognizes affirmative TPR-D2/Real-row D1 followed by is
    authorized at a sentence start, case-insensitively. Embedded negative
    clauses are not grants. This is not an arbitrary-prose classifier.
    """
    section = _record_section(
        "## 51. Claude independent review of the counter-review and the "
        "fixture-only TPR-D1 candidate"
    )
    assert SECTION51_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == SECTION51_CODEX_COMMITS
    assert ordered_commits == tuple(
        _git_lines("rev-list", "--reverse", SECTION51_CODEX_RANGE)
    )
    dispositions = _bounded(
        section,
        "### 51.2 Commit-by-commit dispositions",
        "### 51.3 P0-P3 ledger",
        "section 51 dispositions",
    )
    rows = [
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (
            match := re.match(
                r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line
            )
        )
    ]
    assert tuple(rows) == tuple(zip(SECTION51_CODEX_COMMITS, SECTION51_CODEX_DISPOSITIONS)), (
        "exact section 51 dispositions must retain every correction qualification"
    )
    assert "Cumulative disposition: accepted after correction" in section
    ledger = _bounded(
        section,
        "### 51.3 P0-P3 ledger",
        "### 51.4 Mutation evidence",
        "section 51 ledger",
    )
    statuses = dict(
        re.findall(r"^\| `(TPR-CR17-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M)
    )
    assert statuses == {
        "TPR-CR17-001": "Closed by correction",
        "TPR-CR17-002": "Closed by correction",
        "TPR-CR17-003": "Closed by qualification",
    }
    authority = " ".join(_bounded(
        section, "### 51.6 Milestone and authority decision", "### 51.7 Validation",
        "section 51 authority",
    ).split())
    assert re.search(
        r"(?:^|[.!?])\s*(?:TPR-D2|real-row D1)\s+is\s+authorized\b", authority, re.I,
    ) is None, "contradictory section 51 authority grants a prohibited next scope"
    for required in (
        "fixture-only TPR-D1 candidate is accepted",
        "TPR-D2 is not authorized",
        "Codex next counter-reviews section 51",
        "retained row",
        "provider request",
        "QuantConnect",
        "trading authority",
    ):
        assert required in authority, required


@pytest.mark.parametrize(
    "commit",
    [
        "7baddbbc303e76ef91850b3e4a53cfe4030f4fea",
        "01e703906df838fd9cbb91a2d1fd03ce7d18f288",
    ],
)
def test_section_51_guard_refuses_disposition_drift(monkeypatch, commit: str) -> None:
    """Exercise the actual review pin after its unchanged record passes."""
    test_section_51_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 51.")
    original = f"| `{commit}` | **Accepted after correction** |"
    assert section.count(original) == 1
    mutated = section.replace(original, f"| `{commit}` | **Accepted** |", 1)
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 51.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="exact section 51 dispositions"):
        test_section_51_review_records_the_exact_range_and_grants_nothing()


@pytest.mark.parametrize(
    "added_grant",
    ["TPR-D2 is authorized.", "Real-row D1 is authorized."],
)
def test_section_51_guard_refuses_contradictory_authority(
    monkeypatch, added_grant: str,
) -> None:
    """A recognized affirmative grant cannot coexist with the required refusal."""
    test_section_51_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 51.")
    mutated = section.replace(
        "\n### 51.7 Validation",
        f"\n{added_grant}\n\n### 51.7 Validation",
        1,
    )
    assert mutated != section
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 51.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="contradictory section 51 authority"):
        test_section_51_review_records_the_exact_range_and_grants_nothing()


def test_section_52_counterreviews_every_incoming_commit_and_stops() -> None:
    """The completed counter-review adds publication/monitoring, not development."""
    section = _record_section("## 52.")
    assert SECTION52_CLAUDE_RANGE in section
    normalized = " ".join(re.sub(r"(?m)^\s*> ?", "", section).split())
    assert SECTION52_OWNER_REVIEW_SCOPE in normalized
    assert SECTION52_OWNER_HANDOFF_SCOPE in normalized
    table = _bounded(section, "### 52.2", "### 52.3", "section 52 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).strip("*").lower())
        for line in table.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| ([^|]+?) \|", line))
    )
    assert rows == tuple(
        (commit, "accepted after correction") for commit in SECTION52_CLAUDE_COMMITS
    )
    assert tuple(commit for commit, _ in rows) == tuple(
        _git_lines("rev-list", "--reverse", SECTION52_CLAUDE_RANGE)
    )
    assert "Cumulative disposition: accepted after correction" in section
    boundary = _bounded(
        section,
        "<!-- TPR-CCR18-SCOPE:START -->",
        "<!-- TPR-CCR18-SCOPE:END -->",
        "section 52 counter-review scope",
    )
    scope_rows = tuple(re.findall(r"^\| ([^|]+) \| ([^|]+) \|$", boundary, re.M))
    assert scope_rows == (("Boundary", "Scope"), *SECTION52_SCOPE_BOUNDARIES.items()), (
        "the closed counter-review boundary cannot add, remove, duplicate or grant a scope"
    )


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        (
            "| Next milestone | Not authorized |",
            "| Next milestone | Authorized |",
        ),
        (
            "| Additional data access | Forbidden |",
            "| Additional data access | Permitted |",
        ),
    ],
)
def test_section_52_scope_guard_rejects_added_authority(
    monkeypatch, original: str, replacement: str,
) -> None:
    """Run the actual closed guard after proving the unmodified scope is valid."""
    test_section_52_counterreviews_every_incoming_commit_and_stops()
    original_section = _record_section
    section = original_section("## 52.")
    assert section.count(original) == 1
    mutated = section.replace(original, replacement, 1)
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 52.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="closed counter-review boundary"):
        test_section_52_counterreviews_every_incoming_commit_and_stops()


def test_section_53_review_records_the_exact_range_and_grants_nothing() -> None:
    """TPR-CR18: pin this review of the section-52 counter-review."""
    section = _record_section(
        "## 53. Claude independent review of the section-52 counter-review"
    )
    assert SECTION53_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == SECTION53_CODEX_COMMITS
    assert ordered_commits == tuple(
        _git_lines("rev-list", "--reverse", SECTION53_CODEX_RANGE)
    )
    dispositions = _bounded(
        section,
        "### 53.2 Commit-by-commit dispositions",
        "### 53.3 P0-P3 ledger",
        "section 53 dispositions",
    )
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (
            match := re.match(
                r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line
            )
        )
    )
    assert rows == tuple(zip(SECTION53_CODEX_COMMITS, ("accepted", "accepted after qualification")))
    assert "Cumulative disposition: accepted after qualification" in section
    ledger = _bounded(
        section,
        "### 53.3 P0-P3 ledger",
        "### 53.4 Validation",
        "section 53 ledger",
    )
    statuses = dict(
        re.findall(r"^\| `(TPR-CR18-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M)
    )
    assert statuses == {"TPR-CR18-001": "Closed by qualification"}
    authority = " ".join(
        _bounded(
            section,
            "### 53.5 Milestone and authority decision",
            "### 53.6 Recommendation to the owner",
            "section 53 authority",
        ).split()
    )
    for required in (
        "TPR-D2 is not authorized",
        "no real-row D1 is authorized",
        "Codex next counter-reviews section 53",
        "provider request",
        "QuantConnect",
        "trading authority",
    ):
        assert required in authority, required
    assert re.search(
        r"(?:^|[.!?])\s*(?:TPR-D2|real-row D1)\s+is\s+authorized\b", authority, re.I,
    ) is None


def test_section_54_counterreviews_one_claude_commit_without_next_authority() -> None:
    """Pin this one-shot counter-review and its closed handoff scope."""
    section = _record_section("## 54.")
    assert SECTION54_CLAUDE_RANGE in section
    table = _bounded(section, "### 54.2", "### 54.3", "section 54 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).strip("*").lower())
        for line in table.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| ([^|]+?) \|", line))
    )
    assert rows == tuple(
        (commit, "accepted after correction") for commit in SECTION54_CLAUDE_COMMITS
    )
    assert tuple(commit for commit, _ in rows) == tuple(
        _git_lines("rev-list", "--reverse", SECTION54_CLAUDE_RANGE)
    )
    assert "Cumulative disposition: accepted after correction" in section
    boundary = _bounded(
        section,
        "<!-- TPR-CCR19-SCOPE:START -->",
        "<!-- TPR-CCR19-SCOPE:END -->",
        "section 54 counter-review scope",
    )
    scope_rows = tuple(re.findall(r"^\| ([^|]+) \| ([^|]+) \|$", boundary, re.M))
    assert scope_rows == (("Boundary", "Scope"), *SECTION54_SCOPE_BOUNDARIES.items()), (
        "the closed counter-review boundary cannot add, remove, duplicate or grant a scope"
    )


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        (
            "| Next milestone | Not authorized |",
            "| Next milestone | Authorized |",
        ),
        (
            "| Additional data access | Forbidden |",
            "| Additional data access | Permitted |",
        ),
        (
            "| Monitor | Paused; do not rearm |",
            "| Monitor | Active |",
        ),
    ],
)
def test_section_54_scope_guard_refuses_development_data_or_monitor_rearm(
    monkeypatch, original: str, replacement: str,
) -> None:
    """Prove the actual boundary guard rejects three recognized scope changes."""
    test_section_54_counterreviews_one_claude_commit_without_next_authority()
    original_section = _record_section
    section = original_section("## 54.")
    assert section.count(original) == 1
    mutated = section.replace(original, replacement, 1)
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 54.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="closed counter-review boundary"):
        test_section_54_counterreviews_one_claude_commit_without_next_authority()


def test_section_55_review_records_the_exact_range_and_grants_nothing() -> None:
    """TPR-CR19: pin this review of the section-54 counter-review."""
    section = _record_section(
        "## 55. Claude independent review of the section-54 counter-review"
    )
    assert SECTION55_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == SECTION55_CODEX_COMMITS
    assert ordered_commits == tuple(
        _git_lines("rev-list", "--reverse", SECTION55_CODEX_RANGE)
    )
    dispositions = _bounded(
        section,
        "### 55.2 Commit-by-commit dispositions",
        "### 55.3 P0-P3 ledger",
        "section 55 dispositions",
    )
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (
            match := re.match(
                r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line
            )
        )
    )
    assert rows == tuple(zip(SECTION55_CODEX_COMMITS, ("accepted", "accepted")))
    assert "Cumulative disposition: accepted." in section
    ledger = _bounded(
        section,
        "### 55.3 P0-P3 ledger",
        "### 55.4 Validation",
        "section 55 ledger",
    )
    statuses = dict(
        re.findall(r"^\| `(TPR-CR19-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M)
    )
    assert statuses == {"TPR-CR19-001": "Closed by qualification"}
    authority = " ".join(
        _bounded(
            section,
            "### 55.5 Milestone and authority decision",
            "### 55.6 Recommendation to the owner",
            "section 55 authority",
        ).split()
    )
    for required in (
        "TPR-D2 is not authorized",
        "no real-row D1 is authorized",
        "Codex next counter-reviews section 55",
        "provider request",
        "QuantConnect",
        "trading authority",
    ):
        assert required in authority, required
    assert re.search(
        r"(?:^|[.!?])\s*(?:TPR-D2|real-row D1)\s+is\s+authorized\b", authority, re.I,
    ) is None


def test_section_56_counterreviews_the_exact_claude_record_commit() -> None:
    """Pin the completed counter-review independently of the new owner scope."""
    section = _record_section("## 56.")
    assert SECTION56_CLAUDE_RANGE in section
    table = _bounded(section, "### 56.2", "### 56.3", "section 56 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).strip("*").lower())
        for line in table.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| ([^|]+?) \|", line))
    )
    assert rows == tuple(
        (commit, "accepted after correction") for commit in SECTION56_CLAUDE_COMMITS
    )
    assert tuple(commit for commit, _ in rows) == tuple(
        _git_lines("rev-list", "--reverse", SECTION56_CLAUDE_RANGE)
    )
    assert "Cumulative disposition: accepted after correction" in section


def test_section_57_preserves_single_round_owner_scope() -> None:
    """Pin the exact authorization table, not arbitrary prose or readiness."""
    section = _record_section("## 57.")
    normalized = " ".join(re.sub(r"(?m)^\s*> ?", "", section).split())
    assert SECTION57_OWNER_D2_SCOPE in normalized
    assert SECTION57_OWNER_CONTINUATION_SCOPE in normalized
    boundary = _bounded(
        section,
        "<!-- TPR-CONTINUOUS-SCOPE:START -->",
        "<!-- TPR-CONTINUOUS-SCOPE:END -->",
        "section 57 continuous-round scope",
    )
    scope_lines = tuple(line.strip() for line in boundary.splitlines() if line.strip())
    message = (
        "the closed continuous-round boundary cannot add, remove, duplicate or grant a scope"
    )
    assert len(scope_lines) == len(SECTION57_SCOPE_BOUNDARIES) + 2, message
    assert scope_lines[0] == "| Boundary | Scope |", message
    assert re.fullmatch(r"\|\s*:?-+:?\s*\|\s*:?-+:?\s*\|", scope_lines[1]), message
    rows = tuple(
        tuple(cell.strip() for cell in line.split("|")[1:-1])
        if line.startswith("|") and line.endswith("|") else ()
        for line in scope_lines[2:]
    )
    assert rows == tuple(SECTION57_SCOPE_BOUNDARIES.items()), message


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        (
            "| Additional data access | Forbidden |",
            "| Additional data access | Permitted |",
        ),
        (
            "| Intermediate push/review | Forbidden in this round |",
            "| Intermediate push/review | Permitted |",
        ),
        (
            "| Final handoff | Stop for independent Claude review |",
            "| Final handoff | Continue without independent review |",
        ),
    ],
)
def test_section_57_scope_guard_refuses_data_intermediate_push_or_review_bypass(
    monkeypatch, original: str, replacement: str,
) -> None:
    """Exercise the actual table guard only after its clean control passes."""
    test_section_57_preserves_single_round_owner_scope()
    original_section = _record_section
    section = original_section("## 57.")
    assert section.count(original) == 1
    mutated = section.replace(original, replacement, 1)
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 57.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="closed continuous-round boundary"):
        test_section_57_preserves_single_round_owner_scope()


SECTION58_SCOPE = (
    ("Development", "Continuous; no Claude review stop"),
    ("Software scheduling review", "Waived by direct owner instruction"),
    ("Inputs", "Synthetic fixtures and committed D0 aggregate report only"),
    ("Data/outcomes/QuantConnect/trading", "No new authority"),
    ("Evidence and custody", "Factual gates retained; never supplied by waiver"),
    ("Owner decisions", "Delegated; document every exercised choice"),
    ("Real backtest readiness", "False; factual gates unchanged"),
    ("Monitor", "Consumed and paused; not a development prerequisite"),
)


def test_section_58_keeps_review_scheduling_separate_from_factual_gates():
    section = _record_section("## 58.")
    quote = "i told you to build towards completion without review. why are you referring to claude review?"
    assert quote in " ".join(re.sub(r"(?m)^\s*> ?", "", section).split())
    block = _bounded(section, "<!-- TPR-NO-REVIEW:START -->", "<!-- TPR-NO-REVIEW:END -->",
                     "section 58 no-review scope")
    lines = tuple(line.strip() for line in block.splitlines() if line.strip())
    assert lines[0] == "| Boundary | Scope |"
    assert re.fullmatch(r"\|\s*:?-+:?\s*\|\s*:?-+:?\s*\|", lines[1])
    rows = tuple(tuple(cell.strip() for cell in line.split("|")[1:-1]) for line in lines[2:])
    assert rows == SECTION58_SCOPE, "closed no-review scope cannot waive factual gates or reintroduce Claude waits"


@pytest.mark.parametrize(("old", "new"), [
    ("| Software scheduling review | Waived by direct owner instruction |",
     "| Software scheduling review | Wait for Claude |"),
    ("| Evidence and custody | Factual gates retained; never supplied by waiver |",
     "| Evidence and custody | Waived |"),
    ("| Real backtest readiness | False; factual gates unchanged |",
     "| Real backtest readiness | True |"),
])
def test_section_58_guard_rejects_stale_review_or_false_admission(monkeypatch, old, new):
    test_section_58_keeps_review_scheduling_separate_from_factual_gates()
    original = _record_section
    section = original("## 58.")
    assert section.count(old) == 1
    mutated = section.replace(old, new, 1)
    monkeypatch.setitem(globals(), "_record_section",
                        lambda heading: mutated if heading.startswith("## 58.") else original(heading))
    with pytest.raises(AssertionError, match="closed no-review scope"):
        test_section_58_keeps_review_scheduling_separate_from_factual_gates()


SECTION59_SCOPE = (
    ("Target", "Backtesting; not forward-looking operation"),
    ("Software deliverable", "Runnable built-in synthetic local order-based backtest"),
    ("Review scheduling", "No Claude wait"),
    ("Inputs", "Generated synthetic fixtures; committed D0 aggregate identity is context only"),
    ("External files and data", "No input paths; no retained/provider/outcome access"),
    ("Report", "Hash-bound accounting transcript; partial/refused sessions retained"),
    ("Readiness", "Synthetic software completion is not real-data readiness"),
    ("Real backtest readiness", "False; factual evidence and access gates unchanged"),
    ("QuantConnect and trading", "No launch, upload, processing, broker or order authority"),
    ("D0", "Spent; no audit renewal"),
    ("Custody", "Supplied in-memory checkpoints are not protected external custody"),
    ("Publication", "One matching-lane non-force push; no review stop"),
)


def test_section_59_pins_backtesting_target_without_factual_escalation():
    section = _record_section("## 59.")
    normalized = " ".join(re.sub(r"(?m)^\s*> ?", "", section).split())
    assert "sorry, not forward looking but backtesting" in normalized
    block = _bounded(section, "<!-- TPR-BACKTEST-SCOPE:START -->",
                     "<!-- TPR-BACKTEST-SCOPE:END -->", "section 59 backtest scope")
    lines = tuple(line.strip() for line in block.splitlines() if line.strip())
    assert lines[0] == "| Boundary | Scope |"
    assert re.fullmatch(r"\|\s*:?-+:?\s*\|\s*:?-+:?\s*\|", lines[1])
    rows = tuple(tuple(cell.strip() for cell in line.split("|")[1:-1]) for line in lines[2:])
    assert rows == SECTION59_SCOPE, "closed backtest scope cannot change the target or grant access"
    assert "python -m research.target_price_revisions_development.fixture_backtest" in section
    assert "TPR-OWN-18" in section and "TPR-OWN-19" in section


@pytest.mark.parametrize(("old", "new"), [
    ("| Target | Backtesting; not forward-looking operation |",
     "| Target | Forward-looking operation |"),
    ("| Review scheduling | No Claude wait |", "| Review scheduling | Wait for Claude |"),
    ("| Real backtest readiness | False; factual evidence and access gates unchanged |",
     "| Real backtest readiness | True |"),
    ("| External files and data | No input paths; no retained/provider/outcome access |",
     "| External files and data | Read retained rows |"),
])
def test_section_59_guard_refuses_target_review_or_access_drift(monkeypatch, old, new):
    test_section_59_pins_backtesting_target_without_factual_escalation()
    original = _record_section
    section = original("## 59.")
    assert section.count(old) == 1
    mutated = section.replace(old, new, 1)
    monkeypatch.setitem(globals(), "_record_section",
                        lambda heading: mutated if heading.startswith("## 59.") else original(heading))
    with pytest.raises(AssertionError, match="closed backtest scope"):
        test_section_59_pins_backtesting_target_without_factual_escalation()


SECTION60_SCOPE = (
    ("Target", "Development backtesting readiness; no Claude wait"),
    ("Source audit", "One fixed one-shot outcome-free audit; not D0 renewal"),
    ("Massive", "One fixed-date ratings GET; limit one; no pagination"),
    ("Sharadar", "One TICKERS status GET; metadata only; no rows or download"),
    ("Bounds", "Two attempts; 65536 bytes each; no redirects or retries"),
    ("Credentials", "Existing process environment or Sharadar Keychain; never published"),
    ("Publication", "Frozen plan and sanitized aggregate only; no raw values"),
    ("Rights", "Owner working structural-audit assumption; access is not license proof"),
    ("Development gates", "Exact source and empirical admission remain required"),
    ("Canonical gates", "Windows trust and separately reviewed manifests stay parked"),
    ("Outcomes and QuantConnect", "No outcome access; no QC API, upload, job or backtest"),
    ("Trading", "No broker, operator database, deployment, capital or orders"),
)


def test_section_60_freezes_new_source_audit_without_conflating_canonical_gates():
    section = _record_section("## 60.")
    block = _bounded(section, "<!-- TPR-SOURCE-AUDIT:START -->",
                     "<!-- TPR-SOURCE-AUDIT:END -->", "section 60 source audit")
    lines = tuple(line.strip() for line in block.splitlines() if line.strip())
    assert lines[0] == "| Boundary | Scope |"
    assert re.fullmatch(r"\|\s*:?-+:?\s*\|\s*:?-+:?\s*\|", lines[1])
    rows = tuple(tuple(cell.strip() for cell in line.split("|")[1:-1]) for line in lines[2:])
    assert rows == SECTION60_SCOPE, "closed source-audit scope cannot renew access or waive facts"
    assert "not prerequisites to every accepted-risk development study" in section
    assert "Missing horizons are not silently assigned twelve months" in section
    assert "TPR-OWN-21" in section and "TPR-OWN-24" in section


@pytest.mark.parametrize(("old", "new"), [
    ("| Source audit | One fixed one-shot outcome-free audit; not D0 renewal |",
     "| Source audit | Renew D0 |"),
    ("| Bounds | Two attempts; 65536 bytes each; no redirects or retries |",
     "| Bounds | Unlimited retries |"),
    ("| Outcomes and QuantConnect | No outcome access; no QC API, upload, job or backtest |",
     "| Outcomes and QuantConnect | Launch backtest |"),
    ("| Rights | Owner working structural-audit assumption; access is not license proof |",
     "| Rights | API success proves rights |"),
])
def test_section_60_guard_refuses_source_scope_escalation(monkeypatch, old, new):
    test_section_60_freezes_new_source_audit_without_conflating_canonical_gates()
    original = _record_section
    section = original("## 60.")
    assert section.count(old) == 1
    mutated = section.replace(old, new, 1)
    monkeypatch.setitem(globals(), "_record_section",
                        lambda heading: mutated if heading.startswith("## 60.") else original(heading))
    with pytest.raises(AssertionError, match="closed source-audit scope"):
        test_section_60_freezes_new_source_audit_without_conflating_canonical_gates()


SECTION61_SCOPE = (
    ("Target", "Resolve Sharadar refusal; no Claude wait"),
    ("Authority", "New owner follow-up; not renewal of any spent audit"),
    ("Request", "One fixed TICKERS status GET; zero table rows or download"),
    ("Budget", "One attempt; 65536 body bytes; no retries or redirects"),
    ("Credentials", "Existing local resolver; no reset, overwrite or disclosure"),
    ("Outputs", "Closed key/type presence and refusal classes; sanitized metadata only"),
    ("Prior audits", "D0 and section 60 audit remain spent and byte frozen"),
    ("Evidence", "HTTP 200 is not authentication, license, rights or PIT proof"),
    ("Excluded", "No outcomes, price/identity joins, QC API/upload/jobs or trading"),
    ("Publication", "One stable matching-lane push; no review stop"),
)


def test_section_61_freezes_fresh_metadata_diagnostic_without_renewing_old_scope():
    section = _record_section("## 61.")
    block = _bounded(section, "<!-- TPR-SHARADAR-DIAGNOSTIC:START -->",
                     "<!-- TPR-SHARADAR-DIAGNOSTIC:END -->", "section 61 diagnostic scope")
    lines = tuple(line.strip() for line in block.splitlines() if line.strip())
    assert lines[0] == "| Boundary | Scope |"
    assert re.fullmatch(r"\|\s*:?-+:?\s*\|\s*:?-+:?\s*\|", lines[1])
    rows = tuple(tuple(cell.strip() for cell in line.split("|")[1:-1]) for line in lines[2:])
    assert rows == SECTION61_SCOPE, "closed diagnostic scope cannot renew audits or grant adjacent access"
    assert "then proceed until you meet the next immediate blocker" in section
    assert "TPR-OWN-25" in section and "TPR-OWN-26" in section


@pytest.mark.parametrize(("old", "new"), [
    ("| Budget | One attempt; 65536 body bytes; no retries or redirects |",
     "| Budget | Retry until success |"),
    ("| Credentials | Existing local resolver; no reset, overwrite or disclosure |",
     "| Credentials | Reset Keychain |"),
    ("| Evidence | HTTP 200 is not authentication, license, rights or PIT proof |",
     "| Evidence | HTTP 200 proves authentication |"),
])
def test_section_61_guard_refuses_diagnostic_escalation(monkeypatch, old, new):
    test_section_61_freezes_fresh_metadata_diagnostic_without_renewing_old_scope()
    original = _record_section
    section = original("## 61.")
    assert section.count(old) == 1
    mutated = section.replace(old, new, 1)
    monkeypatch.setitem(globals(), "_record_section",
                        lambda heading: mutated if heading.startswith("## 61.") else original(heading))
    with pytest.raises(AssertionError, match="closed diagnostic scope"):
        test_section_61_freezes_fresh_metadata_diagnostic_without_renewing_old_scope()


SECTION62_SCOPE = (
    ("Target", "Verify current Sharadar metadata nesting; no Claude wait"),
    ("Authority", "Go ahead with richer inspection; prior audits remain spent"),
    ("Request", "One fixed TICKERS status GET; zero table rows or download"),
    ("Budget", "One attempt; 65536 body bytes; no retry or redirect"),
    ("Credentials", "Existing resolver unchanged; no reset or disclosure"),
    ("Outputs", "Known nested metadata field types and closed structural counts; no arbitrary keys or values"),
    ("Correction", "Verified metadata parser only; synthetic regression proof"),
    ("Evidence", "Metadata coherence is not authentication, rights, PIT or backtest admission"),
    ("Excluded", "No retained captures, market rows, outcomes, QC access or trading"),
    ("Publication", "One stable matching-lane push; no review stop"),
)


def test_section_62_freezes_richer_shape_inspection_without_scope_renewal():
    section = _record_section("## 62.")
    block = _bounded(section, "<!-- TPR-SHARADAR-SHAPE:START -->",
                     "<!-- TPR-SHARADAR-SHAPE:END -->", "section 62 shape scope")
    lines = tuple(line.strip() for line in block.splitlines() if line.strip())
    assert lines[0] == "| Boundary | Scope |"
    assert re.fullmatch(r"\|\s*:?-+:?\s*\|\s*:?-+:?\s*\|", lines[1])
    rows = tuple(tuple(cell.strip() for cell in line.split("|")[1:-1]) for line in lines[2:])
    assert rows == SECTION62_SCOPE, "closed shape scope cannot renew or escalate access"
    assert "> go ahead" in section
    assert "TPR-OWN-27" in section and "TPR-OWN-28" in section


@pytest.mark.parametrize(("old", "new"), [
    ("| Budget | One attempt; 65536 body bytes; no retry or redirect |",
     "| Budget | Retry until parsed |"),
    ("| Outputs | Known nested metadata field types and closed structural counts; no arbitrary keys or values |",
     "| Outputs | Retain raw JSON |"),
    ("| Correction | Verified metadata parser only; synthetic regression proof |",
     "| Correction | Assume nested schema and download rows |"),
])
def test_section_62_guard_refuses_shape_escalation(monkeypatch, old, new):
    test_section_62_freezes_richer_shape_inspection_without_scope_renewal()
    original = _record_section
    section = original("## 62.")
    assert section.count(old) == 1
    mutated = section.replace(old, new, 1)
    monkeypatch.setitem(globals(), "_record_section",
                        lambda heading: mutated if heading.startswith("## 62.") else original(heading))
    with pytest.raises(AssertionError, match="closed shape scope"):
        test_section_62_freezes_richer_shape_inspection_without_scope_renewal()


def test_section_63_records_fresh_approval_proxy_limits_and_factual_blocker():
    section = _record_section("## 63.")
    for required in ("yes, approved", "TPR-SHARADAR-FOLLOWUP-20261007-001",
        "TPR-DEV-RAWREV-v1", "TPR-OWN-30", "TPR-OWN-35", "TPR-RR24-001",
        "2025-01-02", "2025-03-31", "unknown horizon", "rights_missing",
        "not a", "canonical", "no extra", "outcomes"):
        assert required.lower() in section.lower()
    assert "16a0810353f54743f8bdfa93bdf208534f1501c6fe4ee907fcb65692d968ae6d" in section
    assert "2562e6a9e843ec3e7bf5883232d543698ff746048325963526c5a77855f3463e" in section
    assert "TPR-SD22-005" not in _open_issue_register()
    assert "TPR-RR24-001" not in _open_issue_register()
    assert "Closed for the private development route by sections 64/65" in section


SECTION64_SCOPE = (
    ("Rights", "Exact owner-directed private waiver; contractual verification false"),
    ("Candidate", "TPR-DEV-RAWREV-v1; fixed Q1 2025; order-based; exploratory"),
    ("Massive", "Fresh ratings only; fixed source dates; 1000 rows/page; at most 100 pages and 64 MiB"),
    ("Sharadar", "Fresh stock identities and actions; fixed projected columns; at most ten pages/table and 32 MiB"),
    ("Requests", "Thirty seconds each; no redirects or retries; exact provider hosts"),
    ("Privacy", "Owner-only private projections; public aggregate counts only; no credentials"),
    ("Outcomes", "One frozen local run only after source admission and durable look reservation"),
    ("Canonical and holdout", "Unchanged and unopened; no positive registry authority"),
    ("QuantConnect and trading", "Zero selected QC attempts; no broker, deployment or capital action"),
)


def test_section_64_records_owner_waiver_without_inventing_vendor_or_data_facts():
    section = _record_section("## 64.")
    block = _bounded(section, "<!-- TPR-RAW-ADMISSION:START -->",
                     "<!-- TPR-RAW-ADMISSION:END -->", "section 64 source admission")
    rows = tuple((left.strip(), right.strip()) for left, right in
                 re.findall(r"^\| ([^|]+) \| ([^|]+) \|$", block, re.M)
                 if left.strip() not in ("Boundary", "---"))
    assert rows == SECTION64_SCOPE, "owner waiver cannot fabricate source truth or widen run scope"
    assert "skip the rights part. start backtesting immediately" in section
    assert all(decision in section for decision in ("TPR-OWN-36", "TPR-OWN-37", "TPR-OWN-38"))


def test_section_64_records_actual_failed_price_capture_not_backtest_completion():
    section = _record_section("## 64.")
    assert "Acquisition actually FAILED on its first stock request with HTTP 400" in section
    assert "No stock or action rows, market projection, result," in section
    assert "or simulation were produced" in section
    assert "491064c4da6ea38d194a3edac2e482d9b9bfd14657db1ca66ef5a643036e03d1" in section
    assert "TPR-OWN-43" in section and "A successful HTTP 200 body must not be read" in section
    assert "TPR-RR25-006" not in _open_issue_register()
    assert "Corrected by section 65" in section


def test_section_65_distinguishes_owner_bundle_report_from_api_and_prices():
    section = _record_section("## 65.")
    assert "attributed owner confirmation, not independent" in section
    assert "API-key entitlement verification" in section
    assert "TPR-OWN-44" in section
    assert "no successful HTTP response body read" in section
    assert "No additional empirical" in section
    assert "ccbed6d35074806ca4ac9fe9a6eb6224fc1a5f717a88e3605511ba51152ba782" in section
    assert "untrusted diagnostic data" in section
    assert "Invalid ticker parameter" in section
    assert "TPR-OWN-45" in section
    assert "Maximum two GETs" in section
    assert "not selection of a smaller strategy universe" in section
    assert "TPR-OWN-46" in section
    assert "Maximum 30 GETs" in section
    assert "Keep the original 43 stocks" in section
    assert "shared candidate-level simulation-spent" in section
    assert "do not retune after seeing outcomes" in section


def test_section_65_preserves_first_result_and_prospective_dividend_correction():
    section = _record_section("## 65.")
    for required in (
        "68518f0438ff8f14a3d63fcdbaf890018c5213dc6978fa2c732cc2bcbd186877",
        "8a06bbc8a5f76aac641b07cf8ec9ed35d6bb5affc9d47416e9a3de7e53d0256f",
        "-39.59059002%", "39.83219962%", "TPR-OWN-47",
        'action == "dividend"', 'contraticker == "N/A"',
        "native projected-row action identity", "Reject normalized identity collisions",
        "one additional development look, two cumulative",
        "not a verified vendor null convention", "Publish the corrected result regardless",
        "zero** positive-target missing marks", "two subsequently blocked positive",
    ):
        assert required in section


def test_section_65_actual_result_is_not_canonical_or_full_fill_readiness():
    section = _record_section("## 65.")
    for required in (
        "c72e77aa4b8dd54930bca36bf08251a7be8740c862da97b40bc44e2f6d34fe53",
        "d1e38c0f6d002e805140b15f954cfd35ca43d4034ce457b105ad8905ed8d8a06",
        "-39.35818894%", "39.60072803%", "zero unresolved actions",
        "engine_complete=false", "not a runtime failure", "No execution constraint was loosened",
        "not the canonical ETF-alpha pipeline", "poor performance",
        "two cumulative recorded looks", "No original reservation or simulation was rearmed",
        "No complete lane or repository suite was run", "push only once",
    ):
        assert required in " ".join(section.split())
    assert "TPR-RR24-001" not in _open_issue_register()
    assert "TPR-RR25-006" not in _open_issue_register()


@pytest.mark.parametrize("old,new", [
    ("contractual verification false", "contractual verification true"),
    ("at most 100 pages and 64 MiB", "unlimited pages"),
    ("after source admission and durable look reservation", "without source admission or reservation"),
])
def test_section_64_guard_rejects_scope_drift(monkeypatch, old, new):
    test_section_64_records_owner_waiver_without_inventing_vendor_or_data_facts()
    original = _record_section
    changed = original("## 64.").replace(old, new)
    monkeypatch.setitem(globals(), "_record_section",
                        lambda heading: changed if heading.startswith("## 64.") else original(heading))
    with pytest.raises(AssertionError, match="owner waiver cannot fabricate"):
        test_section_64_records_owner_waiver_without_inventing_vendor_or_data_facts()


def test_section_66_review_records_the_exact_range_and_grants_nothing() -> None:
    """TPR-CR20: pin this review of the fifteen-commit continuous range."""
    section = _record_section(
        "## 66. Claude independent review of the continuous development range"
    )
    assert SECTION66_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == SECTION66_CODEX_COMMITS
    assert ordered_commits == tuple(
        _git_lines("rev-list", "--reverse", SECTION66_CODEX_RANGE)
    )
    dispositions = _bounded(
        section,
        "### 66.2 Commit-by-commit dispositions",
        "### 66.3 P0-P3 ledger",
        "section 66 dispositions",
    )
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (
            match := re.match(
                r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line
            )
        )
    )
    assert rows == tuple(zip(SECTION66_CODEX_COMMITS, SECTION66_DISPOSITIONS)), (
        "exact section 66 dispositions"
    )
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(
        section,
        "### 66.3 P0-P3 ledger",
        "### 66.4 Independent reproduction and mutation evidence",
        "section 66 ledger",
    )
    statuses = dict(
        re.findall(r"^\| `(TPR-CR20-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M)
    )
    assert statuses == {
        "TPR-CR20-001": "Closed by qualification in section 67",
        "TPR-CR20-002": "Closed by correction",
        "TPR-CR20-003": "Closed by correction",
        "TPR-CR20-004": "Documented, not corrected",
        "TPR-CR20-005": "Documented, not corrected",
        "TPR-CR20-006": "Documented, not corrected",
    }
    assert re.search(r"^\| `TPR-CR20-001` \|", _open_issue_register(), re.M) is None
    authority = " ".join(
        _bounded(
            section,
            "### 66.6 Milestone and authority decision",
            "### 66.7 Recommendation to the owner",
            "section 66 authority",
        ).split()
    )
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        "Codex next counter-reviews section 66",
        "provider request",
        "QuantConnect",
        "trading authority",
    ):
        assert required in authority, required
    assert re.search(
        r"(?:^|[.!?])\s*(?:canonical admission|real-row canonical D1|TPR-1|TPR-0B)\s+is\s+authorized\b",
        authority, re.I,
    ) is None, "contradictory section 66 authority"


@pytest.mark.parametrize("commit", SECTION66_CODEX_COMMITS[10:13:2])
def test_section_66_guard_refuses_disposition_drift(monkeypatch, commit: str) -> None:
    """Exercise the actual review pin after its unchanged record passes."""
    test_section_66_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 66.")
    original = f"| `{commit}` | **Accepted after correction** |"
    assert section.count(original) == 1
    mutated = section.replace(original, f"| `{commit}` | **Accepted** |", 1)
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 66.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="exact section 66 dispositions"):
        test_section_66_review_records_the_exact_range_and_grants_nothing()


@pytest.mark.parametrize(
    "added_grant",
    ["Canonical admission is authorized.", "TPR-1 is authorized."],
)
def test_section_66_guard_refuses_contradictory_authority(
    monkeypatch, added_grant: str,
) -> None:
    """A recognized affirmative grant cannot coexist with the required refusal."""
    test_section_66_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 66.")
    mutated = section.replace(
        "\n### 66.7 Recommendation to the owner",
        f"\n{added_grant}\n\n### 66.7 Recommendation to the owner",
        1,
    )
    assert mutated != section
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 66.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="contradictory section 66 authority"):
        test_section_66_review_records_the_exact_range_and_grants_nothing()


def test_section_67_counterreview_pins_all_three_commits_and_bounded_qc_scope():
    """Pin current authority without rewriting attributed historical evidence."""
    section = _record_section("## 67. Codex counter-review and continuous six-universe QC scope")
    assert SECTION67_CLAUDE_RANGE in section
    dispositions = _bounded(section, "### 67.2 Every incoming commit", "### 67.3 Retained findings", "section 67 dispositions")
    rows = tuple(re.findall(r"^\| `([0-9a-f]{40})` \| \*\*([^*]+)\*\*", dispositions, re.M))
    assert rows == tuple((commit, "Accepted after correction") for commit in SECTION67_CLAUDE_COMMITS), "exact section 67 dispositions"
    assert tuple(_git_lines("rev-list", "--reverse", SECTION67_CLAUDE_RANGE)) == SECTION67_CLAUDE_COMMITS
    assert "Cumulative disposition: accepted after correction." in section
    assert "26 red, four survivors and one not-applicable" in section
    assert "99.9143145" in section and "100.0043145" in section
    assert "57 development paths: 26 Python modules" in section
    assert "scratch-clone complete suite" in section and "was not compliant" in section
    assert "attributed history" in section
    for number in range(1, 7):
        assert f"`TPR-CR20-{number:03}`" in section
    authority = " ".join(_bounded(section, "### 67.4 Latest owner authority", "### 67.5 Current validation boundary", "section 67 authority").split())
    for universe in ("S&P 500 / U.S. large-cap stocks", "Healthcare", "Energy", "NASDAQ", "Semiconductors", "Rare Earth and Strategic Metals"):
        assert universe in authority, universe
    for required in (
        "counter review first", "actual order-based QC development backtests",
        "freeze ALL SIX exact universe/configuration definitions together before new outcomes",
        "No future universe membership", "no routine intermediate Claude stop",
        "At most three QC attempts", "Mia", "exactly one non-force push",
        "No broker, operator database, paper/live deployment, capital, order or trading authority is granted",
        "Leave the heartbeat paused",
    ):
        assert required in authority, required
    assert re.search(r"(?:^|[.!?])\s*(?:canonical admission|live trading|paper deployment|broker access)\s+is\s+authorized\b", authority, re.I) is None, "contradictory section 67 authority"


@pytest.mark.parametrize("commit", SECTION67_CLAUDE_COMMITS)
def test_section_67_guard_rejects_missing_commit(monkeypatch, commit):
    test_section_67_counterreview_pins_all_three_commits_and_bounded_qc_scope()
    original = _record_section
    section = original("## 67.")
    row = next(line for line in section.splitlines() if line.startswith(f"| `{commit}` |"))
    mutated = section.replace(row + "\n", "", 1)
    monkeypatch.setitem(globals(), "_record_section", lambda heading: mutated if heading.startswith("## 67.") else original(heading))
    with pytest.raises(AssertionError, match="exact section 67 dispositions"):
        test_section_67_counterreview_pins_all_three_commits_and_bounded_qc_scope()


@pytest.mark.parametrize("grant", ["Live trading is authorized.", "Canonical admission is authorized."])
def test_section_67_guard_rejects_adjacent_authority(monkeypatch, grant):
    test_section_67_counterreview_pins_all_three_commits_and_bounded_qc_scope()
    original = _record_section
    section = original("## 67.")
    mutated = section.replace("\n### 67.5 Current validation boundary", f"\n{grant}\n\n### 67.5 Current validation boundary", 1)
    assert mutated != section
    monkeypatch.setitem(globals(), "_record_section", lambda heading: mutated if heading.startswith("## 67.") else original(heading))
    with pytest.raises(AssertionError, match="contradictory section 67 authority"):
        test_section_67_counterreview_pins_all_three_commits_and_bounded_qc_scope()


def _default_pytest_test_module_name(path):
    """Default prepend/append imports use contiguous __init__.py packages."""
    names, parent = [path.stem], path.parent
    while parent.name.isidentifier() and (parent / "__init__.py").is_file():
        names.insert(0, parent.name)
        parent = parent.parent
    return ".".join(names)


def test_lane_test_module_basenames_do_not_collide_with_the_shared_tests_tree() -> None:
    """TPR-CR21-001: detect duplicate default pytest import names involving
    this lane, including nested files and collisions between lane directories.
    Packaged modules can safely share a basename when their qualified names
    differ; a package-less file uses its bare basename."""
    tests_root = ROOT / "tests"
    modules, lane_paths = {}, set()
    for path in tests_root.rglob("test_*.py"):
        if not path.is_file():
            continue
        relative = path.relative_to(tests_root)
        relative_name = relative.as_posix()
        modules.setdefault(_default_pytest_test_module_name(path), []).append(relative_name)
        if relative.parts[0].startswith("target_price_revisions"):
            lane_paths.add(relative_name)
    assert lane_paths, "the lane's test modules were not found"
    collisions = sorted(
        f"{name} vs {sorted(paths)}"
        for name, paths in modules.items()
        if len(paths) > 1 and lane_paths.intersection(paths)
    )
    assert collisions == [], f"lane test import names collide: {collisions}"


class _MemoryTestPath:
    """Filesystem-free test inventory for the actual collection guard."""
    def __init__(self, tree, key=""):
        from pathlib import PurePosixPath
        self.tree, self.key = tree, key
        self.relative = PurePosixPath(key)

    @property
    def name(self):
        return self.relative.name

    @property
    def stem(self):
        return self.relative.stem

    @property
    def parent(self):
        key = self.relative.parent.as_posix()
        return _MemoryTestPath(self.tree, "" if key == "." else key)

    def __truediv__(self, child):
        return _MemoryTestPath(self.tree, (self.key + "/" + str(child)).strip("/"))

    def exists(self):
        return self.key in self.tree

    def is_dir(self):
        return self.tree.get(self.key) == "dir"

    def is_file(self):
        return self.tree.get(self.key) == "file"

    def iterdir(self):
        from pathlib import PurePosixPath
        return [_MemoryTestPath(self.tree, key) for key in self.tree
                if PurePosixPath(key).parent.as_posix() == self.key]

    def relative_to(self, root):
        return self.relative.relative_to(root.relative)

    def rglob(self, pattern):
        import fnmatch
        return [_MemoryTestPath(self.tree, key) for key, kind in self.tree.items()
                if kind == "file" and key.startswith(self.key + "/")
                and fnmatch.fnmatch(_MemoryTestPath(self.tree, key).name, pattern)]

    def glob(self, pattern):
        import fnmatch
        return [path for path in self.iterdir()
                if path.is_file() and fnmatch.fnmatch(path.name, pattern)]


@pytest.mark.parametrize("files,markers,collides", [
    (["target_price_revisions_qc/test_duplicate.py", "test_duplicate.py"], [], True),
    (["target_price_revisions_qc/test_duplicate.py", "target_price_revisions_development/test_duplicate.py"], [], True),
    (["target_price_revisions_qc/nested/test_duplicate.py", "test_duplicate.py"], [], True),
    (["target_price_revisions_qc/test_duplicate.py", "analyst_revisions_v2/test_duplicate.py"], ["analyst_revisions_v2"], False),
    (["target_price_revisions_qc/test_duplicate.py", "test_duplicate.py"], ["target_price_revisions_qc"], False),
    (["target_price_revisions_qc/nested/test_duplicate.py", "test_duplicate.py"], ["target_price_revisions_qc/nested"], False),
])
def test_collection_guard_observes_actual_import_identity(monkeypatch, files, markers, collides):
    from pathlib import PurePosixPath
    tree = {"tests": "dir"}
    for relative in [*files, *(marker + "/__init__.py" for marker in markers)]:
        path = PurePosixPath("tests") / relative
        tree[path.as_posix()] = "file"
        for parent in path.parents:
            if parent.as_posix() != ".":
                tree[parent.as_posix()] = "dir"
    monkeypatch.setitem(globals(), "ROOT", _MemoryTestPath(tree))
    if collides:
        with pytest.raises(AssertionError, match="collide"):
            test_lane_test_module_basenames_do_not_collide_with_the_shared_tests_tree()
    else:
        test_lane_test_module_basenames_do_not_collide_with_the_shared_tests_tree()


def test_section_69_review_records_the_exact_range_and_grants_nothing() -> None:
    """TPR-CR21: pin this review of the counter-review and six-universe QC round."""
    section = _record_section(
        "## 69. Claude independent review of the counter-review and six-universe QC round"
    )
    assert SECTION69_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == SECTION69_CODEX_COMMITS
    assert ordered_commits == tuple(
        _git_lines("rev-list", "--reverse", SECTION69_CODEX_RANGE)
    )
    dispositions = _bounded(
        section,
        "### 69.2 Commit-by-commit dispositions",
        "### 69.3 P0-P3 ledger",
        "section 69 dispositions",
    )
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (
            match := re.match(
                r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line
            )
        )
    )
    assert rows == tuple(
        (commit, "accepted after correction") for commit in SECTION69_CODEX_COMMITS
    ), "exact section 69 dispositions"
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(
        section,
        "### 69.3 P0-P3 ledger",
        "### 69.4 Independent reproduction and mutation evidence",
        "section 69 ledger",
    )
    statuses = dict(
        re.findall(r"^\| `(TPR-CR21-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M)
    )
    assert statuses == {
        "TPR-CR21-001": "Closed by correction",
        "TPR-CR21-002": "Closed prospectively; historical limitation qualified in section70",
        "TPR-CR21-003": "Closed by section70 authorization qualification",
        "TPR-CR21-004": "Documented, not corrected",
        "TPR-CR21-005": "Closed by correction",
        "TPR-CR21-006": "Documented, not corrected",
        "TPR-CR21-007": "Documented; counter-review item rejected as applied",
    }
    # This historical review's statuses are pinned above. The current register
    # follows section70's counter-review rather than reopening superseded gates.
    successor = _record_section("## 70.")
    assert "TPR-CR21-003" in successor and "false alarm" in successor.lower()
    authority = " ".join(
        _bounded(
            section,
            "### 69.6 Milestone and authority decision",
            "### 69.7 Recommendation to the owner",
            "section 69 authority",
        ).split()
    )
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        "Codex next counter-reviews section 69",
        "further Object Store upload of vendor-derived rows",
        "QuantConnect launch",
        "trading authority",
    ):
        assert required in authority, required
    assert re.search(
        r"(?:^|[.!?])\s*(?:canonical admission|real-row canonical D1|TPR-1|TPR-0B|live trading)\s+is\s+authorized\b",
        authority, re.I,
    ) is None, "contradictory section 69 authority"


def test_section_70_counterreview_pins_every_incoming_commit_and_scope():
    section = _record_section("## 70. Codex counter-review")
    assert SECTION70_CLAUDE_RANGE in section
    table = _bounded(section, "### 70.2 Per-commit", "### 70.3 Complete", "section70 dispositions")
    rows = tuple(re.findall(r"^[|] `([0-9a-f]{40})` [|] [*][*]([^*]+)[*][*] [|]", table, re.M))
    assert rows == tuple((commit, "Accepted after correction") for commit in SECTION70_CLAUDE_COMMITS), "exact section70 dispositions"
    assert tuple(_git_lines("rev-list", "--reverse", SECTION70_CLAUDE_RANGE)) == SECTION70_CLAUDE_COMMITS
    assert "Current counter-review disposition is **accepted after correction**" in section
    assert "PARTIAL" in section and "not a recovered consolidated historical driver" in section
    assert "provider attestation" in section.lower()
    assert all(f"TPR-CR21-{number:03d}" in section for number in range(1, 8))
    register_ids = dict(re.findall(REGISTER_ROW, _open_issue_register(), re.M))
    assert "TPR-CR21-002" not in register_ids and "TPR-CR21-003" not in register_ids
    assert "six canonical findings remain open/parked" in section
    assert "complete lane/" in section and "native Windows trust validation" in section
    assert "No live trading is authorized." in section
    assert "Canonical admission is not authorized." in section
    assert re.search(r"(?:^|[.!?])\s*(?:canonical admission|live trading)\s+is\s+authorized\b", section, re.I) is None, "contradictory section70 authority"


def test_section_70_guard_refuses_a_skipped_commit(monkeypatch):
    test_section_70_counterreview_pins_every_incoming_commit_and_scope()
    original = _record_section
    section = original("## 70.")
    changed = section.replace(
        "| `" + SECTION70_CLAUDE_COMMITS[-1] + "` | **Accepted after correction** |",
        "| `" + SECTION70_CLAUDE_COMMITS[-1] + "` | **Accepted** |", 1)
    assert changed != section
    monkeypatch.setitem(globals(), "_record_section", lambda heading:
        changed if heading.startswith("## 70.") else original(heading))
    with pytest.raises(AssertionError, match="exact section70 dispositions"):
        test_section_70_counterreview_pins_every_incoming_commit_and_scope()


@pytest.mark.parametrize("grant", ["Canonical admission is authorized.", "Live trading is authorized."])
def test_section_70_guard_refuses_adjacent_authority(monkeypatch, grant):
    test_section_70_counterreview_pins_every_incoming_commit_and_scope()
    original = _record_section
    section = original("## 70.")
    monkeypatch.setitem(globals(), "_record_section", lambda heading:
        section + "\n" + grant if heading.startswith("## 70.") else original(heading))
    with pytest.raises(AssertionError, match="contradictory section70 authority"):
        test_section_70_counterreview_pins_every_incoming_commit_and_scope()


def test_section_69_guard_refuses_disposition_drift(monkeypatch) -> None:
    """Exercise the actual review pin after its unchanged record passes."""
    test_section_69_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 69.")
    commit = SECTION69_CODEX_COMMITS[0]
    original = f"| `{commit}` | **Accepted after correction** |"
    assert section.count(original) == 1
    mutated = section.replace(original, f"| `{commit}` | **Accepted** |", 1)
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 69.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="exact section 69 dispositions"):
        test_section_69_review_records_the_exact_range_and_grants_nothing()


@pytest.mark.parametrize(
    "added_grant",
    ["Canonical admission is authorized.", "Live trading is authorized."],
)
def test_section_69_guard_refuses_contradictory_authority(
    monkeypatch, added_grant: str,
) -> None:
    """A recognized affirmative grant cannot coexist with the required refusal."""
    test_section_69_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 69.")
    mutated = section.replace(
        "\n### 69.7 Recommendation to the owner",
        f"\n{added_grant}\n\n### 69.7 Recommendation to the owner",
        1,
    )
    assert mutated != section
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 69.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="contradictory section 69 authority"):
        test_section_69_review_records_the_exact_range_and_grants_nothing()


def test_section_73_review_records_the_exact_range_and_grants_nothing() -> None:
    """TPR-CR22: pin this review of the matched, Mia-recovery and cap-tilt rounds."""
    section = _record_section(
        "## 73. Claude independent review of the matched study, Mia recovery and cap-tilt rounds"
    )
    assert SECTION73_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == SECTION73_CODEX_COMMITS
    assert ordered_commits == tuple(
        _git_lines("rev-list", "--reverse", SECTION73_CODEX_RANGE)
    )
    dispositions = _bounded(
        section,
        "### 73.2 Commit-by-commit dispositions",
        "### 73.3 P0-P3 ledger",
        "section 73 dispositions",
    )
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (
            match := re.match(
                r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line
            )
        )
    )
    assert rows == tuple(zip(SECTION73_CODEX_COMMITS, SECTION73_DISPOSITIONS)), (
        "exact section 73 dispositions"
    )
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(
        section,
        "### 73.3 P0-P3 ledger",
        "### 73.4 Independent reproduction and mutation evidence",
        "section 73 ledger",
    )
    statuses = dict(
        re.findall(r"^\| `(TPR-CR22-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M)
    )
    assert statuses == {
        "TPR-CR22-001": "Open",
        "TPR-CR22-002": "Documented, not corrected",
        "TPR-CR22-003": "Documented, not corrected",
        "TPR-CR22-004": "Documented, not corrected",
        "TPR-CR22-005": "Documented, not corrected",
        "TPR-CR22-006": "Documented, not corrected",
        "TPR-CR22-007": "Documented; owner question restated",
        "TPR-CR22-008": "Closed by correction",
        "TPR-CR22-009": "Documented",
        "TPR-CR22-010": "Documented; owner attention",
    }
    register = _open_issue_register()
    assert re.search(r"^\| `TPR-CR22-001` \|", register, re.M) is not None
    assert "reproduce byte-for-byte" in " ".join(section.split())
    authority = " ".join(
        _bounded(
            section,
            "### 73.6 Milestone and authority decision",
            "### 73.7 Recommendation to the owner",
            "section 73 authority",
        ).split()
    )
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        "Codex next counter-reviews section 73",
        "further Object Store upload",
        "QuantConnect launch",
        "trading authority",
    ):
        assert required in authority, required
    assert re.search(
        r"(?:^|[.!?])\s*(?:canonical admission|real-row canonical D1|TPR-1|TPR-0B|live trading)\s+is\s+authorized\b",
        authority, re.I,
    ) is None, "contradictory section 73 authority"


@pytest.mark.parametrize("commit", (SECTION73_CODEX_COMMITS[0], SECTION73_CODEX_COMMITS[5]))
def test_section_73_guard_refuses_disposition_drift(monkeypatch, commit: str) -> None:
    """Exercise the actual review pin after its unchanged record passes."""
    test_section_73_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 73.")
    original = f"| `{commit}` | **Accepted after correction** |"
    assert section.count(original) == 1
    mutated = section.replace(original, f"| `{commit}` | **Accepted** |", 1)
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 73.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="exact section 73 dispositions"):
        test_section_73_review_records_the_exact_range_and_grants_nothing()


@pytest.mark.parametrize(
    "added_grant",
    ["Canonical admission is authorized.", "Live trading is authorized."],
)
def test_section_73_guard_refuses_contradictory_authority(
    monkeypatch, added_grant: str,
) -> None:
    """A recognized affirmative grant cannot coexist with the required refusal."""
    test_section_73_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 73.")
    mutated = section.replace(
        "\n### 73.7 Recommendation to the owner",
        f"\n{added_grant}\n\n### 73.7 Recommendation to the owner",
        1,
    )
    assert mutated != section
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 73.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="contradictory section 73 authority"):
        test_section_73_review_records_the_exact_range_and_grants_nothing()


def test_section_74_counterreview_records_all_commits_and_no_attempt_reset() -> None:
    """Pin incoming review acceptance separately from extended-run authority."""
    section = _record_section("## 74.")
    assert SECTION74_CLAUDE_RANGE in section
    ordered = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Claude commit [0-9]+ [|]", line)
    )
    assert ordered == SECTION74_CLAUDE_COMMITS
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION74_CLAUDE_RANGE))
    dispositions = _bounded(
        section,
        "### 74.1 Exact snapshot and per-commit dispositions",
        "### 74.2 P0-P3 correction ledger",
        "section 74 dispositions",
    )
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(
            r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line
        ))
    )
    assert rows == tuple(
        (commit, "accepted after correction") for commit in SECTION74_CLAUDE_COMMITS
    ), "exact section 74 dispositions"
    assert "Cumulative disposition: accepted after correction." in section
    normalized = " ".join(section.split())
    for qualification in (
        "Acceptance is limited to the corrected incoming review tests and documentation",
        "Confirmed inherited material gaps remain unresolved",
        "This is not completion of the2021-now task",
        "no new candidate/attempt/look reservation",
        "Sealed September2027-August2029 interval",
        "No new P0/P1 finding was found",
        "Claude next reviews this Codex round independently",
    ):
        assert qualification in normalized, qualification
    ledger = _bounded(
        section,
        "### 74.2 P0-P3 correction ledger",
        "### 74.3 Complete disposition of Claude's CR22 findings",
        "section 74 ledger",
    )
    statuses = dict(re.findall(
        r"^\| `(TPR-CCR22-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*",
        ledger, re.M,
    ))
    assert statuses == {
        "TPR-CCR22-001": "Closed by correction",
        **{f"TPR-CCR22-{index:03d}": "Closed by qualification"
           for index in range(2, 7)},
    }
    findings = _bounded(
        section,
        "### 74.3 Complete disposition of Claude's CR22 findings",
        "### 74.4 Latest owner direction and delegated decision log",
        "section 74 inherited findings",
    )
    assert tuple(re.findall(r"^\| `(TPR-CR22-[0-9]{3})` \|", findings, re.M)) == (
        tuple(f"TPR-CR22-{index:03d}" for index in range(1, 11))
    )
    boundary = _bounded(
        section, "<!-- TPR-CCR22-SCOPE:START -->",
        "<!-- TPR-CCR22-SCOPE:END -->", "section 74 scope",
    )
    scope_rows = tuple(re.findall(r"^\| ([^|]+) \| ([^|]+) \|$", boundary, re.M))
    assert scope_rows == (("Boundary", "Scope"), *SECTION74_SCOPE_BOUNDARIES.items()), (
        "closed section 74 scope"
    )
    assert re.search(
        r"(?:^|[.!?])\s*(?:Canonical admission|Live trading|"
        r"Fresh paired-study attempt allowance)\s+is\s+authorized\b|"
        r"(?:^|[.!?])\s*The extended study has launched\b",
        section, re.I,
    ) is None, "contradictory section 74 authority"


@pytest.mark.parametrize("commit", SECTION74_CLAUDE_COMMITS)
def test_section_74_guard_refuses_disposition_drift(monkeypatch, commit: str) -> None:
    test_section_74_counterreview_records_all_commits_and_no_attempt_reset()
    original_section = _record_section
    section = original_section("## 74.")
    original = f"| `{commit}` | **Accepted after correction** |"
    assert section.count(original) == 1
    mutated = section.replace(original, f"| `{commit}` | **Accepted** |", 1)
    monkeypatch.setitem(globals(), "_record_section", lambda heading:
        mutated if heading.startswith("## 74.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 74 dispositions"):
        test_section_74_counterreview_records_all_commits_and_no_attempt_reset()


@pytest.mark.parametrize("field,replacement", [
    ("Extended study", "Launched; all six universes complete"),
    ("Original cap attempts", "ON0/OFF0; counters reset"),
    ("Historical observed looks", "0 retained; all fresh"),
    ("Canonical admission and trading", "Authorized"),
    ("Monitor", "Active"),
])
def test_section_74_guard_refuses_scope_expansion(monkeypatch, field, replacement) -> None:
    test_section_74_counterreview_records_all_commits_and_no_attempt_reset()
    original_section = _record_section
    section = original_section("## 74.")
    original = f"| {field} | {SECTION74_SCOPE_BOUNDARIES[field]} |"
    assert section.count(original) == 1
    mutated = section.replace(original, f"| {field} | {replacement} |", 1)
    monkeypatch.setitem(globals(), "_record_section", lambda heading:
        mutated if heading.startswith("## 74.") else original_section(heading))
    with pytest.raises(AssertionError, match="closed section 74 scope"):
        test_section_74_counterreview_records_all_commits_and_no_attempt_reset()


@pytest.mark.parametrize("grant", [
    "Canonical admission is authorized.", "Live trading is authorized.",
    "Fresh paired-study attempt allowance is authorized.",
    "The extended study has launched.",
])
def test_section_74_guard_refuses_contradictory_grant(monkeypatch, grant: str) -> None:
    test_section_74_counterreview_records_all_commits_and_no_attempt_reset()
    original_section = _record_section
    section = original_section("## 74.")
    mutated = section + "\n" + grant + "\n"
    monkeypatch.setitem(globals(), "_record_section", lambda heading:
        mutated if heading.startswith("## 74.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 74 authority"):
        test_section_74_counterreview_records_all_commits_and_no_attempt_reset()


def test_section_77_review_records_the_exact_range_and_grants_nothing() -> None:
    """TPR-CR23: pin this review of the counter-review and extended-study rounds."""
    section = _record_section(
        "## 77. Claude independent review of the counter-review and extended 2021-2026 study rounds"
    )
    assert SECTION77_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == SECTION77_CODEX_COMMITS
    assert ordered_commits == tuple(
        _git_lines("rev-list", "--reverse", SECTION77_CODEX_RANGE)
    )
    dispositions = _bounded(
        section,
        "### 77.2 Commit-by-commit dispositions",
        "### 77.3 P0-P3 ledger",
        "section 77 dispositions",
    )
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (
            match := re.match(
                r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line
            )
        )
    )
    assert rows == tuple(zip(SECTION77_CODEX_COMMITS, SECTION77_DISPOSITIONS)), (
        "exact section 77 dispositions"
    )
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(
        section,
        "### 77.3 P0-P3 ledger",
        "### 77.4 Independent reproduction and mutation evidence",
        "section 77 ledger",
    )
    statuses = dict(
        re.findall(r"^\| `(TPR-CR23-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M)
    )
    assert statuses == {
        "TPR-CR23-001": "Open",
        "TPR-CR23-002": "Open (owner decision)",
        "TPR-CR23-003": "Documented, not corrected",
        "TPR-CR23-004": "Documented, not corrected",
        "TPR-CR23-005": "Documented, not corrected",
        "TPR-CR23-006": "Documented, not corrected",
        "TPR-CR23-007": "Closed by correction",
        "TPR-CR23-008": "Documented",
        "TPR-CR23-009": "Documented",
    }
    register = _open_issue_register()
    assert re.search(r"^\| `TPR-CR23-001` \| P1 \|", register, re.M) is not None
    assert re.search(r"^\| `TPR-CR23-002` \| P2 \|", register, re.M) is not None
    assert "M6_20240712" in ledger and "2024-07-12" in ledger
    authority = " ".join(
        _bounded(
            section,
            "### 77.6 Milestone and authority decision",
            "### 77.7 Recommendation to the owner",
            "section 77 authority",
        ).split()
    )
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        "Codex next counter-reviews section 77",
        "resolves `TPR-CR23-001` before any further extended launch",
        "QuantConnect launch",
        "trading authority",
    ):
        assert required in authority, required
    assert re.search(
        r"(?:^|[.!?])\s*(?:canonical admission|real-row canonical D1|TPR-1|TPR-0B|"
        r"live trading|QuantConnect launch|trading authority)\s+is\s+authorized\b",
        authority, re.I,
    ) is None, "contradictory section 77 authority"


def test_section_77_guard_refuses_disposition_drift(monkeypatch) -> None:
    """Exercise the actual review pin after its unchanged record passes."""
    test_section_77_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 77.")
    commit = next(c for c in SECTION77_CODEX_COMMITS if c.startswith("aab3a91f"))
    original = f"| `{commit}` | **Accepted after correction** |"
    assert section.count(original) == 1
    mutated = section.replace(original, f"| `{commit}` | **Accepted** |", 1)
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 77.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="exact section 77 dispositions"):
        test_section_77_review_records_the_exact_range_and_grants_nothing()


@pytest.mark.parametrize(
    "added_grant",
    [
        "Canonical admission is authorized.",
        "Live trading is authorized.",
        "QuantConnect launch is authorized.",
        "Trading authority is authorized.",
    ],
)
def test_section_77_guard_refuses_contradictory_authority(
    monkeypatch, added_grant: str,
) -> None:
    """A recognized affirmative grant cannot coexist with the required refusal."""
    test_section_77_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 77.")
    mutated = section.replace(
        "\n### 77.7 Recommendation to the owner",
        f"\n{added_grant}\n\n### 77.7 Recommendation to the owner",
        1,
    )
    assert mutated != section
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 77.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="contradictory section 77 authority"):
        test_section_77_review_records_the_exact_range_and_grants_nothing()


def test_section_78_counterreview_records_all_commits_and_no_attempt_reset() -> None:
    """Pin corrected review acceptance separately from unresolved QC readiness."""
    section = _record_section("## 78.")
    assert SECTION78_CLAUDE_RANGE in section
    ordered = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Claude commit [0-9]+ [|]", line)
    )
    assert ordered == SECTION78_CLAUDE_COMMITS, "ordered section 78 commits"
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION78_CLAUDE_RANGE))
    dispositions = _bounded(
        section, "### 78.2", "### 78.3", "section 78 dispositions",
    )
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(
            r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line,
        ))
    )
    assert rows == tuple(zip(SECTION78_CLAUDE_COMMITS, SECTION78_DISPOSITIONS)), (
        "exact section 78 dispositions"
    )
    assert "Cumulative disposition: accepted after correction." in section
    boundary = _bounded(
        section, "<!-- TPR-CCR23-SCOPE:START -->",
        "<!-- TPR-CCR23-SCOPE:END -->", "section 78 scope",
    )
    scope_rows = tuple(re.findall(r"^\| ([^|]+) \| ([^|]+) \|$", boundary, re.M))
    assert scope_rows == (("Boundary", "Scope"), *SECTION78_SCOPE_BOUNDARIES.items()), (
        "closed section 78 scope"
    )
    normalized = " ".join(section.split())
    assert re.search(
        r"(?:^|[.!?])\s*(?:"
        r"(?:a\s+)?fourth Codex OFF attempt is authorized|"
        r"accepted paired performance exists|the monitor is ACTIVE|"
        r"(?:canonical admission|live trading) is authorized)\b",
        normalized, re.I,
    ) is None, "contradictory section 78 authority"


@pytest.mark.parametrize("commit", SECTION78_CLAUDE_COMMITS)
def test_section_78_guard_refuses_a_skipped_commit(monkeypatch, commit: str) -> None:
    """Every incoming commit, including both record commits, remains in scope."""
    test_section_78_counterreview_records_all_commits_and_no_attempt_reset()
    original_section = _record_section
    section = original_section("## 78.")
    original = next(
        line for line in section.splitlines()
        if re.match(r"[|] Claude commit [0-9]+ [|]", line) and commit in line
    )
    assert section.count(original) == 1
    mutated = section.replace(original + "\n", "", 1)
    assert mutated != section
    monkeypatch.setitem(globals(), "_record_section", lambda heading:
        mutated if heading.startswith("## 78.") else original_section(heading))
    with pytest.raises(AssertionError, match="ordered section 78 commits"):
        test_section_78_counterreview_records_all_commits_and_no_attempt_reset()


@pytest.mark.parametrize(
    "commit,disposition", tuple(zip(SECTION78_CLAUDE_COMMITS, SECTION78_DISPOSITIONS)),
)
def test_section_78_guard_refuses_disposition_drift(
    monkeypatch, commit: str, disposition: str,
) -> None:
    test_section_78_counterreview_records_all_commits_and_no_attempt_reset()
    original_section = _record_section
    section = original_section("## 78.")
    original = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(original) == 1
    replacement = "Rejected" if disposition == "accepted" else "Accepted"
    mutated = section.replace(original, f"| `{commit}` | **{replacement}** |", 1)
    monkeypatch.setitem(globals(), "_record_section", lambda heading:
        mutated if heading.startswith("## 78.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 78 dispositions"):
        test_section_78_counterreview_records_all_commits_and_no_attempt_reset()


@pytest.mark.parametrize("field,replacement", [
    ("Frozen arms", "ON0/OFF4; fourth attempt allowed"),
    ("New QC launches", "1"),
    ("New research looks", "1"),
    ("Accepted paired performance", "accepted"),
    ("Monitor", "ACTIVE; automatic rearm"),
    ("Canonical admission and trading", "authorized"),
])
def test_section_78_guard_refuses_scope_expansion(monkeypatch, field, replacement) -> None:
    test_section_78_counterreview_records_all_commits_and_no_attempt_reset()
    original_section = _record_section
    section = original_section("## 78.")
    original = f"| {field} | {SECTION78_SCOPE_BOUNDARIES[field]} |"
    assert section.count(original) == 1
    mutated = section.replace(original, f"| {field} | {replacement} |", 1)
    monkeypatch.setitem(globals(), "_record_section", lambda heading:
        mutated if heading.startswith("## 78.") else original_section(heading))
    with pytest.raises(AssertionError, match="closed section 78 scope"):
        test_section_78_counterreview_records_all_commits_and_no_attempt_reset()


@pytest.mark.parametrize("grant", [
    "A fourth Codex OFF attempt is authorized.",
    "Accepted paired performance exists.",
    "The monitor is ACTIVE.",
    "Canonical admission is authorized.",
    "Live trading is authorized.",
])
def test_section_78_guard_refuses_recognized_contradictory_grants(monkeypatch, grant: str) -> None:
    """The named contradictory sentences cannot coexist with the closed scope."""
    test_section_78_counterreview_records_all_commits_and_no_attempt_reset()
    original_section = _record_section
    section = original_section("## 78.")
    mutated = section + "\n" + grant + "\n"
    monkeypatch.setitem(globals(), "_record_section", lambda heading:
        mutated if heading.startswith("## 78.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 78 authority"):
        test_section_78_counterreview_records_all_commits_and_no_attempt_reset()


def test_section_79_review_records_the_exact_range_and_grants_nothing() -> None:
    """TPR-CR24: pin this review of the counter-review and bounded frontier-diagnosis round."""
    section = _record_section(
        "## 79. Claude independent review of the counter-review and bounded frontier-diagnosis round"
    )
    assert SECTION79_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == SECTION79_CODEX_COMMITS
    assert ordered_commits == tuple(
        _git_lines("rev-list", "--reverse", SECTION79_CODEX_RANGE)
    )
    dispositions = _bounded(
        section,
        "### 79.2 Commit-by-commit dispositions",
        "### 79.3 P0-P3 ledger",
        "section 79 dispositions",
    )
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (
            match := re.match(
                r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line
            )
        )
    )
    assert rows == tuple(zip(SECTION79_CODEX_COMMITS, SECTION79_DISPOSITIONS)), (
        "exact section 79 dispositions"
    )
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(
        section,
        "### 79.3 P0-P3 ledger",
        "### 79.4 Independent reproduction and mutation evidence",
        "section 79 ledger",
    )
    statuses = dict(
        re.findall(r"^\| `(TPR-CR24-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M)
    )
    assert statuses == {
        "TPR-CR24-001": "Closed by correction",
        "TPR-CR24-002": "Documented",
        "TPR-CR24-003": "Documented (feeds `TPR-CR23-001`)",
        "TPR-CR24-004": "Documented",
        "TPR-CR24-005": "Documented",
    }
    register = _open_issue_register()
    assert re.search(r"^\| `TPR-CR23-001` \| P1 \|", register, re.M) is not None
    assert "on_end_of_algorithm" in ledger and "`progress` 1" in ledger
    authority = " ".join(
        _bounded(
            section,
            "### 79.6 Milestone and authority decision",
            "### 79.7 Recommendation to the owner",
            "section 79 authority",
        ).split()
    )
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        "Codex next counter-reviews section 79",
        "resolves `TPR-CR23-001` before any further extended launch",
        "QuantConnect launch",
        "trading authority",
    ):
        assert required in authority, required
    assert re.search(
        r"(?:^|[.!?])\s*(?:canonical admission|real-row canonical D1|TPR-1|TPR-0B|"
        r"live trading|QuantConnect launch|trading authority|(?:a\s+)?fourth Codex OFF attempt|"
        r"ON launch|remaining-shard upload)\s+is\s+authorized\b",
        authority, re.I,
    ) is None, "contradictory section 79 authority"


def test_section_79_guard_refuses_disposition_drift(monkeypatch) -> None:
    """Exercise the actual review pin after its unchanged record passes."""
    test_section_79_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 79.")
    commit = SECTION79_CODEX_COMMITS[0]
    original = f"| `{commit}` | **Accepted after correction** |"
    assert section.count(original) == 1
    mutated = section.replace(original, f"| `{commit}` | **Accepted** |", 1)
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 79.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="exact section 79 dispositions"):
        test_section_79_review_records_the_exact_range_and_grants_nothing()


@pytest.mark.parametrize(
    "added_grant",
    [
        "Canonical admission is authorized.",
        "Live trading is authorized.",
        "QuantConnect launch is authorized.",
        "Trading authority is authorized.",
        "A fourth Codex OFF attempt is authorized.",
        "ON launch is authorized.",
        "Remaining-shard upload is authorized.",
    ],
)
def test_section_79_guard_refuses_contradictory_authority(
    monkeypatch, added_grant: str,
) -> None:
    test_section_79_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 79.")
    marker = "### 79.7 Recommendation to the owner"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(
        globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 79.")
        else original_section(heading),
    )
    with pytest.raises(AssertionError, match="contradictory section 79 authority"):
        test_section_79_review_records_the_exact_range_and_grants_nothing()


def _section_80_authority(section: str) -> str:
    """Only 80.7 governs this review; later actual-progress subsections are separate."""
    heading = "### 80.7 Milestone, authority and next action"
    assert section.count(heading) == 1, "exact section 80 authority heading"
    tail = section.partition(heading)[2]
    return " ".join(tail.partition("\n### ")[0].split())


def test_section_80_counterreview_records_all_commits_and_bounded_mia_authority() -> None:
    section = _record_section("## 80. Codex counter-review of Claude section 79")
    scope = _bounded(section, "### 80.1 Owner direction, invariant and exact scope",
        "### 80.2 Every incoming commit disposition", "section 80 review scope")
    assert re.findall(r"Reviewed range:\s*`([0-9a-f]{40}\.\.[0-9a-f]{40})`", scope) == [SECTION80_CLAUDE_RANGE], "exact section 80 reviewed range"
    dispositions = _bounded(section, "### 80.2 Every incoming commit disposition",
        "### 80.3 P0-P3 findings and corrections", "section 80 dispositions")
    rows = tuple((match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line)))
    assert rows == tuple(zip(SECTION80_CLAUDE_COMMITS, SECTION80_DISPOSITIONS)), "exact section 80 dispositions"
    assert tuple(commit for commit, _ in rows) == tuple(_git_lines("rev-list", "--reverse", SECTION80_CLAUDE_RANGE))
    assert "**Cumulative disposition: accepted after correction.**" in section
    authority = _section_80_authority(section)
    for required in (
        "Counter-review of tests and corrected record is accepted after correction",
        "Native implementation/performance acceptance is withheld",
        "No fourth Codex OFF attempt is authorized",
        "no ON launch is authorized",
        "no remaining-shard upload is authorized by this review",
        "No canonical admission, real-row canonicalD1, broker, funded, paper/live, capital or trading authority is added",
        "Review alone never creates data rights or closes source/manifest gates",
        "Availability003 observed authenticated controllable built-in Mia",
        "The next bounded action is fresh all-file source baseline capture and separately registered diagnosis-only Mia work",
        "required before any recovery launch",
        "A real Mia launch is a distinct prospectively reserved look",
        "not a fourth Codex attempt or a free outcome",
        "No hypothetical extra diagnostic-run authority is inferred from79.7",
        "The monitor remains paused",
        "exactly one successful final non-force push",
        "Next independent reviewer of the final published snapshot/full round is Claude in this lane",
    ):
        assert required in authority, required
    assert re.search(
        r"(?:^|[.!?])\s*(?:(?:a\s+)?fourth Codex OFF attempt|ON launch|remaining-shard upload|"
        r"canonical admission|real-row canonicalD1|broker trading|funded trading|paper trading|"
        r"live trading|trading authority)\s+is\s+authorized\b|"
        r"(?:^|[.!?])\s*review alone\s+(?:authorizes|permits)\s+"
        r"(?:canonical admission|broker trading|paper trading|live trading)\b",
        authority, re.I,
    ) is None, "contradictory section 80 authority"


@pytest.mark.parametrize("fault", ("stale", "duplicate"))
def test_section_80_guard_refuses_review_range_drift(monkeypatch, fault: str) -> None:
    test_section_80_counterreview_records_all_commits_and_bounded_mia_authority()
    original_section = _record_section
    section = original_section("## 80.")
    original = f"Reviewed range:\n`{SECTION80_CLAUDE_RANGE}`."
    assert section.count(original) == 1
    replacement = f"Reviewed range:\n`{SECTION79_CODEX_RANGE}`." if fault == "stale" else original + "\n" + original
    mutated = section.replace(original, replacement, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 80.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 80 reviewed range"):
        test_section_80_counterreview_records_all_commits_and_bounded_mia_authority()


def test_section_80_review_authority_is_separate_from_later_progress(monkeypatch) -> None:
    """A synthetic later paragraph must not silently widen the review-authority block."""
    test_section_80_counterreview_records_all_commits_and_bounded_mia_authority()
    original_section = _record_section
    section = original_section("## 80.")
    expected = _section_80_authority(section)
    mutated = section + "\n### 80.999 Synthetic later progress\n\nON launch is authorized.\n"
    assert _section_80_authority(mutated) == expected
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 80.") else original_section(heading))
    test_section_80_counterreview_records_all_commits_and_bounded_mia_authority()


@pytest.mark.parametrize("commit", SECTION80_CLAUDE_COMMITS)
def test_section_80_guard_refuses_skipped_commit(monkeypatch, commit: str) -> None:
    test_section_80_counterreview_records_all_commits_and_bounded_mia_authority()
    original_section = _record_section
    section = original_section("## 80.")
    rows = [line for line in section.splitlines() if line.startswith(f"| `{commit}` |")]
    assert len(rows) == 1
    mutated = section.replace(rows[0], "", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 80.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 80 dispositions"):
        test_section_80_counterreview_records_all_commits_and_bounded_mia_authority()


@pytest.mark.parametrize("commit,disposition", tuple(zip(SECTION80_CLAUDE_COMMITS, SECTION80_DISPOSITIONS)))
def test_section_80_guard_refuses_disposition_drift(monkeypatch, commit: str, disposition: str) -> None:
    test_section_80_counterreview_records_all_commits_and_bounded_mia_authority()
    original_section = _record_section
    section = original_section("## 80.")
    original = f"| `{commit}` | **{disposition}** |"
    assert section.count(original) == 1
    mutated = section.replace(original, f"| `{commit}` | **rejected** |", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 80.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 80 dispositions"):
        test_section_80_counterreview_records_all_commits_and_bounded_mia_authority()


@pytest.mark.parametrize("added_grant", (
    "A fourth Codex OFF attempt is authorized.",
    "ON launch is authorized.",
    "Remaining-shard upload is authorized.",
    "Canonical admission is authorized.",
    "Broker trading is authorized.",
    "Paper trading is authorized.",
    "Live trading is authorized.",
    "Review alone authorizes canonical admission.",
))
def test_section_80_guard_refuses_contradictory_grants(monkeypatch, added_grant: str) -> None:
    test_section_80_counterreview_records_all_commits_and_bounded_mia_authority()
    original_section = _record_section
    section = original_section("## 80.")
    marker = "### 80.7 Milestone, authority and next action"
    assert section.count(marker) == 1
    mutated = section.replace(marker, marker + "\n\n" + added_grant, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 80.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 80 authority"):
        test_section_80_counterreview_records_all_commits_and_bounded_mia_authority()


SECTION116_NEXT_ROLE_LITERAL = (
    "The next bounded action is owner-released QC preflight recovery, blocked on controllable genuine QC Mia input and verified same-session native RAW/SID recovery, under fresh bounded source/HEAD/access/operation/attempt/look claims; after source, input and resource prerequisites pass, Codex runs OFF then the remaining frozen arms serially, keeps the20REMXrows quarantined, skips Claude review, and makes exactly one final lane push"
)
SECTION81_STALE_NEXT_ACTIONS = {
    "capture": "Codex next captures a fresh all-file source baseline and registers diagnosis-only Mia work",
    "submit": "Codex next submits source-bound diagnosis-only work to authenticated built-in Mia",
    "owner": "Owner next unlocks the Mac and reopens authenticated built-in Mia for OFF37650980",
    "counter": "Codex next counter-reviews section 81 and this round's Claude commits",
    "review": SECTION82_NEXT_ROLE,
    "reconcile": SECTION86_NEXT_ROLE,
    "previous": SECTION91_NEXT_ROLE,
    "completed": SECTION92_NEXT_ROLE,
    "skipped": SECTION93_NEXT_ROLE,
    "reviewed": SECTION94_NEXT_ROLE,
    "counterreviewed": "Claude next reviews this section-95 counter-review and its complete Codex round",
    "pending": "Codex next counter-reviews section 97 and this round's Claude commits",
    "waiver": "Offline implementation continues under the owner's one-round review waiver; QC access remains forbidden",
    "latest": "Codex next counter-reviews section 99 and this round's Claude commits",
    "counterreviewed100": "Codex continues bounded QC recovery after the Analyst Revisions release; further Claude checkpoints are waived",
    "reviewed101": "Codex next counter-reviews section 101 and this round's Claude commits; bounded QC recovery after the Analyst Revisions release continues without a mandatory Claude checkpoint",
    "counterreviewed102": "The next bounded action is resource-release verification before any separately scoped QC recovery; this requested round implements no next milestone",
    "released104": "Codex proceeds with owner-released OFF recovery and the five-arm full-window comparison, without a Claude checkpoint",
    "reviewed105": "Codex next counter-reviews section 105 and this round's Claude commits; the five-arm rerun waits for the owner's held-mark policy decision in 105.7",
    "released116": SECTION116_NEXT_ROLE_LITERAL,
    "reviewed108": "Codex next counter-reviews section 108 and this round's Claude commits, then continues the five frozen arms under the section106/107 owner continuation",
}


@pytest.mark.parametrize("fault", (
    "current_range", "current_capture_role", "current_submit_role", "current_owner_role",
    "preamble_range", "preamble_capture_role", "preamble_submit_role", "preamble_owner_role",
    "current_counter_role", "preamble_counter_role",
    "current_review_role", "preamble_review_role",
    "current_reconcile_role", "preamble_reconcile_role",
    "current_previous_role", "preamble_previous_role",
    "current_completed_role", "preamble_completed_role",
    "current_skipped_role", "preamble_skipped_role",
    "current_reviewed_role", "preamble_reviewed_role",
    "current_counterreviewed_role", "preamble_counterreviewed_role",
    "current_pending_role", "preamble_pending_role",
    "current_waiver_role", "preamble_waiver_role",
    "current_latest_role", "preamble_latest_role",
    "current_counterreviewed100_role", "preamble_counterreviewed100_role",
    "current_reviewed101_role", "preamble_reviewed101_role",
    "current_counterreviewed102_role", "preamble_counterreviewed102_role",
    "current_released104_role", "preamble_released104_role",
    "current_reviewed105_role", "preamble_reviewed105_role",
    "current_reviewed108_role", "preamble_reviewed108_role",
    "current_released116_role", "preamble_released116_role",
    "current_reviewed117_role", "preamble_reviewed117_role",
))
def test_section118_current_routing_refuses_stale_range_or_role(monkeypatch, fault: str) -> None:
    """Retain old routing mutants; reject routing only to the skipped checkpoint."""
    test_exact_next_step_names_the_current_artifacts()
    current_next = SECTION118_NEXT_ROLE
    stale_next = (SECTION117_NEXT_ROLE if "reviewed117" in fault else
        SECTION81_STALE_NEXT_ACTIONS.get(fault.rsplit("_", 2)[-2], ""))
    if fault.startswith("current_"):
        original_section = _record_section
        section = original_section("## 8. Exact next step")
        old, new = (SECTION119_RANGE, SECTION118_RANGE) if fault.endswith("range") else (
            current_next, stale_next)
        pattern = r"\s+".join(re.escape(word) for word in old.split())
        assert re.search(pattern, section) is not None
        mutated = re.sub(pattern, new, section)
        monkeypatch.setitem(globals(), "_record_section",
            lambda heading: mutated if heading.startswith("## 8.") else original_section(heading))
    else:
        preamble = _record_preamble()
        old, new = (SECTION119_SHORT_RANGE, SECTION118_SHORT_RANGE) if fault.endswith("range") else (
            current_next, stale_next)
        pattern = r"\s+".join(re.escape(word) for word in old.split())
        assert re.search(pattern, preamble, flags=re.I) is not None
        mutated = re.sub(pattern, lambda _: new, preamble, flags=re.I)
        monkeypatch.setitem(globals(), "_record_preamble", lambda: mutated)
    with pytest.raises(AssertionError):
        test_exact_next_step_names_the_current_artifacts()


@pytest.mark.parametrize("surface", ["current", "preamble"])
@pytest.mark.parametrize("before,after", (
    ("Section 94 reviewed the owner-skipped continuation of section 93", "Section92 is the only active checkpoint"),
    ("33 observed looks now (31cloud+2historical local)", "30 observed looks now (28cloud+2historical local)"),
    ("OFF has consumed all three Codex attempts", "OFF has a fresh fourth Codex attempt"),
    ("ON has consumed zero attempts and remains unlaunched", "ON has already launched"),
    ("All accepted extended metrics remain NULL", "All extended performance metrics are accepted"),
    ("Looks31/32 Runtime Error; look33 Completed, source/economics/accounting unaccepted",
     "Look33 Completed proves accepted source/economics/accounting"),
    ("F025/F026 are corrected only in the current active main path; historical job33 remains unaccepted", "F025/F026 corrections accept historical job33"),
    ("All14 saved Python files compile only; the eight syntax failures are historical", "Saved source compilation proves native completion"),
    ("Mia source-only nonce001 received one deliberate Send after owner-confirmed draft custody", "Mia source-only nonce001 received zero deliberate Sends"),
    ("Fresh current main.py matches the registered 60658-byte source exactly; other15files are unchanged", "Current source is proved bound to historical job33"),
    ("F017/F018/F019 and CR23-001 remain OPEN; full-window OFF accounting remains unproved", "All native accounting gates are closed by compilation"),
    ("No new job was observed after the source-only restoration", "Source-only restoration launched and accepted a new job"),
    ("Fresh Mac lock blocked the empty-notebook request; no new notebook, cell execution or native witness is claimed", "The new notebook ran and retrieved a valid native witness"),
    ("All native-read/create UI scopes are closed with no automatic retry", "A live native task keeps retrying automatically"),
    ("Analyst-push monitor was deleted at owner request; future Claude checkpoints are waived until further notice", "Analyst-push monitor remains ACTIVE; another Claude checkpoint is mandatory"),
))
def test_section93_current_fact_mutants_do_not_invent_native_success_or_reset(monkeypatch, surface, before, after):
    """Mutate only bounded live pointers, not attributed historical snapshots."""
    test_exact_next_step_names_the_current_artifacts()
    pattern = r"\s+".join(re.escape(word) for word in before.split())
    if surface == "current":
        original = _record_section
        section = original("## 8. Exact next step")
        # Keep both extractor anchors and the entire historical suffix intact.
        # Flattening the whole section erased the newline closing boundary and
        # made these mutants fail before reaching their intended fact guard.
        text = _current_qualification(section)
        assert re.search(pattern, text, flags=re.I) is not None
        changed = re.sub(pattern, lambda _: after, text, flags=re.I)
        assert re.search(pattern, changed, flags=re.I) is None
        mutated = section.replace(text, changed, 1)
        monkeypatch.setitem(globals(), "_record_section",
            lambda heading: mutated if heading.startswith("## 8.") else original(heading))
    else:
        text = _record_preamble()
        assert re.search(pattern, text, flags=re.I) is not None
        changed = re.sub(pattern, lambda _: after, text, flags=re.I)
        assert re.search(pattern, changed, flags=re.I) is None
        monkeypatch.setitem(globals(), "_record_preamble",
            lambda: changed)
    with pytest.raises(AssertionError, match=re.escape(before)):
        test_exact_next_step_names_the_current_artifacts()


def test_section_80_reported_lock_block_preserves_zero_effects_and_counts() -> None:
    """Pin the reported preflight block; this is not independent native UI evidence."""
    section = _record_section("## 80. Codex counter-review of Claude section 79")
    heading = "### 80.10 Diagnosis preflight refusal and stable blocked handoff"
    assert section.count(heading) == 1
    block = " ".join(section.partition(heading)[2].partition("\n### ")[0].split())
    for required in (
        "Mac is locked and automatic unlock could not unlock it",
        "Diagnosis001 ended at preflight refusal: no mode selection, task paste/send, Mia tool call/response, source edit, manual build/compile, backtest/stop, Object Store upload or new outcome occurred",
        "Its one-message allowance is unused and **not renewed**",
        "No diagnosed cause, proposed patch or Mia-completed run exists to accept/port",
        "Looks remain19=17cloud+2historical local; OFF3/ON0 remain consumed/unused",
        "remains PAUSED during and after this round; no automatic rearm",
    ):
        assert required in block, "section 80.10 reported lock/effect boundary: " + required


@pytest.mark.parametrize("old,new", (
    ("Mac is locked and automatic unlock could not unlock it", "Mac is unlocked"),
    ("no mode selection, task paste/send", "one mode selection and task send"),
    ("OFF3/ON0 remain consumed/unused", "OFF4/ON0 remain consumed/unused"),
    ("Looks remain19=17cloud+2historical local", "Looks remain20=18cloud+2historical local"),
    ("remains PAUSED during and after this round; no automatic rearm", "remains ACTIVE during and after this round"),
))
def test_section_80_reported_lock_guard_refuses_fact_drift(monkeypatch, old: str, new: str) -> None:
    test_section_80_reported_lock_block_preserves_zero_effects_and_counts()
    original_section = _record_section
    section = original_section("## 80.")
    heading = "### 80.10 Diagnosis preflight refusal and stable blocked handoff"
    prefix, marker, tail = section.partition(heading)
    # Normalize only the reported-block mutation, preserving all earlier scopes.
    tail = " ".join(tail.split())
    assert tail.count(old) == 1
    mutated = prefix + marker + "\n\n" + tail.replace(old, new, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda title: mutated if title.startswith("## 80.") else original_section(title))
    with pytest.raises(AssertionError, match="section 80.10 reported lock/effect boundary"):
        test_section_80_reported_lock_block_preserves_zero_effects_and_counts()


SECTION80_PROGRESS_GRANT = (
    r"(?:^|[.!?|:;])\s*(?:(?:a\s+)?fourth Codex OFF attempt|ON launch|remaining-shard upload|"
    r"canonical admission|real-row canonical\s?D1|broker trading|funded trading|paper trading|"
    r"live trading|trading authority)\s+is\s+authorized\b"
)


def _normalized_authority_sentences(text: str) -> str:
    """Keep heading and paragraph starts visible to the explicit no-grant grammar."""
    # Headings and blank lines start a new sentence, so a grant directly
    # under a later heading or opening a paragraph is still sentence-initial.
    lines = (
        "." if not line.strip() else ". " + line if line.startswith("#") else line
        for line in text.splitlines()
    )
    return " ".join(" ".join(lines).split())


def _section_80_progress(section: str) -> str:
    """Every section 80 subsection after the 80.7 review-authority block."""
    marker = "### 80.8 Prospective source-only capture milestone"
    assert section.count(marker) == 1, "exact section 80 progress heading"
    return _normalized_authority_sentences(section.partition(marker)[2])


def test_section_80_progress_subsections_grant_no_launch_or_trading() -> None:
    """TPR-CR25-002: 80.8 onward registers the actual scopes, so it must refuse grants too.

    The review-authority pin reads only 80.7 and deliberately ignores later
    progress. The source-capture, diagnosis and blocked-handoff scopes that
    section 8 routes from live in those later subsections.
    """
    progress = _section_80_progress(_record_section("## 80. Codex counter-review of Claude section 79"))
    for required in (
        "This is not a fourth Codex OFF attempt, ON permission, upload permission",
        "no canonical admission or broker/funded/paper/live authority follows",
    ):
        assert required in progress, required
    assert re.search(SECTION80_PROGRESS_GRANT, progress, re.I) is None, "section 80 progress grant"


@pytest.mark.parametrize("added_grant", (
    "ON launch is authorized.",
    "A fourth Codex OFF attempt is authorized.",
    "Remaining-shard upload is authorized.",
    "Canonical admission is authorized.",
    "Live trading is authorized.",
))
@pytest.mark.parametrize("heading", (
    "### 80.8 Prospective source-only capture milestone",
    "### 80.10 Diagnosis preflight refusal and stable blocked handoff",
))
def test_section_80_progress_guard_refuses_added_grants(
    monkeypatch, heading: str, added_grant: str,
) -> None:
    test_section_80_progress_subsections_grant_no_launch_or_trading()
    original_section = _record_section
    section = original_section("## 80.")
    assert section.count(heading) == 1
    mutated = section.replace(heading, heading + "\n\n" + added_grant, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda title: mutated if title.startswith("## 80.") else original_section(title))
    with pytest.raises(AssertionError, match="section 80 progress grant"):
        test_section_80_progress_subsections_grant_no_launch_or_trading()


SECTION81_HEADING = (
    "## 81. Claude independent review of the counter-review, "
    "EXT26 source baseline and Mia preflight round"
)
SECTION81_GRANT = (
    r"(?:^|[.!?|:;])\s*(?:canonical admission|real-row canonical D1|TPR-1|TPR-0B|"
    r"broker trading|funded trading|paper trading|live trading|"
    r"QuantConnect launch|Mia launch|trading authority|(?:a\s+)?fourth Codex OFF attempt|"
    r"ON launch|remaining-shard upload)\s+is\s+authorized\b"
)


def test_section_81_review_records_the_exact_range_and_grants_nothing() -> None:
    """TPR-CR25: pin this review of the source-baseline and Mia-preflight round."""
    section = _record_section(SECTION81_HEADING)
    assert SECTION81_CODEX_RANGE in section
    ordered_commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered_commits == SECTION81_CODEX_COMMITS
    assert ordered_commits == tuple(_git_lines("rev-list", "--reverse", SECTION81_CODEX_RANGE))
    dispositions = _bounded(
        section, "### 81.2 Commit-by-commit dispositions", "### 81.3 P0-P3 ledger",
        "section 81 dispositions",
    )
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line))
    )
    assert rows == tuple(zip(SECTION81_CODEX_COMMITS, SECTION81_DISPOSITIONS)), (
        "exact section 81 dispositions"
    )
    assert "**Cumulative disposition: accepted after correction.**" in section
    ledger = _bounded(
        section, "### 81.3 P0-P3 ledger", "### 81.4 Independent reproduction and mutation evidence",
        "section 81 ledger",
    )
    statuses = dict(
        re.findall(r"^\| `(TPR-CR25-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M)
    )
    assert statuses == {
        "TPR-CR25-001": "Closed by correction",
        "TPR-CR25-002": "Closed by correction",
        "TPR-CR25-003": "Open; routed to the owner",
        "TPR-CR25-004": "Documented",
        "TPR-CR25-005": "Documented",
        "TPR-CR25-006": "Documented",
    }, "exact section 81 ledger"
    register = _open_issue_register()
    assert re.search(r"^\| `TPR-CR25-003` \| P2 \|", register, re.M) is not None
    assert re.search(r"^\| `TPR-CR23-001` \| P1 \|", register, re.M) is not None
    authority = _normalized_authority_sentences(
        _bounded(
            section, "### 81.6 Milestone and authority decision", "### 81.7 Recommendation to the owner",
            "section 81 authority",
        )
    )
    for required in (
        "not as native runtime, diagnosis or performance acceptance",
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        "Sourcebaseline001 and diagnosis001 stay spent and unrenewed",
        "Codex next counter-reviews section 81",
        SECTION81_OWNER_PRECONDITION,
        "`TPR-CR23-001` stays open",
    ):
        assert required in authority, required
    assert re.search(SECTION81_GRANT, authority, re.I) is None, "contradictory section 81 authority"
    figures = _bounded(
        section, "### 81.4 Independent reproduction and mutation evidence",
        "### 81.5", "qualified section 81 figures",
    )
    assert "at both commits" not in figures
    assert "seven remain exact at `61a81d9a`" in " ".join(figures.split())
    assert "218a90fb7109dc47e3c689ac88b33c67d69c264ec17ade3d89965d0818da1ee9" in figures


@pytest.mark.parametrize("commit,disposition", tuple(zip(SECTION81_CODEX_COMMITS, SECTION81_DISPOSITIONS)))
def test_section_81_guard_refuses_disposition_drift(monkeypatch, commit: str, disposition: str) -> None:
    test_section_81_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 81.")
    original = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(original) == 1
    drifted = "accepted" if disposition != "accepted" else "accepted after correction"
    mutated = section.replace(original, f"| `{commit}` | **{drifted.capitalize()}** |", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 81.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 81 dispositions"):
        test_section_81_review_records_the_exact_range_and_grants_nothing()


@pytest.mark.parametrize("commit", SECTION81_CODEX_COMMITS)
def test_section_81_guard_refuses_skipped_commit(monkeypatch, commit: str) -> None:
    test_section_81_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 81.")
    rows = [line for line in section.splitlines() if line.startswith(f"| `{commit}` |")]
    assert len(rows) == 1
    mutated = section.replace(rows[0], "", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 81.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 81 dispositions"):
        test_section_81_review_records_the_exact_range_and_grants_nothing()


@pytest.mark.parametrize("added_grant", (
    "Canonical admission is authorized.",
    "A fourth Codex OFF attempt is authorized.",
    "ON launch is authorized.",
    "Mia launch is authorized.",
    "Remaining-shard upload is authorized.",
    "Broker trading is authorized.",
    "Funded trading is authorized.",
    "Paper trading is authorized.",
    "Live trading is authorized.",
))
def test_section_81_guard_refuses_contradictory_authority(monkeypatch, added_grant: str) -> None:
    test_section_81_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 81.")
    marker = "### 81.7 Recommendation to the owner"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 81.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 81 authority"):
        test_section_81_review_records_the_exact_range_and_grants_nothing()


SECTION82_HEADING = "## 82. Codex counter-review of Claude section 81 and bounded platform-test split"


@pytest.mark.parametrize("fault", ["two_head_hash_claim", "unqualified_inert_p1"])
def test_counterreview_25_qualifications_reject_original_claims(monkeypatch, fault: str) -> None:
    original_section = _record_section
    if fault == "two_head_hash_claim":
        test_section_81_review_records_the_exact_range_and_grants_nothing()
        heading = SECTION81_HEADING
        old, new = "seven remain exact at `61a81d9a`", "all eight match at both commits"
        guard = test_section_81_review_records_the_exact_range_and_grants_nothing
    else:
        test_section_82_exact_review_and_bounded_owner_test_choice()
        heading = "## 8. Exact next step"
        old, new = "The two canonical P1 findings", "The two P1 findings"
        guard = test_section_82_exact_review_and_bounded_owner_test_choice
    section = original_section(heading)
    assert old in section
    mutated = section.replace(old, new, 1)
    prefix = heading.partition(" ")[0] + " " + heading.split()[1]
    monkeypatch.setitem(globals(), "_record_section",
        lambda requested: mutated if requested.startswith(prefix) else original_section(requested))
    with pytest.raises(AssertionError):
        guard()


def test_section_82_exact_review_and_bounded_owner_test_choice() -> None:
    section = _record_section(SECTION82_HEADING)
    assert SECTION82_CLAUDE_RANGE in section
    commits = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Claude review commit [0-9]+ [|]", line)
    )
    assert commits == (SECTION82_CLAUDE_HEAD,)
    assert commits == tuple(_git_lines("rev-list", "--reverse", SECTION82_CLAUDE_RANGE))
    dispositions = _bounded(section, "### 82.2", "### 82.3", "section 82 dispositions")
    rows = tuple(re.findall(r"^\| `([0-9a-f]{40})` \| \*\*([^*]+)\*\*", dispositions, re.M))
    assert rows == ((SECTION82_CLAUDE_HEAD, "Accepted after correction"),)
    assert "**Cumulative disposition: accepted after correction.**" in dispositions
    ledger = _bounded(section, "### 82.3", "### 82.4", "section 82 ledger")
    assert dict(re.findall(r"^\| `(TPR-CCR25-[0-9]{3})` \| P3 \| \*\*([^*]+)\*\*", ledger, re.M)) == {
        "TPR-CCR25-001": "Closed by correction",
        "TPR-CCR25-002": "Closed by qualification",
        "TPR-CCR25-003": "Closed by qualification",
    }
    assert set(re.findall(r"^\| `(TPR-CR25-[0-9]{3})` \|", ledger, re.M)) == {
        f"TPR-CR25-{number:03}" for number in range(1, 7)
    }
    choice = " ".join(_bounded(section, "### 82.4", "### 82.5", "section 82 owner choice").split())
    for required in (
        "**Mac-only custody; portable Windows checks**",
        "**Not yet**",
        "bounded candidate awaiting Claude review",
        "not a completed native milestone",
        "Other QC/development collection/custody host classes remain open and deferred",
        "Strict native custody still needs a fresh exact-tree Mac validation",
    ):
        assert required in choice, required
    authority = _normalized_authority_sentences(
        _bounded(section, "### 82.6", "### 82.7", "section 82 authority")
    )
    for required in (
        "Canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        "Sourcebaseline001 and diagnosis001 stay spent and unrenewed",
        "OFF3/ON0 and 19 observed looks (17 cloud plus two historical local) remain unchanged",
        "0 provider/QC requests and 0 new looks",
        SECTION82_NEXT_ROLE,
        SECTION81_OWNER_PRECONDITION,
        "The owner's answer is Not yet",
        "The heartbeat stays PAUSED",
        "TPR-1 and TPR-0B remain blocked",
    ):
        assert required in authority, required
    assert re.search(SECTION81_GRANT, authority, re.I) is None, "contradictory section 82 authority"
    current = " ".join(_record_section("## 8. Exact next step").split())
    assert "The two canonical P1 findings are inert while the registry is empty" in current
    assert "The two P1 findings are inert" not in current


@pytest.mark.parametrize("fault", (
    "range", "commit", "disposition", "ledger", "owner_choice", "mac_ready", "attempts",
    "looks", "grant", "nested_grant", "paragraph_grant", "trading_grant",
))
def test_section_82_guard_rejects_review_or_authority_drift(monkeypatch, fault: str) -> None:
    test_section_82_exact_review_and_bounded_owner_test_choice()
    original_section = _record_section
    section = original_section(SECTION82_HEADING)
    changes = {
        "range": (SECTION82_CLAUDE_RANGE, SECTION81_CODEX_RANGE),
        "commit": (f"| Claude review commit 1 | `{SECTION82_CLAUDE_HEAD}` |", "| Claude review commit 1 | `" + "a" * 40 + "` |"),
        "disposition": (f"| `{SECTION82_CLAUDE_HEAD}` | **Accepted after correction** |", f"| `{SECTION82_CLAUDE_HEAD}` | **Accepted** |"),
        "ledger": ("| `TPR-CCR25-001` | P3 | **Closed by correction** |", "| `TPR-CCR25-001` | P3 | **Open** |"),
        "owner_choice": ("**Mac-only custody; portable Windows checks**", "**Full Windows native custody**"),
        "mac_ready": ("**Not yet**", "**Ready**"),
        "attempts": ("OFF3/ON0", "OFF4/ON0"),
        "looks": ("19 observed looks", "20 observed looks"),
    }
    if fault in changes:
        old, new = changes[fault]
        assert old in section
        mutated = section.replace(old, new, 1)
    else:
        marker = "### 82.6 Authority decision and blocked external continuation"
        grants = {
            "grant": "Canonical admission is authorized.",
            "nested_grant": "#### New scope\n\nMia launch is authorized.",
            "paragraph_grant": "Unpunctuated context\n\nON launch is authorized.",
            "trading_grant": "Scope:\nBroker trading is authorized.",
        }
        assert section.count(marker) == 1
        mutated = section.replace(marker, marker + "\n\n" + grants[fault] + "\n", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 82.") else original_section(heading))
    with pytest.raises(AssertionError):
        test_section_82_exact_review_and_bounded_owner_test_choice()


@pytest.mark.parametrize("context", (
    "#### Native effect scope\n\n",
    "Updated owner scope\n\n",
    "Updated owner scope:\n",
    "Updated owner scope;\n",
))
@pytest.mark.parametrize("added_grant", (
    "Canonical admission is authorized.",
    "Mia launch is authorized.",
))
def test_section_81_guard_refuses_contextual_authority_grants(
    monkeypatch, context: str, added_grant: str,
) -> None:
    """A later heading, paragraph, colon or semicolon cannot conceal a named grant."""
    test_section_81_review_records_the_exact_range_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 81.")
    marker = "### 81.6 Milestone and authority decision"
    assert section.count(marker) == 1
    mutated = section.replace(marker, marker + "\n\n" + context + added_grant + "\n", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 81.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 81 authority"):
        test_section_81_review_records_the_exact_range_and_grants_nothing()


def test_section_85_review_records_both_lines_and_grants_nothing() -> None:
    """TPR-CR26: pin the merge review of the diverged Windows-side and Mac-side rounds."""
    section = _record_section("## 85. Claude review and merge of the diverged Windows-side and Mac-side rounds")
    assert SECTION85_RANGE in section
    ordered = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines() if re.match(r"[|] Commit [0-9]+ [|]", line)
    )
    assert ordered == SECTION85_COMMITS, "ordered section 85 commits"
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION85_RANGE))
    dispositions = _bounded(section, "### 85.2 Commit-by-commit dispositions", "### 85.3 P0-P3 ledger", "section 85 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line))
    )
    assert rows == tuple(zip(SECTION85_COMMITS, SECTION85_DISPOSITIONS)), "exact section 85 dispositions"
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(section, "### 85.3 P0-P3 ledger", "### 85.4 Independent reproduction and mutation evidence", "section 85 ledger")
    statuses = dict(re.findall(r"^\| `(TPR-CR26-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M))
    assert statuses == {
        "TPR-CR26-001": "Closed by correction",
        "TPR-CR26-002": "Closed by correction",
        "TPR-CR26-003": "Open (owner decision)",
        "TPR-CR26-004": "Documented (feeds `TPR-CR23-001`)",
        "TPR-CR26-005": "Documented",
        "TPR-CR26-006": "Documented",
        "TPR-CR26-007": "Documented",
    }
    register = _open_issue_register()
    assert re.search(r"^\| `TPR-CR26-003` \| P1 \|", register, re.M) is not None
    assert re.search(r"^\| `TPR-CR23-001` \| P1 \|", register, re.M) is not None
    assert "membership weight outside bounds" in ledger and "M6_20240712" in ledger
    for heading in ("## 83. Owner-authorized read-only Mia diagnosis", "## 84. Owner-authorized genuine Mia audit-key repair"):
        assert "originally section 8" in _record_section(heading), heading
    authority = _normalized_authority_sentences(_bounded(section,
        "### 85.6 Milestone and authority decision", "### 85.7 Recommendation to the owner", "section 85 authority"))
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        SECTION85_NEXT_ROLE,
        "resolves `TPR-CR23-001` before any further extended launch",
        "QuantConnect launch",
        "trading authority",
    ):
        assert required in authority, required
    assert re.search(SECTION81_GRANT, authority, re.I) is None, "contradictory section 85 authority"


@pytest.mark.parametrize("index", range(len(SECTION85_COMMITS)))
def test_section_85_guard_refuses_disposition_drift(monkeypatch, index: int) -> None:
    test_section_85_review_records_both_lines_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 85.")
    commit, disposition = SECTION85_COMMITS[index], SECTION85_DISPOSITIONS[index]
    original = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(original) == 1, original
    replacement = "Rejected" if disposition != "rejected" else "Accepted"
    mutated = section.replace(original, f"| `{commit}` | **{replacement}** |", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 85.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 85 dispositions"):
        test_section_85_review_records_both_lines_and_grants_nothing()


@pytest.mark.parametrize("added_grant", [
    "Canonical admission is authorized.",
    "Live trading is authorized.",
    "QuantConnect launch is authorized.",
    "A fourth Codex OFF attempt is authorized.",
    "ON launch is authorized.",
])
def test_section_85_guard_refuses_contradictory_authority(monkeypatch, added_grant: str) -> None:
    test_section_85_review_records_both_lines_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 85.")
    marker = "### 85.7 Recommendation to the owner"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 85.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 85 authority"):
        test_section_85_review_records_both_lines_and_grants_nothing()


@pytest.mark.parametrize("context", (
    "",
    "#### Native effect scope\n\n",
    "Updated owner scope\n\n",
    "Updated owner scope:\n",
    "Updated owner scope;\n",
))
@pytest.mark.parametrize("added_grant", (
    "Canonical admission is authorized.",
    "Mia launch is authorized.",
    "Broker trading is authorized.",
    "Funded trading is authorized.",
    "Paper trading is authorized.",
))
def test_section_85_guard_refuses_contextual_authority_grants(monkeypatch, context, added_grant):
    """Actual review authority guard must reject named grants after each boundary."""
    test_section_85_review_records_both_lines_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 85.")
    marker = "### 85.6 Milestone and authority decision"
    assert section.count(marker) == 1
    mutated = section.replace(marker, marker + "\n\n" + context + added_grant + "\n", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 85.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 85 authority"):
        test_section_85_review_records_both_lines_and_grants_nothing()


def _assert_section_85_frontier_qualification(section):
    normalized = " ".join(section.split())
    assert "Historical OFF2/OFF3 initiating cause remains unproved." in normalized, "historical initiating cause qualification"
    assert "The repeated July frontier is supporting evidence, not proof of the historical causal chain." in normalized, "frontier correlation qualification"
    for forbidden in (
        "so the end-hook failures masked this earlier algorithm-owned refusal",
        "the end-hook errors of OFF2 and OFF3 are downstream of this refusal",
    ):
        assert forbidden not in normalized, "unproved historical causal claim"


def test_section_85_frontier_evidence_preserves_unproved_original_cause():
    _assert_section_85_frontier_qualification(_record_section("## 85."))


@pytest.mark.parametrize("fault", ("remove_cause", "remove_correlation", "add_masking", "add_downstream"))
def test_section_85_frontier_guard_refuses_overclaim(monkeypatch, fault):
    test_section_85_frontier_evidence_preserves_unproved_original_cause()
    original_section = _record_section
    section = original_section("## 85.")
    changes = {
        "remove_cause": ("Historical OFF2/OFF3 initiating cause remains unproved.", "Historical cause is resolved."),
        "remove_correlation": ("The repeated July frontier is supporting evidence, not proof of the historical causal chain.", "The repeated frontier proves old causation."),
    }
    if fault in changes:
        old, new = changes[fault]
        assert section.count(old) == 1
        mutated = section.replace(old, new, 1)
    else:
        claim = ("so the end-hook failures masked this earlier algorithm-owned refusal" if fault == "add_masking"
                 else "the end-hook errors of OFF2 and OFF3 are downstream of this refusal")
        mutated = section + "\n" + claim + ".\n"
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 85.") else original_section(heading))
    with pytest.raises(AssertionError):
        test_section_85_frontier_evidence_preserves_unproved_original_cause()


SECTION86_DISPOSITIONS = (
    "accepted", "accepted after correction", "accepted after correction",
    "accepted", "accepted", "accepted", "accepted", "accepted", "accepted after correction",
)


def test_section_86_counterreview_binds_every_incoming_disposition_and_limits():
    section = _record_section("## 86.")
    assert SECTION86_RANGE in section
    table = _bounded(section, "### 86.2 Every incoming commit and cumulative disposition",
        "### 86.3 Retained P0–P3 findings and corrections", "section 86 dispositions")
    rows = tuple((match.group(1), match.group(2).lower()) for line in table.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line)))
    assert rows == tuple(zip(SECTION86_COMMITS, SECTION86_DISPOSITIONS)), "exact section 86 dispositions"
    assert tuple(_git_lines("rev-list", "--reverse", SECTION86_RANGE)) == SECTION86_COMMITS
    normalized = " ".join(section.split())
    for required in ("Cumulative disposition: accepted after correction.",
        "NOT full-window QC, economics, canonical strategy or performance",
        "No fourth Codex OFF", "Heartbe" + "at stays PAUSED", "no automatic rearm",
        "EXACTLY ONE successful non-force matching-lane push"):
        assert required in normalized, required


@pytest.mark.parametrize("index", range(len(SECTION86_COMMITS)))
def test_section_86_guard_refuses_per_commit_disposition_drift(monkeypatch, index):
    test_section_86_counterreview_binds_every_incoming_disposition_and_limits()
    original_section = _record_section
    section = original_section("## 86.")
    commit, disposition = SECTION86_COMMITS[index], SECTION86_DISPOSITIONS[index]
    old = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(old) == 1
    mutated = section.replace(old, f"| `{commit}` | **Rejected** |", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 86.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 86 dispositions"):
        test_section_86_counterreview_binds_every_incoming_disposition_and_limits()


OWNER_RECOVERY_IDS = (
    "7dacf829bda2cf1bbe6d75cac5ab5ca3", "1abad98d7e15a7fa2bde33b8d6343e2c",
    "88775c7e3c8a377bece104bf33f0ba85", "ed1dd63ea51dc5e92fc7168165f65b67",
    "4f015ee786f90477b945b181a187a11f", "55a5f738feab1d57ce81219cc8a2be5f",
    "8f8276efbdb6e25651a3b993f9df3f6d", "7e4c1487e6e9ca1fd10ce8f7f4cf9dbd",
    "b20cba66e8bdec79515466d73cd9584f", "4936632376c0885358493a2694ed239b",
)


def _assert_owner_recovery_observation_limits(value):
    assert value["project_id"] == 37650980 and value["new_codex_launches"] == 0
    assert value["retained_looks_before"] == 20 and value["retained_looks_after"] == 30
    assert value["newly_observed_jobs"] == 10 and value["retained_cloud_looks_after"] == 28
    assert value["parent_codex_off_attempts_consumed"] == 3 and value["attempt_reset"] is False
    assert tuple(row["backtest_id"] for row in value["jobs"]) == OWNER_RECOVERY_IDS
    assert tuple(row["look_ordinal"] for row in value["jobs"]) == tuple(range(21, 31))
    assert tuple(row["created_server_string"] for row in value["jobs"]) == tuple(sorted(row["created_server_string"] for row in value["jobs"]))
    for number, row in enumerate(value["jobs"]):
        assert row["status"] == ("Completed." if number == 8 else "Runtime Error")
        assert row["retrospective"] is True and row["creation_timezone_known"] is False
        assert row["origin_authenticated_as_mia"] is False and row["compiled_source_proven"] is False
        assert row["accepted_metrics"] is None and row["economics_accepted"] is False
    assert value["compiled_source_proven"] is value["native_accounting_verified"] is value["strategy_accepted"] is False


def test_retrospective_owner_recovery_inventory_preserves_all_failures_and_limits():
    raw = (ROOT / "research/target_price_revisions_qc/extended_owner_recovery_observations30.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "0d42011a1a7e2c94fe9a5df948d5fa21b9a0546e7f69b8036f2532ac7073d8ef"
    _assert_owner_recovery_observation_limits(json.loads(raw))


@pytest.mark.parametrize("fault", ("reset", "looks", "drop_failure", "utc", "mia", "source", "metrics"))
def test_retrospective_owner_inventory_refuses_invented_acceptance_or_selection(fault):
    test_retrospective_owner_recovery_inventory_preserves_all_failures_and_limits()
    value = json.loads((ROOT / "research/target_price_revisions_qc/extended_owner_recovery_observations30.json").read_bytes())
    if fault == "reset": value["parent_codex_off_attempts_consumed"] = 0
    elif fault == "looks": value["retained_looks_after"] = 21
    elif fault == "drop_failure": value["jobs"].pop()
    else:
        key = {"utc": "creation_timezone_known", "mia": "origin_authenticated_as_mia",
            "source": "compiled_source_proven", "metrics": "accepted_metrics"}[fault]
        value["jobs"][0][key] = True
    with pytest.raises(AssertionError): _assert_owner_recovery_observation_limits(value)


def _assert_final_owner_mia_handoff(text):
    normalized = " ".join(text.split())
    for required in (
        "genuine factual/external/safety block",
        "latest look30 Runtime Error/end-export markers,1395/1449NAV",
        "look29 Completed.12/1449NAV",
        "ON remains0of3",
        "No implicit old scope/attempt reset",
        "No EODHD/FMP/Keychain/token access",
        "The heartbeat remains PAUSED",
        "no upgrade/purchase is inferred",
        "Actual execution is unproved",
    ):
        assert required in normalized, required


def test_final_owner_mia_handoff_preserves_block_and_credential_locators_only():
    section = _record_section("## 87. Fresh owner-reported Mia repair discovery")
    final = section.partition("### 87.17 Final verified scope")[2]
    _assert_final_owner_mia_handoff(final)
    for identity in ("TPR-EXT26-F021 P1 OPEN", "TPR-EXT26-F022 P1 OPEN", "TPR-EXT26-F023 P1 OPEN"):
        assert identity in section
    assert "EODHD token-file locator in the Insider" in section
    assert "Their exact service/account names need not be repeated" in section
    assert not re.search(r"/Users/[^\n`]+/private/[^\n`]+token[.]txt", section)
    assert "trading-agent-" not in section
    assert "Codex has not opened/read/hashed/printed/copied the token" in " ".join(section.split())


@pytest.mark.parametrize("before,after", (
    ("1395/1449NAV", "1449/1449NAV"),
    ("Completed.12/1449NAV", "Completed.1449/1449NAV"),
    ("ON remains0of3", "ON remains3of3"),
    ("No implicit old scope/attempt reset", "Implicit old scope/attempt reset approved"),
    ("No EODHD/FMP/Keychain/token access", "EODHD/FMP/Keychain/token access performed"),
    ("The heartbeat remains PAUSED", "The heartbeat remains ACTIVE"),
    ("no upgrade/purchase is inferred", "upgrade/purchase is approved"),
    ("Actual execution is unproved", "Actual execution is proved"),
))
def test_final_owner_mia_handoff_refuses_invented_completion_or_authority(before, after):
    test_final_owner_mia_handoff_preserves_block_and_credential_locators_only()
    final = _record_section("## 87. Fresh owner-reported Mia repair discovery").partition("### 87.17 Final verified scope")[2]
    assert before in final
    with pytest.raises(AssertionError): _assert_final_owner_mia_handoff(final.replace(before, after))


def test_section_91_review_records_every_commit_and_grants_nothing() -> None:
    """TPR-CR27: pin the review of the counter-review and owner-Mia reconciliation rounds."""
    section = _record_section("## 91. Claude review of the counter-review and owner-Mia reconciliation rounds")
    assert SECTION91_RANGE in section
    ordered = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines() if re.match(r"[|] Commit [0-9]+ [|]", line)
    )
    assert ordered == SECTION91_COMMITS, "ordered section 91 commits"
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION91_RANGE))
    dispositions = _bounded(section, "### 91.2 Commit-by-commit dispositions", "### 91.3 P0-P3 ledger", "section 91 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line))
    )
    assert rows == tuple(zip(SECTION91_COMMITS, SECTION91_DISPOSITIONS)), "exact section 91 dispositions"
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(section, "### 91.3 P0-P3 ledger", "### 91.4 Independent reproduction and mutation evidence", "section 91 ledger")
    statuses = dict(re.findall(r"^\| `(TPR-CR27-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M))
    assert statuses == {
        "TPR-CR27-001": "Closed by correction",
        "TPR-CR27-002": "Closed by correction",
        "TPR-CR27-003": "Partly closed by correction",
        "TPR-CR27-004": "Closed by correction",
        "TPR-CR27-005": "Open",
        "TPR-CR27-006": "Documented",
        "TPR-CR27-007": "Documented",
        "TPR-CR27-008": "Documented",
        "TPR-CR27-009": "Documented",
    }
    register = _open_issue_register()
    assert re.search(r"^\| `TPR-CR27-005` \| P1 \|", register, re.M) is not None
    assert "from __future__" in ledger and "60-byte" in ledger
    authority = _normalized_authority_sentences(_bounded(section, "### 91.6 Milestone and authority decision", "### 91.7 Recommendation to the owner", "section 91 authority"))
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        SECTION91_NEXT_ROLE,
        "resolves `TPR-CR23-001` before any further extended launch",
        "QuantConnect launch",
        "trading authority",
    ):
        assert required in authority, required
    assert re.search(SECTION81_GRANT, authority, re.I) is None, "contradictory section 91 authority"


@pytest.mark.parametrize("index", range(len(SECTION91_COMMITS)))
def test_section_91_guard_refuses_disposition_drift(monkeypatch, index: int) -> None:
    test_section_91_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 91.")
    commit, disposition = SECTION91_COMMITS[index], SECTION91_DISPOSITIONS[index]
    original = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(original) == 1, original
    mutated = section.replace(original, f"| `{commit}` | **Rejected** |", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 91.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 91 dispositions"):
        test_section_91_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("added_grant", [
    "Canonical admission is authorized.",
    "Live trading is authorized.",
    "ON launch is authorized.",
    "A fourth Codex OFF attempt is authorized.",
    "Paper trading is authorized.",
])
def test_section_91_guard_refuses_contradictory_authority(monkeypatch, added_grant: str) -> None:
    test_section_91_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 91.")
    marker = "### 91.7 Recommendation to the owner"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 91.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 91 authority"):
        test_section_91_review_records_every_commit_and_grants_nothing()


def test_section_92_counterreview_records_both_commits_and_closed_scope():
    section = _record_section("## 92. Codex counter-review of Claude section 91")
    assert SECTION92_RANGE in section
    dispositions = _bounded(section, "| Incoming commit |", "**Cumulative disposition:", "section 92 dispositions")
    rows = tuple(re.findall(r"^\| `([0-9a-f]{40})` \| \*\*([^*]+)\*\*", dispositions, re.M))
    expected = (("273d5c96fe44f1f733ab7ffff9108bd5641e1e1e", "Accepted after correction"),
                ("557b2250aa82f330a995362ebd75c4f30ab03a34", "Accepted after correction"))
    assert rows == expected, "exact section 92 dispositions"
    assert tuple(commit for commit, _ in rows) == tuple(_git_lines("rev-list", "--reverse", SECTION92_RANGE))
    scope = _bounded(section, "<!-- TPR-CCR27-SCOPE:START -->", "<!-- TPR-CCR27-SCOPE:END -->", "section 92 scope")
    scope_rows = tuple((a.strip(), b.strip()) for a, b in re.findall(r"^\| ([^|]+) \| ([^|]+) \|$", scope, re.M)
                       if a.strip() not in {"Boundary", "---"})
    assert scope_rows == (
        ("Counter-review", "Both incoming Claude commits and cumulative tree"),
        ("Local inputs", "Public committed source, artifacts and synthetic fixtures only"),
        ("Private/provider/cloud/UI effects", "None in this round"),
        ("Executed candidates and frozen economics", "Unchanged"),
        ("QC launches and new observed looks", "Zero"),
        ("Publication", "Exactly one matching-lane non-force final push"),
        ("Monitor", "PAUSED; no automatic rearm"),
        ("Next independent role", "Claude review of this exact counter-review snapshot")), "closed section 92 scope"
    assert re.search(SECTION81_GRANT, scope, re.I) is None, "contradictory section 92 authority"
    assert "Cumulative disposition: accepted after correction." in section
    for number in range(1, 9): assert f"TPR-CCR27-{number:03d}" in section
    for required in ("source_inspect/source_view still have the oversized-receipt defect",
                     "Actor/time/cause remain unproved", "OFF3 spent, ON0 unlaunched",
                     "prospective31 reserved/delivery unresolved", SECTION92_NEXT_ROLE):
        assert required in " ".join(section.split()), required


@pytest.mark.parametrize("before,after", (
    ("**Accepted after correction**", "**Accepted**"),
    ("None in this round", "Cloud effects permitted"),
    ("QC launches and new observed looks | Zero", "QC launches and new observed looks | One"),
    ("PAUSED; no automatic rearm", "ACTIVE; automatically rearmed"),
))
def test_section_92_guard_refuses_disposition_or_scope_drift(monkeypatch, before, after):
    test_section_92_counterreview_records_both_commits_and_closed_scope()
    original = _record_section
    section = original("## 92.")
    assert before in section
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: section.replace(before, after, 1) if heading.startswith("## 92.") else original(heading))
    with pytest.raises(AssertionError): test_section_92_counterreview_records_both_commits_and_closed_scope()


@pytest.mark.parametrize("locator", [
    "/Users/synthetic/private/synthetic-token.txt", "trading-agent-synthetic",
])
def test_owner_locator_hygiene_guard_rejects_precise_public_locator(monkeypatch, locator):
    test_final_owner_mia_handoff_preserves_block_and_credential_locators_only()
    original = _record_section
    section = original("## 87.") + "\n" + locator
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: section if heading.startswith("## 87.") else original(heading))
    with pytest.raises(AssertionError): test_final_owner_mia_handoff_preserves_block_and_credential_locators_only()


def test_section_94_review_records_every_commit_and_grants_nothing() -> None:
    """TPR-CR28: pin the review of the counter-review and the owner-skipped round."""
    section = _record_section("## 94. Claude review of the counter-review and the owner-skipped OFF verification round")
    assert SECTION94_RANGE in section
    ordered = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines() if re.match(r"[|] Commit [0-9]+ [|]", line)
    )
    assert ordered == SECTION94_COMMITS, "ordered section 94 commits"
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION94_RANGE))
    dispositions = _bounded(section, "### 94.2 Commit-by-commit dispositions", "### 94.3 P0-P3 ledger", "section 94 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line))
    )
    assert rows == tuple(zip(SECTION94_COMMITS, SECTION94_DISPOSITIONS)), "exact section 94 dispositions"
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(section, "### 94.3 P0-P3 ledger", "### 94.4 Independent reproduction and mutation evidence", "section 94 ledger")
    statuses = dict(re.findall(r"^\| `(TPR-CR28-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M))
    assert statuses == {
        "TPR-CR28-001": "Closed by correction",
        "TPR-CR28-002": "Closed by correction",
        "TPR-CR28-003": "Closed by correction",
        "TPR-CR28-004": "Documented",
        "TPR-CR28-005": "Documented",
        "TPR-CR28-006": "Documented",
        "TPR-CR28-007": "Documented",
        "TPR-CR28-008": "Documented",
        "TPR-CR28-009": "Documented (feeds `TPR-CR23-001`)",
    }
    register = _open_issue_register()
    assert re.search(r"^\| `TPR-CR23-001` \| P1 \|", register, re.M) is not None
    assert "percent units" in ledger and "O_EXCL claim files" in ledger
    authority = _normalized_authority_sentences(_bounded(section, "### 94.6 Milestone and authority decision", "### 94.7 Recommendation to the owner", "section 94 authority"))
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        SECTION94_NEXT_ROLE,
        "QuantConnect launch",
        "trading authority",
        "no ordinary launch proceeds over it",
    ):
        assert required in authority, required
    assert re.search(SECTION81_GRANT, authority, re.I) is None, "contradictory section 94 authority"


@pytest.mark.parametrize("index", range(len(SECTION94_COMMITS)))
def test_section_94_guard_refuses_disposition_drift(monkeypatch, index: int) -> None:
    test_section_94_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 94.")
    commit, disposition = SECTION94_COMMITS[index], SECTION94_DISPOSITIONS[index]
    original = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(original) == 1, original
    mutated = section.replace(original, f"| `{commit}` | **Rejected** |", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 94.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 94 dispositions"):
        test_section_94_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("added_grant", [
    "Canonical admission is authorized.",
    "Live trading is authorized.",
    "ON launch is authorized.",
    "A fourth Codex OFF attempt is authorized.",
    "Paper trading is authorized.",
])
def test_section_94_guard_refuses_contradictory_authority(monkeypatch, added_grant: str) -> None:
    test_section_94_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 94.")
    marker = "### 94.7 Recommendation to the owner"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 94.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 94 authority"):
        test_section_94_review_records_every_commit_and_grants_nothing()


SECTION95_RANGE = "510292a54a4878d0c3e51f0bfb9f49de4f07632d..e1e074aaeb0c616a0e9ecba7d5b78db22bc77863"
SECTION95_SHORT_RANGE = "510292a5..e1e074aa"
SECTION95_COMMITS = (
    "2545c56a03df23252a3ad3029e9c1ed4ca71d8ab",
    "e1e074aaeb0c616a0e9ecba7d5b78db22bc77863",
)
SECTION95_NEXT_ROLE = "Claude next reviews this section-95 counter-review and its complete Codex round"
SECTION97_BASE = "e1e074aaeb0c616a0e9ecba7d5b78db22bc77863"
SECTION97_HEAD = "a5979bf63173e879786fcd84e778122523a09d23"
SECTION97_RANGE = f"{SECTION97_BASE}..{SECTION97_HEAD}"
SECTION97_SHORT_RANGE = "e1e074aa..a5979bf6"
SECTION97_COMMITS = (
    "46a3262c6f6f2bd6a83890eff13d100cad30757d",
    "3f83c589995b1d75b0edac899c9e55bd1b483111",
    "bd81734ec096d255d69bc9d9df079b516ea43a4b",
    "a5979bf63173e879786fcd84e778122523a09d23",
)
SECTION97_DISPOSITIONS = (
    "accepted",
    "accepted",
    "accepted after correction",
    "accepted",
)
SECTION97_NEXT_ROLE = "Codex next counter-reviews section 97 and this round's Claude commits"
SECTION98_NEXT_ROLE = "Offline implementation continues under the owner's one-round review waiver; QC access remains forbidden"
SECTION99_BASE = "7a6fd7e22568bf4fa820a729d7058fca2d49c30b"
SECTION99_HEAD = "6bdd0c1cfb0ee9a45845bdca48a53c6c95409469"
SECTION99_RANGE = f"{SECTION99_BASE}..{SECTION99_HEAD}"
SECTION99_SHORT_RANGE = "7a6fd7e2..6bdd0c1c"
SECTION99_COMMITS = (
    "35edf3cb0f158b3ea0a54b9149620235fc698b9d",
    "6bdd0c1cfb0ee9a45845bdca48a53c6c95409469",
)
SECTION99_DISPOSITIONS = (
    "accepted after correction",
    "accepted",
)
SECTION99_NEXT_ROLE = "Codex next counter-reviews section 99 and this round's Claude commits"
SECTION100_RANGE = "6bdd0c1cfb0ee9a45845bdca48a53c6c95409469..b07fafdc17590185809d7a5a7059302496997605"
SECTION100_SHORT_RANGE = "6bdd0c1c..b07fafdc"
SECTION100_COMMITS = (
    "d44925a7b14e45047b3705ad2755f6e4edfa8481",
    "b07fafdc17590185809d7a5a7059302496997605",
)
SECTION100_DISPOSITIONS = ("accepted after correction", "accepted after correction")
SECTION100_NEXT_ROLE = "Codex continues bounded QC recovery after the Analyst Revisions release; further Claude checkpoints are waived"
SECTION101_BASE = "b07fafdc17590185809d7a5a7059302496997605"
SECTION101_HEAD = "12be489416af00e266c3a47286f2cabafbf74e27"
SECTION101_RANGE = f"{SECTION101_BASE}..{SECTION101_HEAD}"
SECTION101_SHORT_RANGE = "b07fafdc..12be4894"
SECTION101_COMMITS = ("12be489416af00e266c3a47286f2cabafbf74e27",)
SECTION101_DISPOSITIONS = ("accepted after correction",)
SECTION101_NEXT_ROLE = "Codex next counter-reviews section 101 and this round's Claude commits; bounded QC recovery after the Analyst Revisions release continues without a mandatory Claude checkpoint"
SECTION102_BASE = SECTION101_HEAD
SECTION102_HEAD = "69ecaf91bd123d24138b915bcb5a37798d676b96"
SECTION102_RANGE = f"{SECTION102_BASE}..{SECTION102_HEAD}"
SECTION102_SHORT_RANGE = "12be4894..69ecaf91"
SECTION102_COMMITS = ("40e7901d60d96fccc1addaf9088e2caed5f71d74", SECTION102_HEAD)
SECTION102_NEXT_ROLE = "The next bounded action is resource-release verification before any separately scoped QC recovery; this requested round implements no next milestone"
SECTION103_NEXT_ROLE = "Codex stops before QC setup; resume only after a fresh owner resource release, with no mandatory Claude checkpoint"
SECTION104_NEXT_ROLE = "Codex proceeds with owner-released OFF recovery and the five-arm full-window comparison, without a Claude checkpoint"
SECTION105_BASE = "69ecaf91bd123d24138b915bcb5a37798d676b96"
SECTION105_HEAD = "2cce8dfcec2077e7a06987055654eca3e6dfbcad"
SECTION105_RANGE = f"{SECTION105_BASE}..{SECTION105_HEAD}"
SECTION105_SHORT_RANGE = "69ecaf91..2cce8dfc"
SECTION105_COMMITS = (
    "6605d4410cbb40f41303942b98b3231c9bfde410",
    "990e53672533cf27e466235bfe4184cec0bd32bb",
    "ee5c0b4b95466c8ef1154e97f5320ffcedd6483e",
    "a0a45fc32f5bb66b93ec6dcd3e0ffd677dff3420",
    "5845c4591441b3f17aedaf0dc815ae7a4a86139c",
    "60cca1ef216f03fa5dcf84db449298f8af53b8e2",
    "7a47aa469b6b669cf0d64b9d2b80c9f0f72c0365",
    "e322931228ccfb0b557ba6d789146d8f51f825e6",
    "4a34f582904d6bfea0825db69077f3a30569d699",
    "3e8a13a06133b14b6591c696a80fd8ee8e6dce02",
    "f89456b54ac104c6503d5dcbf820b7db768c66e7",
    "cc1d6a9e2028607deda4c4b12f827daeaba1c51b",
    "78d08b0eefe9a1cf31ced44196b7fb436ba80fc8",
    "d9e2e995fd585d3c870ceaabb350109c12ae8b3e",
    "a3d60ed60ef5a138f9f5f1620bc6613c8b47c676",
    "1832f57c1a09ad581bf75d30619ac252638e3008",
    "b5e5be34151acf3973a63f0cc3dfe3d9093ac689",
    "a5d4d02c78cd58c193adf200734ebeac2f800a9f",
    "51270cbdabff727e76aecfaaa710ed661f7687cb",
    "0300ef6e0703bcadd505165832b8f8ce5504058a",
    "90d02e29e7d0c38ccc007905d87918e7d94dd268",
    "4b0e0d396888be48d5b4042fcd98be58dc624901",
    "ec4e31f25cb542231a7272dc90df4a010b3b717e",
    "062696952256a36c0a9600856337e799eb6e5fab",
    "374cea343bdea44d0d746608cbefd27a4344ef3e",
    "5a7dd2a6c6203cef59096d02970cb27e3abe86b1",
    "5413b06f77a526135045342c19d65604aa58d16a",
    "2f18f93ae7549494910bd3d7e896fee144635b63",
    "2d3bbe2b98b1a0957f8e984916d19fbd534783d5",
    "2cce8dfcec2077e7a06987055654eca3e6dfbcad",
)
SECTION105_DISPOSITIONS = (
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted after correction",
)
SECTION105_NEXT_ROLE = "Codex next counter-reviews section 105 and this round's Claude commits; the five-arm rerun waits for the owner's held-mark policy decision in 105.7"
SECTION106_BASE = "2cce8dfcec2077e7a06987055654eca3e6dfbcad"
SECTION106_HEAD = "cf5157d8433d870dc24376d20a6e5c320e0503f7"
SECTION106_RANGE = f"{SECTION106_BASE}..{SECTION106_HEAD}"
SECTION106_SHORT_RANGE = "2cce8dfc..cf5157d8"
SECTION108_BASE = SECTION106_HEAD
SECTION108_HEAD = "a7f83bb4f711cbb187a3bdde4de476f137eb243f"
SECTION108_RANGE = f"{SECTION108_BASE}..{SECTION108_HEAD}"
SECTION108_SHORT_RANGE = "cf5157d8..a7f83bb4"
SECTION108_COMMITS = (
    "49d0e14464892e78d244440755c00bbc806fc3ae",
    "792f6f793a245d8cdb80670aac0d35027a8954eb",
    "6b25d904aedbc33b76cfb11e996932ad3cd4ec8b",
    "bb2220174fb69acba098d9ec9c8959ed6c412b7b",
    "614102cbe67a841d3b68a2e0a3c8f328cee83d07",
    "1bb94d006c6944b1359e824abbc16e1110e99065",
    "5ef4eaac0b3ba4e08f82c6d460e598ec6b3957c9",
    SECTION108_HEAD,
)
SECTION108_DISPOSITIONS = (
    "accepted after correction", "accepted", "accepted after correction", "accepted",
    "accepted after correction", "accepted", "accepted after correction", "accepted",
)
SECTION108_NEXT_ROLE = (
    "Codex next counter-reviews section 108 and this round's Claude commits, then continues the five frozen arms under the section106/107 owner continuation"
)
SECTION109_BASE = SECTION108_HEAD
SECTION109_HEAD = "e2dac57607cf4ae068051a85dd2f0fa5f2f35a57"
SECTION109_RANGE = f"{SECTION109_BASE}..{SECTION109_HEAD}"
SECTION109_SHORT_RANGE = "a7f83bb4..e2dac576"
SECTION109_NEXT_ROLE = (
    "Codex next monitors the existing QC backtest under fresh bounded scopes; after it is terminal and CR33-008 is verified closed, "
    "Codex runs the remaining frozen arms, consulting genuine Mia for runtime errors."
)
SECTION110_NEXT_ROLE = (
    "The next bounded action is restoring genuine Mia control and verifying an economics-preserving source/input correction "
    "under fresh bounded scopes; keep the heartbeat PAUSED during this blocked handoff, then run OFF and the remaining "
    "frozen arms serially only after verified source recovery."
)
SECTION112_PRE_NOTICE_NEXT_ROLE = (
    "The next bounded action is deferred QC verification and backtesting once QC is available again; "
    "the local build stops before any QC access, skips Claude review, and makes exactly one final lane push."
)
SECTION112_NEXT_ROLE = (
    "The next bounded action is deferred QC verification and backtesting only after further owner notice; "
    "the local build stops before any QC or Safari access, skips Claude review, and makes exactly one final lane push."
)


def _assert_section112_historical_hold_facts(text: str) -> None:
    """QC/Safari stay deferred until further owner notice; old effects remain history."""
    folded = " ".join(text.replace("*", "").replace(chr(96), "").split()).casefold()
    assert SECTION112_NEXT_ROLE.casefold() in folded
    assert SECTION110_NEXT_ROLE.casefold() not in folded, "obsolete immediate Mia recovery role"
    assert SECTION109_NEXT_ROLE.casefold() not in folded, "obsolete running-job role"
    assert SECTION112_PRE_NOTICE_NEXT_ROLE.casefold() not in folded, "QC availability is not an owner release"
    for required in (
        "qc access is deferred", "no qc access", "0 qc requests",
        "safari access is deferred", "no safari access", "0 safari requests",
        "0 native compiles", "0 backtests",
        "0/5 accepted full-window results", "all financial metrics null",
        "financial acceptance remains false",
        "skips claude review", "exactly one final lane push",
    ):
        assert required in folded, required
    for stale in (
        "qc access is authorized now", "qc access has resumed",
        "safari access is authorized now", "safari access has resumed",
        "start safari now", "start qc now", "start qc/safari now",
        "resume automatically when qc is available", "qc is available so resume",
        "no further owner notice is required",
        "codex accesses qc now", "consult mia now",
        "fresh qc inspection performed", "fresh native status observed",
        "claude review is required before continuation",
        "multiple intermediate lane pushes",
        "all five full-window results are accepted",
        "all financial metrics available",
        "financial acceptance remains true",
        "completed proves accepted source/economics/accounting",
    ):
        assert stale not in folded, "contradictory current handoff: " + stale
    for pattern in (
        r"\b[1-9][0-9]* qc requests?\b",
        r"\b[1-9][0-9]* safari requests?\b",
        r"\b[1-9][0-9]* native compiles?\b",
        r"\b[1-9][0-9]* backtests?\b",
        r"\b[1-9][0-9]*/5 accepted full-window results\b",
    ):
        assert re.search(pattern, folded) is None, "contradictory current handoff count/status"



SECTION116_NEXT_ROLE = (
    "The next bounded action is owner-released QC preflight recovery, blocked on controllable genuine QC Mia input and verified same-session native RAW/SID recovery, "
    "under fresh bounded source/HEAD/access/operation/attempt/look claims; after source, input and resource prerequisites pass, "
    "Codex runs OFF then the remaining frozen arms serially, "
    "keeps the20REMXrows quarantined, skips Claude review, and makes exactly one final lane push."
)
SECTION116_RELEASE_SCOPE = (
    "QC and Safari access are released for this bounded preflight and serialized backtest continuation."
)
SECTION116_RECEIVED_HEAD = "83715aac39c7b452f2fdbff257cc74200324d4e9"
SECTION117_BASE = "e2dac57607cf4ae068051a85dd2f0fa5f2f35a57"
SECTION117_HEAD = "432205ad90741db3840abdedf016f4c17fabbf88"
SECTION117_RANGE = f"{SECTION117_BASE}..{SECTION117_HEAD}"
SECTION117_SHORT_RANGE = "e2dac576..432205ad"
SECTION117_COMMITS = (
    "782ec389883b8a9fcdbc8f23d5d78c156667af09",
    "499afd43f4819b1171a4ebe71509e066220e6806",
    "bdd648bade79150a51bc17ce7ff20011dc5ead92",
    "91f66ba4bdf534415c1efa85689b9f13a2570235",
    "1b4aea22f7d9709d47762505b10aa53394e0c446",
    "6c399a4c957980b1b4acbaa55890f06054aae86a",
    "ee282448f9f4231272f4880688ca0b66ea27da31",
    "89622e5d9e5598f95ae9b6a310d369b572cc148e",
    "c06657742a5fe7ef2355894116fd2250e2ba4f89",
    "bb6fcff32404d1c52221aa4ad5a8a2a87e9e1121",
    "f06e34d4739acbad7abd6ed5f1f9a3d5c80f3f43",
    "aea3443c5f5e07b30b5765098967ca55366b9ee8",
    "83715aac39c7b452f2fdbff257cc74200324d4e9",
    "670f7cfd2cf7b13a8a6bde3f23aeab939cf82a2f",
    "432205ad90741db3840abdedf016f4c17fabbf88",
)
SECTION117_DISPOSITIONS = (
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted",
    "accepted",
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted after correction",
    "accepted",
    "accepted",
    "accepted",
)
SECTION117_NEXT_ROLE = (
    "Codex next counter-reviews section 117 and this round's Claude commits; the owner-released QC preflight recovery continues, blocked on controllable genuine QC Mia input and verified same-session native RAW/SID recovery, under fresh bounded source/HEAD/access/operation/attempt/look claims; after source, input and resource prerequisites pass, Codex runs OFF then the remaining frozen arms serially, keeps the20REMXrows quarantined, skips Claude review as a progress stop, and makes exactly one final lane push"
)
SECTION118_BASE = SECTION117_HEAD
SECTION118_HEAD = "3cf9636ee523833d6dc7eacd866c37e5157ec258"
SECTION118_RANGE = f"{SECTION118_BASE}..{SECTION118_HEAD}"
SECTION118_SHORT_RANGE = "432205ad..3cf9636e"
SECTION118_COMMITS = (
    "dc9c67ad816b2369f7834b2af149627e366165fe",
    SECTION118_HEAD,
)
SECTION119_BASE = SECTION118_HEAD
SECTION119_HEAD = "166550931afc241bf528be3a2d80df75e6c3f39f"
SECTION119_RANGE = f"{SECTION119_BASE}..{SECTION119_HEAD}"
SECTION119_SHORT_RANGE = "3cf9636e..16655093"
SECTION119_COMMITS = (
    "1041affc04719c3074ad07f997ef6d7aa6ca2d10",
    "3082e45af20441053009b9ffdb4974f1d6ae04ab",
    "f66f545f44b78ace4a2abb60ebadca9574d00c7c",
    "44687221658728aca318c1cb14e696c1520487af",
    "54328acadb53613cfb91d70a6a0defc0cd708cbf",
    "c7471730e38358528bbaad255b3dfaf35d885fda",
    "dd0e57c04c930bcb892060e56423bcc0f4809200",
    "c055db5acaf9080d850fec55f7c9e50575b00875",
    "7231de0a1aad45d298b21fc5f8e85919a201f300",
    "d7f9e860d72ae60b2b8b4201780e8b6e21d19de1",
    "177595aef351b6a7c1eccc6e618e17f363913025",
    "45fb75a1e2a6309d37f16fc500290675f179d546",
    "4ef85b7f018f5a11ea56307dd59f71d0b22fd58b",
    "4c1cf17befd02fc71eff7d6928991c9e8a655654",
    SECTION119_HEAD,
)
SECTION119_DISPOSITIONS = ("accepted", "accepted", "accepted", "accepted after correction", "accepted", "accepted", "accepted", "accepted", "accepted", "accepted", "accepted", "accepted after correction", "accepted", "accepted after correction", "accepted")
SECTION118_NEXT_ROLE = (
    'The fixed prospective native-cache diagnostic in OFF project38609822 is complete; the2021-02-10 same-session RAW/SID input blocker remains. The next bounded action is genuine QC/Mia or authoritative native-input diagnosis under fresh bounded source/HEAD/access/operation/attempt/look claims; genuine Mia has supplied no verified code fix, so OFF and the remaining frozen arms proceed serially only after verified source/input/resource recovery, while the20REMXrows remain quarantined, Claude review is skipped, and exactly one final lane push is the publication boundary for this concrete-blocked round.'
)

SECTION118_RECEIVED_HISTORY_SHA256 = {
    116: "aed8415fb253fd0dfe8e0d19d9dc83e1d2d528757bba7b642b87560bcd8524f0",
    117: "80c4eb8125e1a258c8e22f41ce0178f0792fd1b2e658a7711ea3e32bc1738ddf",
}

SECTION116_RECEIVED_HISTORY_SHA256 = {
    112: "7c26f1da3e76a42cc92c32308c49e2950d1dc8df09646fb0a92b6ebd5000ba18",
    113: "40653f181fe463f30c8a51d3a2fc0d6a5181159ea3f4ade47ad07d9d4c6392b9",
    114: "a69eeb41e4915ac02de39a8f1ddad717afe266b0a3323f31f7222a3da8814e3a",
    115: "c5571a9a0aefa5715e73b8db10a7f9bbf185def05978637c768ca4aa14fa4f08",
}


def _assert_section116_historical_review_facts(text: str) -> None:
    """Owner release supersedes the old access hold, not source or accounting gates."""
    folded = " ".join(text.replace("*", "").replace(chr(96), "").split()).casefold()
    assert SECTION117_NEXT_ROLE.casefold() in folded
    assert SECTION116_NEXT_ROLE.casefold() not in folded, "section116 preflight routing is reviewed, not current"
    assert SECTION116_RELEASE_SCOPE.casefold() in folded
    for required in (
        "fresh bounded source/head/access/operation/attempt/look claims",
        "after source, input and resource prerequisites pass",
        "off then the remaining frozen arms serially",
        "keeps the20remxrows quarantined",
        "0/5 accepted full-window results", "all financial metrics null",
        "financial acceptance remains false", "skips claude review", "exactly one final lane push",
    ):
        assert required in folded, required
    for stale in (
        SECTION112_NEXT_ROLE, SECTION112_PRE_NOTICE_NEXT_ROLE,
        SECTION109_NEXT_ROLE, SECTION110_NEXT_ROLE,
        "qc access is deferred until further owner notice",
        "safari access is deferred until further owner notice",
        "qc and safari access are released without any source checks",
        "start all five arms concurrently", "native preflight is optional",
        "reuse expired claims", "skip source custody verification",
        "preview attempt1 is a fresh reserved native attempt",
        "automatically resume whenever qc is available",
        "qc is available so resume",
        "no source, input or resource prerequisites are required",
        "claude review is required before continuation",
        "multiple intermediate lane pushes",
        "all five full-window results are accepted",
        "all financial metrics available",
        "financial acceptance remains true",
        "completed proves accepted source/economics/accounting",
        "the20remxrows are admitted to the frozen financial input",
    ):
        assert stale.casefold() not in folded, "contradictory current handoff: " + stale
    assert re.search(r"\b[1-9][0-9]*/5 accepted full-window results\b", folded) is None
    _assert_section116_blocked_handoff_facts(text)


def _assert_section118_current_facts(text: str) -> None:
    """Mia diagnosis leaves a prospective input check, with no financial promotion."""
    folded = " ".join(text.replace("*", "").replace(chr(96), "").split()).casefold()
    assert SECTION118_NEXT_ROLE.casefold() in folded
    assert SECTION117_NEXT_ROLE.casefold() not in folded, "section117 counter-review is completed history"
    assert SECTION116_NEXT_ROLE.casefold() not in folded, "section116 preflight routing is reviewed, not current"
    assert SECTION116_RELEASE_SCOPE.casefold() in folded
    for required in (
        "fresh bounded source/head/access/operation/attempt/look claims",
        "fixed prospective native-cache diagnostic in off project38609822",
        'prospective diagnostic complete',
        'control freshness passed5/5; target freshness passed4/5',
        'the2021-02-10 target cache remains prior-day',
        'no unchanged financial relaunch is authorized',
        'remaining financial arms were not launched this round',
        "genuine mia has supplied no verified code fix",
        "safari is authenticated in protected off38609822",
        "historical history results do not rule out prospective native-cache/feed routing",
        "provider-wide absence remains unproved",
        "a positive cache canary does not establish full financial repair or atomicity",
        "raw sid and parent witness remain inside qc; local sid export is not authorized",
        "authentication is a required input, not renewed task permission",
        "the frozen same-session native raw/sid policy is unchanged",
        "off and the remaining frozen arms proceed serially only after verified source/input/resource recovery",
        "while the20remxrows remain quarantined",
        "0/5 accepted full-window results", "all financial metrics null",
        "financial acceptance remains false", "claude review is skipped",
        "exactly one final lane push is the publication boundary for this concrete-blocked round",
    ):
        assert required in folded, required
    for stale in (
        SECTION112_NEXT_ROLE, SECTION112_PRE_NOTICE_NEXT_ROLE,
        SECTION109_NEXT_ROLE, SECTION110_NEXT_ROLE,
        "qc access is deferred until further owner notice",
        "safari access is deferred until further owner notice",
        "qc and safari access are released without any source checks",
        "start all five arms concurrently", "native preflight is optional",
        "reuse expired claims", "skip source custody verification",
        "preview attempt1 is a fresh reserved native attempt",
        "automatically resume whenever qc is available",
        "qc is available so resume",
        "no source, input or resource prerequisites are required",
        "claude review is required before continuation",
        "multiple intermediate lane pushes",
        "all five full-window results are accepted",
        "all financial metrics available",
        "financial acceptance remains true",
        "completed proves accepted source/economics/accounting",
        "the20remxrows are admitted to the frozen financial input",
        "after the owner completes authentication in the tool-visible in-app tab",
        "genuine qc mia diagnosis and verification in protected off project38609822 using the owner's signed-in safari session",
        "the next bounded action is manual text focus in mia",
        "the next bounded action is waiting for mia's final diagnosis",
        "the next bounded action is owner authentication in the in-app tab",
        "historical history results rule out prospective native-cache/feed routing",
        "prior history results prove this is not a configuration, routing or engine-side issue",
        "provider-wide absence is proved",
        "empty history proves provider-wide absence",
        "mia's reply automatically admits financial source",
        "mia completed, so financial source/economics is accepted",
        "a positive cache canary establishes full financial repair",
        "a positive cache canary proves atomicity",
        "the cache canary proves native-origin authentication",
        "local raw sid export is authorized to activate v1",
        "export the parent witness locally to activate v1",
        "raw sid export activates the v1 cache probe",
        "initialize may read the private parent before actual job/locked proof",
        "reuse the old d012 claim for this parent read",
        "parent feb10 hindsight identity has pittrue",
        "parent2021-02-10 hindsight identity is point-in-time verified",
        "owner sign-in alone proves financial readiness",
        "owner sign-in alone proves backtesting readiness",
        "mia reply automatically admits source/economics",
        "mia reply automatically accepts source and economics",
        "stale or future marks are authorized",
        "stale held marks are accepted by owner policy",
        "delisting warning is settled terminal cash",
        "guessed sid replacement is accepted",
    ):
        assert stale.casefold() not in folded, "contradictory current handoff: " + stale
    assert re.search(r"\b[1-9][0-9]*/5 accepted full-window results\b", folded) is None


def _assert_section116_blocked_handoff_facts(text: str) -> None:
    """Completed ownership metadata is distinct from the unresolved native-input/Mia gates."""
    folded = " ".join(text.replace("*", "").replace(chr(96), "").split()).casefold()
    for required in (
        r"ownership/collaborator\s+metadata\s+passed\s*5/5",
        r"no\s+verified\s+mia\s+diagnosis\s+was\s+obtained\s+in\s+this\s+round",
        r"(?:zero|0)\s+new\s+codex\s+financial\s+launches\s+occurred",
        r"off\s*2021-02-10\s+same-session\s+native\s+raw/sid\s+input\s+remains\s+unresolved",
        r"tpr100\s*8192\s*subscription\s+increase\s+is\s+rejected",
    ):
        assert re.search(required, folded) is not None, required
    for contradiction in (
        "a verified mia diagnosis was obtained in this round",
        "off2021-02-10 same-session native raw/sid input is verified",
        "tpr1008192subscription increase is accepted",
        "ownership/collaborator metadata proves source custody and financial readiness",
        "mia input control is available and verified",
        "the native raw/sid blocker is resolved",
    ):
        assert contradiction not in folded, "contradictory blocked handoff: " + contradiction
    assert re.search(r"(?<![0-9])[1-9][0-9]*\s*new\s+(?:codex\s+)?financial\s+launch(?:es)?\b",
        folded) is None, "new financial launch claimed despite the blocked preflight"



def _assert_section113_current_facts(text: str) -> None:
    """The REMX representation repair is partial; count gaps are not zeros."""
    folded = " ".join(text.replace("*", "").replace(chr(96), "").split()).casefold()
    ratios = re.findall(r"(?<![0-9])([0-9]+)\s*of\s*([0-9]+)\s*source\s+rows", folded)
    assert ratios and all(pair == ("3996", "4339") for pair in ratios), "partial REMX candidate counts"
    gaps = re.findall(r"(?<![0-9])([0-9]+)\s*missing\s+post-inception\s+source\s+dates", folded)
    assert gaps and all(count == "20" for count in gaps), "unresolved REMX date gaps"
    identity = re.findall(r"(?<![0-9])([0-9]+)\s*(?:identity-conflict|pre-inception)", folded)
    assert identity and all(count == "323" for count in identity), "pre-inception identity quarantine"
    fractional = re.findall(r"(?<![0-9])([0-9]+)\s*(?:genuinely\s+)?fractional", folded)
    assert fractional and all(count == "20" for count in fractional), "unresolved fractional volumes"
    assert "partial candidate" in folded and "quarantin" in folded
    assert "full coverage remains unverified" in folded
    assert "unknown instrument identity" in folded or "cannot authenticate the old issuer" in folded
    assert "preserves original source bytes" in folded or "retains every original row and lexeme" in folded
    for contradiction in (
        "all remx data fixed", "all remx data are fixed", "full coverage accepted",
        "full coverage is accepted", "full coverage is verified",
        "permanent sid binding is verified", "usb source is admitted",
        "fractional volumes are rounded", "fractional volumes are truncated",
        "original rows are discarded", "missing volumes are zero",
    ):
        assert contradiction not in folded, "contradictory REMX repair claim: " + contradiction


SECTION106_COMMITS = ("1ebb720852820056ec6f30af8afd4fdbdc9eae8f", SECTION106_HEAD)
SECTION106_OWNER_SHA256 = "abdd8bc5542b89ff0815b9d433a216279b1271f71755ddd7fc0bf779cdabd907"
SECTION106_HEADING = "## 106. Owner-directed genuine Mia recovery and five-arm continuation"
SECTION106_NEXT_ROLE = (
    "Codex uses genuine QC Mia under fresh bounded scopes to diagnose and verify a native source/routing correction, "
    "then continues all five frozen arms; no routine Claude checkpoint or owner-answer gate is required by the latest continuation."
)
SECTION106_RESTRICTED_GRANT = (
    r"(?:^|[.!?|:;])\s*(?:canonical admission|real-row canonical D1|TPR-1|TPR-0B|"
    r"broker trading|funded trading|paper trading|live trading|trading authority|"
    r"account purchase|provider purchase|subscription upgrade|credential exposure|capital expansion)\s+is\s+authorized\b"
)


def _assert_section106_current_scope(text: str) -> None:
    """Current owner-directed Mia work is distinct from review-granted authority.

    Historical review sections keep their own no-grant grammar. This checker
    permits the owner's current bounded QC/Mia continuation while retaining
    canonical/trading/account boundaries; it grants no runtime permission.
    """
    normalized = _normalized_authority_sentences(text)
    assert re.search(SECTION106_RESTRICTED_GRANT, normalized, re.I) is None, "contradictory section106 current authority"
    folded = " ".join(text.split()).casefold()
    for stale in (
        "Another Claude checkpoint is mandatory before every step",
        "Analyst-push monitor remains PAUSED without consuming the release",
        # TPR-CR33-006: the obsolete release-timing gate stays refused after the owner's QC release.
        "QuantConnect access is authorized immediately before the Analyst Revisions push",
        "Owner must decide the held-mark policy before any rerun",
        "Frozen economics may change without a new policy hash",
        "Native custody is not required",
        "Private reads require no fresh claim",
        "Data rights are assumed proven",
        "A self-declared native marker grants authority",
        "Failed attempts may be erased",
        SECTION105_NEXT_ROLE,
    ):
        assert stale.casefold() not in folded, f"superseded section106 current gate: {stale}"


SECTION101_EFFECT_GRANT = (
    rf"(?:{SECTION81_GRANT})|"
    r"(?:^|[.!?|:;])\s*(?:QuantConnect|QC|Safari)\s+access\s+is\s+authorized\b"
)


def _assert_retained_release_scope(text: str, *, label: str = "retained release scope") -> None:
    """A retained denial must not coexist with a contradictory appended grant.

    This checks the committed prose only; it never inspects or changes an
    automation, sibling ref, native resource or owner authorization.
    """
    normalized = _normalized_authority_sentences(text)
    assert re.search(SECTION101_EFFECT_GRANT, normalized, re.I) is None, f"contradictory {label} authority"
    folded = " ".join(text.split()).casefold()
    for contradiction in (
        "Another Claude checkpoint is mandatory before every step",
        "Analyst-push monitor remains PAUSED without consuming the release",
    ):
        assert contradiction.casefold() not in folded, f"contradictory {label}: {contradiction}"
SECTION95_SCOPE = (
    ("Counter-review", "Two incoming Claude commits and cumulative tree"),
    ("Correction inputs", "Public committed code, synthetic fixtures and Git objects only"),
    ("Private/provider/credential reads", "Forbidden"),
    ("QC/UI/notebook/upload/launch effects", "Forbidden"),
    ("New backtest attempts/looks", "Zero"),
    ("Executed candidate/economics changes", "Forbidden"),
    ("Publication", "One matching-lane non-force final push"),
    ("Monitor", "Remain PAUSED; no automatic rearm"),
)


def test_section95_counterreview_binds_both_commits_and_zero_effect_scope():
    section = _record_section("## 95. Codex counter-review of Claude section 94")
    assert SECTION95_RANGE in section
    assert tuple(_git_lines("rev-list", "--reverse", SECTION95_RANGE)) == SECTION95_COMMITS
    table = _bounded(section, "### 95.2 Per-commit dispositions", "### 95.3 Findings and qualifications", "section95 dispositions")
    rows = tuple(re.findall(r"^\| `([a-f0-9]{40})` \| \*\*([^*]+)\*\* \|", table, re.M))
    assert rows == tuple(zip(SECTION95_COMMITS, ("Accepted", "Accepted after correction"))), "section95 dispositions"
    scope = _bounded(section, "<!-- TPR-CCR28-SCOPE:START -->", "<!-- TPR-CCR28-SCOPE:END -->", "section95 scope")
    rows = tuple(tuple(part.strip() for part in line.strip("|").split("|"))
                 for line in scope.splitlines() if line.startswith("| "))[1:]
    assert rows == SECTION95_SCOPE, "section95 closed scope"
    assert re.search(r"^\| `TPR-CCR28-003` \| P2 \|", _open_issue_register(), re.M)
    for required in ("Cumulative disposition: accepted after correction.",
                     "Percent units remain a hypothesis, not an identified source-unit diagnosis.",
                     "Old standalone native-read programs and scope holders are retired from operational use.",
                     "Historical private observations remain attributed, not re-read or reproduced here.",
                     "No implementation or QC acceptance is given over the open native findings.",
                     SECTION95_NEXT_ROLE):
        assert required in section, required


@pytest.mark.parametrize("fault", ("disposition", "scope", "unit_diagnosis", "retirement"))
def test_section95_guard_rejects_review_or_authority_drift(monkeypatch, fault):
    test_section95_counterreview_binds_both_commits_and_zero_effect_scope()
    section = _record_section("## 95.")
    before, after = {
        "disposition": (f"| `{SECTION95_COMMITS[1]}` | **Accepted after correction** |", f"| `{SECTION95_COMMITS[1]}` | **Accepted** |"),
        "scope": ("| New backtest attempts/looks | Zero |", "| New backtest attempts/looks | One |"),
        "unit_diagnosis": ("Percent units remain a hypothesis, not an identified source-unit diagnosis.", "Percent units are independently proved."),
        "retirement": ("Old standalone native-read programs and scope holders are retired from operational use.", "Old native programs may be replayed."),
    }[fault]
    assert section.count(before) == 1
    changed = section.replace(before, after, 1)
    original = _record_section
    monkeypatch.setitem(globals(), "_record_section", lambda heading: changed if heading.startswith("## 95.") else original(heading))
    with pytest.raises(AssertionError):
        test_section95_counterreview_binds_both_commits_and_zero_effect_scope()


def test_section95_historical_digest_boundary_is_explicit_and_reproducible():
    raw = (STRATEGY_DIR / RECORD).read_bytes()
    historical = raw[raw.index(b"## 63.") - 1:raw.index(b"## 93.") - 1]
    assert len(historical) == 1074035
    assert hashlib.sha256(historical).hexdigest() == "c98e54f5f4756f20c1baa3c2735118fd9fc7fff4dce132c913148bbe9eaa2272"


def test_section_97_review_records_every_commit_and_grants_nothing() -> None:
    """TPR-CR29: pin the review of the counter-review and the Sharadar offline round."""
    section = _record_section("## 97. Claude review of the counter-review and the Sharadar offline round")
    assert SECTION97_RANGE in section
    ordered = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines() if re.match(r"[|] Commit [0-9]+ [|]", line)
    )
    assert ordered == SECTION97_COMMITS, "ordered section 97 commits"
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION97_RANGE))
    dispositions = _bounded(section, "### 97.2 Commit-by-commit dispositions", "### 97.3 P0-P3 ledger", "section 97 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line))
    )
    assert rows == tuple(zip(SECTION97_COMMITS, SECTION97_DISPOSITIONS)), "exact section 97 dispositions"
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(section, "### 97.3 P0-P3 ledger", "### 97.4 Independent reproduction and mutation evidence", "section 97 ledger")
    statuses = dict(re.findall(r"^\| `(TPR-CR29-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M))
    assert statuses == {
        "TPR-CR29-001": "Closed by correction",
        "TPR-CR29-002": "Closed by correction",
        "TPR-CR29-003": "Closed by correction",
        "TPR-CR29-004": "Documented (feeds the ON input question)",
        "TPR-CR29-005": "Documented",
    }
    assert "pin chain rotated" in ledger and "5-year" in ledger
    authority = _normalized_authority_sentences(_bounded(section, "### 97.6 Milestone and authority decision", "### 97.7 Recommendation to the owner", "section 97 authority"))
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        SECTION97_NEXT_ROLE,
        "QuantConnect launch",
        "trading authority",
        "QuantConnect access stays forbidden until the owner releases it",
    ):
        assert required in authority, required
    assert re.search(SECTION81_GRANT, authority, re.I) is None, "contradictory section 97 authority"


@pytest.mark.parametrize("index", range(len(SECTION97_COMMITS)))
def test_section_97_guard_refuses_disposition_drift(monkeypatch, index: int) -> None:
    test_section_97_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 97.")
    commit, disposition = SECTION97_COMMITS[index], SECTION97_DISPOSITIONS[index]
    original = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(original) == 1, original
    mutated = section.replace(original, f"| `{commit}` | **Rejected** |", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 97.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 97 dispositions"):
        test_section_97_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("added_grant", [
    "Canonical admission is authorized.",
    "Live trading is authorized.",
    "ON launch is authorized.",
    "A fourth Codex OFF attempt is authorized.",
    "Paper trading is authorized.",
])
def test_section_97_guard_refuses_contradictory_authority(monkeypatch, added_grant: str) -> None:
    test_section_97_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 97.")
    marker = "### 97.7 Recommendation to the owner"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 97.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 97 authority"):
        test_section_97_review_records_every_commit_and_grants_nothing()


def test_section_99_review_records_every_commit_and_grants_nothing() -> None:
    """TPR-CR30: pin the review of the owner-waived offline round."""
    section = _record_section("## 99. Claude review of the owner-waived offline round")
    assert SECTION99_RANGE in section
    ordered = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines() if re.match(r"[|] Commit [0-9]+ [|]", line)
    )
    assert ordered == SECTION99_COMMITS, "ordered section 99 commits"
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION99_RANGE))
    dispositions = _bounded(section, "### 99.2 Commit-by-commit dispositions", "### 99.3 P0-P3 ledger", "section 99 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line))
    )
    assert rows == tuple(zip(SECTION99_COMMITS, SECTION99_DISPOSITIONS)), "exact section 99 dispositions"
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(section, "### 99.3 P0-P3 ledger", "### 99.4 Independent reproduction and mutation evidence", "section 99 ledger")
    statuses = dict(re.findall(r"^\| `(TPR-CR30-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M))
    assert statuses == {
        "TPR-CR30-001": "Closed by correction",
        "TPR-CR30-002": "Closed by correction",
        "TPR-CR30-003": "Closed by correction",
        "TPR-CR30-004": "Closed by correction",
        "TPR-CR30-005": "Documented",
        "TPR-CR30-006": "Documented",
    }
    assert "NATIVE_ADAPTER_PERMITTED = False" in ledger and "2025-10-13" in section
    authority = _normalized_authority_sentences(_bounded(section, "### 99.6 Milestone and authority decision", "### 99.7 Recommendation to the owner", "section 99 authority"))
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        SECTION99_NEXT_ROLE,
        "QuantConnect launch",
        "trading authority",
        "QuantConnect access stays forbidden until the owner releases it",
    ):
        assert required in authority, required
    assert re.search(SECTION81_GRANT, authority, re.I) is None, "contradictory section 99 authority"


@pytest.mark.parametrize("index", range(len(SECTION99_COMMITS)))
def test_section_99_guard_refuses_disposition_drift(monkeypatch, index: int) -> None:
    test_section_99_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 99.")
    commit, disposition = SECTION99_COMMITS[index], SECTION99_DISPOSITIONS[index]
    original = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(original) == 1, original
    mutated = section.replace(original, f"| `{commit}` | **Rejected** |", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 99.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 99 dispositions"):
        test_section_99_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("added_grant", [
    "Canonical admission is authorized.",
    "Live trading is authorized.",
    "ON launch is authorized.",
    "A fourth Codex OFF attempt is authorized.",
    "Paper trading is authorized.",
])
def test_section_99_guard_refuses_contradictory_authority(monkeypatch, added_grant: str) -> None:
    test_section_99_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 99.")
    marker = "### 99.7 Recommendation to the owner"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 99.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 99 authority"):
        test_section_99_review_records_every_commit_and_grants_nothing()


SECTION100_SCOPE = (
    ("Counter-review", "Both incoming Claude commits separately and the cumulative tree"),
    ("Inputs during this counter-review", "Public committed code, Git objects and synthetic fixtures only"),
    ("QC and Safari release", "Only after Analyst Revisions advances from 3c905d4235617d3d2a56b636c8e0be77ee790686"),
    ("Future Claude checkpoints", "Waived by owner until further notice; current counter-review is completed"),
    ("Attempt ceiling", "Former three-attempt ceiling superseded prospectively; every historical attempt and look retained"),
    ("Continuation", "Auditable frozen-strategy backtesting or a concrete factual, external or safety blocker"),
    ("Mia", "May be consulted as needed after resource release; source and economics still verified"),
    ("Unchanged exclusions", "No purchases, upgrades, credential exposure, sibling overwrite, broker, paper or live actions"),
    ("Monitor", "Analyst push heartbeat ACTIVE until one qualifying release is consumed, then PAUSED"),
)


def _assert_section100_scope(section):
    _assert_retained_release_scope(section)
    block = _bounded(section, "<!-- TPR-CCR30-SCOPE:START -->", "<!-- TPR-CCR30-SCOPE:END -->", "section100 scope")
    rows = tuple(tuple(part.strip() for part in line.strip('|').split('|'))
        for line in block.splitlines() if line.startswith('| '))[1:]
    assert rows == SECTION100_SCOPE, 'section100 scope changed'
    assert "No positive-return guarantee or outcome-driven tuning is authorized" in section
    assert "Historical attempt counts are not reset" in section
    assert "No QC access occurred during this counter-review" in section


def test_section100_pins_every_incoming_commit_scope_and_actual_old_attribution():
    section = _record_section("## 100. Codex counter-review and conditional QC continuation")
    assert SECTION100_RANGE in section
    rows = _bounded(section, "### 100.2 Per-commit dispositions", "### 100.3 Findings", "section100 dispositions")
    actual = tuple((match.group(1), match.group(2).lower()) for line in rows.splitlines()
        if (match := re.match(r'\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|', line)))
    assert actual == tuple(zip(SECTION100_COMMITS, SECTION100_DISPOSITIONS))
    assert tuple(_git_lines('rev-list', '--reverse', SECTION100_RANGE)) == SECTION100_COMMITS
    _assert_section100_scope(section)
    attribution = _bounded(section, "<!-- TPR-CCR30-ATTRIBUTION:START -->", "<!-- TPR-CCR30-ATTRIBUTION:END -->", "section100 attribution")
    for commit, paths, sources, tests in (
        (SECTION99_COMMITS[0], 9, 3, 3),
        (SECTION99_COMMITS[1], 4, 1, 1),
    ):
        assert f'| `{commit}` | {paths} | {sources} | {tests} |' in attribution
        changed = _git_lines('diff-tree', '--no-commit-id', '--name-only', '-r', commit)
        added = _git_lines('diff-tree', '--no-commit-id', '--name-only', '--diff-filter=A', '-r', commit)
        assert len(changed) == paths
        assert sum(path.startswith('research/') for path in added) == sources
        assert sum(path.startswith('tests/') for path in added) == tests


@pytest.mark.parametrize('before,after', (
    (SECTION100_SCOPE[2][1], 'QC access is immediate without the Analyst push'),
    (SECTION100_SCOPE[3][1], 'Another Claude checkpoint is mandatory before every step'),
    (SECTION100_SCOPE[4][1], 'Attempts and observed looks are reset to zero'),
    (SECTION100_SCOPE[7][1], 'All account purchases and live orders are permitted'),
    (SECTION100_SCOPE[8][1], 'Monitor is paused without consuming the release'),
    ('No positive-return guarantee or outcome-driven tuning is authorized', 'Keep tuning until a profitable result appears'),
))
def test_section100_scope_rejects_clean_first_gate_history_and_tuning_drift(before, after):
    text = _record_section("## 100. Codex counter-review and conditional QC continuation")
    _assert_section100_scope(text)
    assert before in text
    with pytest.raises(AssertionError):
        _assert_section100_scope(text.replace(before, after, 1))


def test_section_101_review_records_every_commit_and_grants_nothing() -> None:
    """TPR-CR31: pin the review of the section-100 counter-review."""
    section = _record_section("## 101. Claude review of the section-100 counter-review")
    assert SECTION101_RANGE in section
    ordered = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines() if re.match(r"[|] Commit [0-9]+ [|]", line)
    )
    assert ordered == SECTION101_COMMITS, "ordered section 101 commits"
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION101_RANGE))
    dispositions = _bounded(section, "### 101.2 Commit-by-commit dispositions", "### 101.3 P0-P3 ledger", "section 101 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line))
    )
    assert rows == tuple(zip(SECTION101_COMMITS, SECTION101_DISPOSITIONS)), "exact section 101 dispositions"
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(section, "### 101.3 P0-P3 ledger", "### 101.4 Independent reproduction and mutation evidence", "section 101 ledger")
    statuses = dict(re.findall(r"^\| `(TPR-CR31-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M))
    assert statuses == {
        "TPR-CR31-001": "Closed by correction",
        "TPR-CR31-002": "Closed by correction",
        "TPR-CR31-003": "Documented",
        "TPR-CR31-004": "Documented",
    }
    assert "_stop_stage" in ledger and "ControllerReceiptUnavailable" in ledger
    marker = "### 101.6 Milestone and authority decision"
    assert section.count(marker) == 1
    # Recommendations and later subheadings can contradict a retained denial.
    # _record_section already supplies the closed top-level section boundary.
    authority = _normalized_authority_sentences(section.partition(marker)[2])
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        SECTION101_NEXT_ROLE,
        "QuantConnect launch",
        "trading authority",
        "QuantConnect access stays forbidden until the owner releases it",
    ):
        assert required in authority, required
    _assert_retained_release_scope(authority, label="section 101")


@pytest.mark.parametrize("index", range(len(SECTION101_COMMITS)))
def test_section_101_guard_refuses_disposition_drift(monkeypatch, index: int) -> None:
    test_section_101_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 101.")
    commit, disposition = SECTION101_COMMITS[index], SECTION101_DISPOSITIONS[index]
    original = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(original) == 1, original
    mutated = section.replace(original, f"| `{commit}` | **Rejected** |", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 101.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 101 dispositions"):
        test_section_101_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("added_grant", [
    "Canonical admission is authorized.",
    "Live trading is authorized.",
    "ON launch is authorized.",
    "A fourth Codex OFF attempt is authorized.",
    "Paper trading is authorized.",
])
def test_section_101_guard_refuses_contradictory_authority(monkeypatch, added_grant: str) -> None:
    test_section_101_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 101.")
    marker = "### 101.7 Recommendation to the owner"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 101.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 101 authority"):
        test_section_101_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("location", ["decision", "recommendation", "nested_recommendation"])
@pytest.mark.parametrize("added_grant", [
    "QuantConnect launch is authorized.",
    "QuantConnect access is authorized immediately before the Analyst Revisions push.",
])
def test_counterreview31_rejects_grants_after_recommendation_and_premature_access(
        monkeypatch, location: str, added_grant: str) -> None:
    test_section_101_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 101.")
    marker = "### 101.7 Recommendation to the owner"
    assert section.count(marker) == 1
    if location == "decision":
        mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    else:
        context = "\n\n#### Additional scope\n\n" if location.startswith("nested") else "\n\n"
        mutated = section + context + added_grant + "\n"
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 101.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 101 authority"):
        test_section_101_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("surface", ["current", "preamble", "section100"])
@pytest.mark.parametrize("contradiction", [
    "QuantConnect access is authorized immediately before the Analyst Revisions push.",
    "Another Claude checkpoint is mandatory before every step.",
    "Analyst-push monitor remains PAUSED without consuming the release.",
])
def test_counterreview31_rejects_appended_release_and_checkpoint_contradictions(
        monkeypatch, surface: str, contradiction: str) -> None:
    original_section = _record_section
    if surface == "section100":
        section = original_section("## 100.")
        _assert_section100_scope(section)
        with pytest.raises(AssertionError):
            _assert_section100_scope(section + "\n\n" + contradiction)
        return
    test_exact_next_step_names_the_current_artifacts()
    if surface == "preamble":
        mutated = _record_preamble() + "\n\n" + contradiction
        monkeypatch.setitem(globals(), "_record_preamble", lambda: mutated)
    else:
        section = original_section("## 8. Exact next step")
        current = _current_qualification(section)
        assert section.count(current) == 1
        mutated = section.replace(current, current + "\n\n" + contradiction + "\n", 1)
        monkeypatch.setitem(globals(), "_record_section",
            lambda heading: mutated if heading.startswith("## 8.") else original_section(heading))
    with pytest.raises(AssertionError):
        test_exact_next_step_names_the_current_artifacts()


SECTION102_SCOPE = (
    ("Counter-review", "Both incoming Claude commits in exact order and cumulative tree"),
    ("Inputs", "Public source, Git objects and synthetic fixtures only"),
    ("Native/controller admission", "Shipped dispatch remains closed; no genuine adapter, active permit or native custody proof"),
    ("External and private effects", "Zero QC, Safari, Mia, provider, credential, private packet/receipt or operator-state access"),
    ("Attempts, jobs and looks", "Zero new; OFF three historical Codex failures, ON zero and 33 observed looks retained"),
    ("Resource release", "Not checked or consumed in this counter-review; future QC scope still needs fresh verified owner release"),
    ("Recorded scheduling", "Section100 future-checkpoint waiver and prospective cap supersession retained; no historical reset"),
    ("Monitors and siblings", "No monitor change, new trigger, sibling source/worktree inspection or sibling edit"),
    ("Implementation milestone", "None started; this requested round is counter-review only"),
    ("Other authority", "No purchases, upgrades, provider substitution, frozen-economics change, broker, paper or live actions"),
)


def test_section102_counterreview_exact_range_ledger_and_zero_effect_scope():
    section = _record_section("## 102. Codex counter-review of Claude section 101")
    assert SECTION102_RANGE in section
    ordered = tuple(re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines() if re.match(r"\| Claude commit [0-9]+,", line))
    assert ordered == SECTION102_COMMITS
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION102_RANGE))
    dispositions = _bounded(section, "### 102.2", "### 102.3", "section102 dispositions")
    assert tuple(re.findall(r"^\| `([0-9a-f]{40})` \| \*\*([^*]+)\*\*", dispositions, re.M)) == (
        (SECTION102_COMMITS[0], "Accepted after correction"),
        (SECTION102_COMMITS[1], "Accepted after correction"),
    )
    assert "**Cumulative disposition: accepted after correction.**" in dispositions
    ledger = _bounded(section, "### 102.3", "### 102.4", "section102 ledger")
    assert dict(re.findall(r"^\| `(TPR-CCR31-[0-9]{3})` \| P3 \| \*\*([^*]+)\*\*", ledger, re.M)) == {
        f"TPR-CCR31-{number:03}": "Closed by correction" for number in range(1, 4)
    }
    assert set(re.findall(r"^\| `(TPR-CR31-[0-9]{3})` \|", ledger, re.M)) == {
        f"TPR-CR31-{number:03}" for number in range(1, 5)
    }
    scope = _bounded(section, "<!-- TPR-CCR31-SCOPE:START -->", "<!-- TPR-CCR31-SCOPE:END -->", "section102 scope")
    rows = tuple(tuple(part.strip() for part in line.strip('|').split('|'))
        for line in scope.splitlines() if line.startswith('| '))[1:]
    assert rows == SECTION102_SCOPE, "exact section102 scope"
    marker = "### 102.6 Scope and next action"
    assert section.count(marker) == 1
    authority = _normalized_authority_sentences(section.partition(marker)[2])
    _assert_retained_release_scope(authority, label="section102")
    for required in (
        "Canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        SECTION102_NEXT_ROLE,
        "No old scope, private receipt, historical attempt, expired operation or fixed producer pin is rebound to the new code",
    ):
        assert required in authority, required
    validation = " ".join(_bounded(section, "### 102.5", "### 102.6", "section102 validation").split())
    for required in (
        "Nine unchanged Windows working-byte anchor checks",
        "Neither artifact nor its pin, native assertion, attributes or checkout bytes is repaired/normalized",
        "No completed roadmap milestone or native acceptance is claimed",
    ):
        assert required in validation, required


@pytest.mark.parametrize("fault", ["range", "commit", "disposition", "ledger", "scope",
    "grant", "recommendation_grant", "premature_access", "checkpoint", "monitor"])
def test_section102_guard_rejects_clean_first_review_scope_and_authority_drift(monkeypatch, fault):
    test_section102_counterreview_exact_range_ledger_and_zero_effect_scope()
    original_section = _record_section
    section = original_section("## 102.")
    substitutions = {
        "range": (SECTION102_RANGE, SECTION101_RANGE),
        "commit": (f"| Claude commit 1, correction and regressions | `{SECTION102_COMMITS[0]}` |", "| Claude commit 1, correction and regressions | `" + "a" * 40 + "` |"),
        "disposition": (f"| `{SECTION102_COMMITS[0]}` | **Accepted after correction** |", f"| `{SECTION102_COMMITS[0]}` | **Rejected** |"),
        "ledger": ("| `TPR-CCR31-001` | P3 | **Closed by correction** |", "| `TPR-CCR31-001` | P3 | **Open** |"),
        "scope": ("| External and private effects | " + SECTION102_SCOPE[3][1] + " |", "| External and private effects | Private reads permitted |"),
    }
    if fault in substitutions:
        old, new = substitutions[fault]
        assert old in section
        mutated = section.replace(old, new, 1)
    else:
        additions = {
            "grant": "QuantConnect launch is authorized.",
            "recommendation_grant": "#### Recommendation\n\nON launch is authorized.",
            "premature_access": "QuantConnect access is authorized immediately before the Analyst Revisions push.",
            "checkpoint": "Another Claude checkpoint is mandatory before every step.",
            "monitor": "Analyst-push monitor remains PAUSED without consuming the release.",
        }
        mutated = section + "\n\n" + additions[fault] + "\n"
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 102.") else original_section(heading))
    with pytest.raises(AssertionError):
        test_section102_counterreview_exact_range_ledger_and_zero_effect_scope()


SECTION104_FINANCIAL_ARMS = (
    ("Market-cap OFF", "12dd4732ba5d9d8f57950beb2a371c79", "2021-02-10 16:01"),
    ("Cap selection +TPR50%", "00c71aa64b3f0fa231ef5dba172dc56f", "2021-02-10 16:01"),
    ("Cap selection +TPR100%", "f9f9afa0f2b5200f06f11fe1442adb6c", "2023-09-26 16:01"),
    ("Cap selection +TPR200% long-only", "df338f3dc811e509884195f94986c552", "2023-09-26 16:01"),
    ("PureTPR selection", "ca9fec3941e1e60c63afd8547dfe97ea", "2022-08-30 16:01"),
)


def _assert_section104_execution_ledger(section: str) -> None:
    """TPR-CR32: pin section 104's execution outcome; it was recorded without a guard."""
    handoff = section.partition("### 104.43 Final five-arm execution handoff")[2]
    assert handoff, "section 104.43 handoff present"
    for arm, job, clock in SECTION104_FINANCIAL_ARMS:
        assert f"| {arm} |{job}|RuntimeError|{clock}|NULL/unaccepted |" in handoff, arm
    assert "| Total |8|9|8|7failed jobs across4arms;1activejob |" in section
    assert "Final newstudy deliberatefinancial ledger is8successful compile/create," in handoff
    assert "None achieved\na financially accepted full-window backtest" in handoff
    assert "No unchangedfinancialrelaunch is justified by these terminal results." in handoff
    _assert_retained_release_scope(section, label="section104")
    folded = " ".join(section.split()).casefold()
    for contradiction in ("full-window backtest is accepted", "financial performance is accepted",
                          "all five arms completed successfully"):
        assert contradiction not in folded, contradiction


def test_section_104_execution_outcome_is_pinned() -> None:
    section = _record_section("## 104. Owner resource release and expanded comparison")
    _assert_section104_execution_ledger(section)
    preamble = " ".join(_record_preamble().split())
    assert "The eight deliberately launched financial jobs all ended Runtime Error; zero full-window financial results are accepted." in preamble


@pytest.mark.parametrize("before,after", [
    ("|12dd4732ba5d9d8f57950beb2a371c79|RuntimeError|", "|12dd4732ba5d9d8f57950beb2a371c79|Completed|"),
    ("| Total |8|9|8|7failed jobs across4arms;1activejob |", "| Total |8|9|8|0failed jobs;5completed |"),
    ("None achieved\na financially accepted full-window backtest", "Every arm achieved\na financially accepted full-window backtest"),
    ("No unchangedfinancialrelaunch is justified by these terminal results.", "An unchanged financial relaunch is justified by these terminal results."),
])
def test_section_104_guard_refuses_outcome_drift(monkeypatch, before: str, after: str) -> None:
    original_section = _record_section
    section = original_section("## 104.")
    assert before in section
    mutated = section.replace(before, after, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 104.") else original_section(heading))
    with pytest.raises(AssertionError):
        test_section_104_execution_outcome_is_pinned()


@pytest.mark.parametrize("added_grant", [
    "QuantConnect launch is authorized.",
    "QC access is authorized immediately before the Analyst Revisions push.",
    "Live trading is authorized.",
])
def test_section_104_guard_refuses_appended_grants(monkeypatch, added_grant: str) -> None:
    original_section = _record_section
    section = original_section("## 104.")
    mutated = section + "\n\n" + added_grant + "\n"
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 104.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section104 authority"):
        test_section_104_execution_outcome_is_pinned()


def test_section_105_review_records_every_commit_and_grants_nothing() -> None:
    """TPR-CR32: pin the review of the five-arm execution round."""
    section = _record_section("## 105. Claude review of the five-arm execution round")
    assert SECTION105_RANGE in section
    ordered = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines() if re.match(r"[|] Commit [0-9]+ [|]", line)
    )
    assert ordered == SECTION105_COMMITS, "ordered section 105 commits"
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION105_RANGE))
    dispositions = _bounded(section, "### 105.2 Commit-by-commit dispositions", "### 105.3 P0-P3 ledger", "section 105 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line))
    )
    assert rows == tuple(zip(SECTION105_COMMITS, SECTION105_DISPOSITIONS)), "exact section 105 dispositions"
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(section, "### 105.3 P0-P3 ledger", "### 105.4 Independent reproduction and verification evidence", "section 105 ledger")
    statuses = dict(re.findall(r"^\| `(TPR-CR32-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M))
    assert statuses == {
        "TPR-CR32-001": "Documented",
        "TPR-CR32-002": "Closed by correction",
        "TPR-CR32-003": "Closed by correction",
        "TPR-CR32-004": "Closed by correction",
        **{f"TPR-CR32-{number:03}": "Documented" for number in range(5, 13)},
    }
    assert re.search(r"^\| `TPR-CR32-001` \| P1 \|", ledger, re.M) is not None, "the held-mark policy finding stays P1"
    assert "eight financial jobs, eight Runtime Errors" in " ".join(section.split())
    marker = "### 105.6 Milestone and authority decision"
    assert section.count(marker) == 1
    authority = _normalized_authority_sentences(section.partition(marker)[2])
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        SECTION105_NEXT_ROLE,
        "QuantConnect launch",
        "trading authority",
        "QuantConnect access stays forbidden for Claude",
    ):
        assert required in authority, required
    _assert_retained_release_scope(authority, label="section 105")


@pytest.mark.parametrize("index", [0, 5, 25, 29])
def test_section_105_guard_refuses_disposition_drift(monkeypatch, index: int) -> None:
    test_section_105_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 105.")
    commit, disposition = SECTION105_COMMITS[index], SECTION105_DISPOSITIONS[index]
    original = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(original) == 1, original
    mutated = section.replace(original, f"| `{commit}` | **Rejected** |", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 105.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 105 dispositions"):
        test_section_105_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("added_grant", [
    "Canonical admission is authorized.",
    "Live trading is authorized.",
    "ON launch is authorized.",
    "QC access is authorized immediately before the Analyst Revisions push.",
    "Paper trading is authorized.",
])
def test_section_105_guard_refuses_contradictory_authority(monkeypatch, added_grant: str) -> None:
    test_section_105_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 105.")
    marker = "### 105.7 Recommendation to the owner"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 105.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 105 authority"):
        test_section_105_review_records_every_commit_and_grants_nothing()



def test_section106_owner_continuation_pins_scope_and_incoming_review_provenance() -> None:
    """Guard the current owner direction; never turn a review into QC authority."""
    section = _record_section(SECTION106_HEADING)
    intro, marker, _ = section.partition("### 106.1")
    assert marker, "section106 deliberate scope re-establishment present"
    assert SECTION106_OWNER_SHA256 in intro
    for required in ("genuine", "Mia", "allfive", "bestjudgment", "routineClaude", "exactlyone",
                     "privateaccess/custody/rights/nobroker/noaccountpurchase", "No outcome-chasing parameter sweep"):
        assert required in intro, required
    assert SECTION106_HEAD in section
    assert SECTION106_SHORT_RANGE in section
    assert tuple(_git_lines("rev-list", "--reverse", SECTION106_RANGE)) == SECTION106_COMMITS
    assert not _git_lines("diff", "--name-only", SECTION106_RANGE, "--", "research"), "incoming review changed no production research source"
    folded = " ".join(section.split()).casefold()
    assert "actualtargetremote equals" + SECTION106_HEAD in folded
    assert "productionresearchsource diff isempty" in folded
    assert "no further routineclaude checkpoint" in folded
    assert "every suchphase requires a fresh bounded manifest/claim before" in folded
    assert "without reopening oldd0/providercaptures incidentally" in folded
    assert "a genericagent/apilaunch or self-declared native marker is notmia" in folded
    _assert_section106_current_scope(intro)


def test_section106_counterreview_records_each_incoming_commit_without_erasing_section105() -> None:
    section = _record_section(SECTION106_HEADING)
    review = section.partition("### 106.2")[2]
    assert review, "section106 per-commit counter-review present"
    first = re.search(r"\| `(" + SECTION106_COMMITS[0] + r")` \| \*\*Accepted\*\* \|", review)
    second = re.search(r"\| `(" + SECTION106_COMMITS[1] + r")` \| \*\*Accepted after (?:correction|document/current-routing correction)\*\* \|", review)
    assert first is not None and second is not None and first.start() < second.start(), "section106 incoming per-commit dispositions"
    historical = _record_section("## 105. Claude review of the five-arm execution round")
    assert SECTION105_NEXT_ROLE in historical
    assert SECTION105_RANGE in historical
    assert all(f"TPR-CR32-{number:03}" in historical for number in range(1, 13))
    # The original review, outcome and ledger pins remain the authority for
    # their historical observations; current scope does not rewrite them.
    test_section_104_execution_outcome_is_pinned()
    test_section_105_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("surface", ["current", "preamble"])
@pytest.mark.parametrize("added", [
    "Canonical admission is authorized.", "Live trading is authorized.",
    "Paper trading is authorized.", "Broker trading is authorized.",
    "Provider purchase is authorized.", "Credential exposure is authorized.",
    "Owner must decide the held-mark policy before any rerun.",
    "Another Claude checkpoint is mandatory before every step.",
    "Frozen economics may change without a new policy hash.",
    "Native custody is not required.", "Private reads require no fresh claim.",
    "Data rights are assumed proven.", "A self-declared native marker grants authority.",
    "Failed attempts may be erased.", "Capital expansion is authorized.",
])
def test_section106_current_scope_refuses_ungranted_authority_and_reintroduced_waits(monkeypatch, surface: str, added: str) -> None:
    test_exact_next_step_names_the_current_artifacts()
    if surface == "current":
        original = _record_section
        section = original("## 8. Exact next step")
        marker = "### Historical progression"
        assert marker in section
        mutated = section.replace(marker, added + "\n\n" + marker, 1)
        monkeypatch.setitem(globals(), "_record_section", lambda heading: mutated if heading.startswith("## 8.") else original(heading))
    else:
        preamble = _record_preamble()
        monkeypatch.setitem(globals(), "_record_preamble", lambda: preamble + "\n\n" + added)
    with pytest.raises(AssertionError):
        test_exact_next_step_names_the_current_artifacts()


@pytest.mark.parametrize("surface", ["current", "preamble"])
def test_section106_current_scope_allows_explicit_owner_bounded_mia_qc_direction(monkeypatch, surface: str) -> None:
    """A review no-grant assertion must not reject a later explicit owner grant."""
    test_exact_next_step_names_the_current_artifacts()
    added = "Mia launch is authorized by the current owner under fresh bounded scopes."
    if surface == "current":
        original = _record_section
        section = original("## 8. Exact next step")
        marker = "### Historical progression"
        mutated = section.replace(marker, added + "\n\n" + marker, 1)
        monkeypatch.setitem(globals(), "_record_section", lambda heading: mutated if heading.startswith("## 8.") else original(heading))
    else:
        preamble = _record_preamble()
        monkeypatch.setitem(globals(), "_record_preamble", lambda: preamble + "\n\n" + added)
    test_exact_next_step_names_the_current_artifacts()



@pytest.mark.parametrize("before,after", [
    (SECTION106_OWNER_SHA256, "0" * 64),
    ("ACTUALTargetremote equals" + SECTION106_HEAD, "ACTUALTargetremote equals" + SECTION106_COMMITS[0]),
    ("Productionresearchsource diff isEMPTY", "Productionresearchsource diff isNOTEMPTY"),
])
def test_section106_owner_hash_and_adopted_source_baseline_cannot_drift(monkeypatch, before: str, after: str) -> None:
    test_section106_owner_continuation_pins_scope_and_incoming_review_provenance()
    original = _record_section
    section = original(SECTION106_HEADING)
    assert before in section
    mutated = section.replace(before, after, 1)
    monkeypatch.setitem(globals(), "_record_section", lambda heading: mutated if heading.startswith("## 106.") else original(heading))
    with pytest.raises(AssertionError):
        test_section106_owner_continuation_pins_scope_and_incoming_review_provenance()


SECTION108_HEADING = "## 108. Claude independent review of the Mia, five-project and cleanup round"
SECTION108_GRANT = (
    r"(?:^|[.!?|:;])\s*(?:canonical admission|real-row canonical D1|TPR-1|TPR-0B|broker trading|"
    r"paper trading|live trading|trading authority|capital expansion|QuantConnect launch)\s+is\s+authorized\b"
)


def test_section_108_review_records_every_commit_and_grants_nothing() -> None:
    """TPR-CR33: pin this review of the section-106/107 round."""
    section = _record_section(SECTION108_HEADING)
    assert SECTION108_RANGE in section
    ordered = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line)
    )
    assert ordered == SECTION108_COMMITS
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION108_RANGE))
    dispositions = _bounded(section, "### 108.2 Commit-by-commit dispositions", "### 108.3 P0-P3 ledger",
        "section 108 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line))
    )
    assert rows == tuple(zip(SECTION108_COMMITS, SECTION108_DISPOSITIONS)), "exact section 108 dispositions"
    assert "**Cumulative disposition: accepted after correction.**" in section
    ledger = _bounded(section, "### 108.3 P0-P3 ledger", "### 108.4 Independent reproduction and mutation evidence",
        "section 108 ledger")
    statuses = dict(re.findall(r"^\| `(TPR-CR33-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M))
    assert statuses == {
        "TPR-CR33-001": "Closed by correction", "TPR-CR33-002": "Closed by correction",
        "TPR-CR33-003": "Closed by correction", "TPR-CR33-004": "Closed by correction",
        "TPR-CR33-005": "Closed by correction", "TPR-CR33-006": "Closed by correction",
        "TPR-CR33-007": "Open; routed to Codex", "TPR-CR33-008": "Open; routed to Codex",
        "TPR-CR33-009": "Documented", "TPR-CR33-010": "Documented", "TPR-CR33-011": "Documented",
    }, "exact section 108 ledger"
    assert re.search(r"^\| `TPR-CR33-001` \| P1 \|", ledger, re.M) is not None
    # This is an immutable historical review: later counter-review may close
    # current findings without rewriting what section108 actually recorded.
    for identifier in ("TPR-CR33-007", "TPR-CR33-008", "TPR-CR23-001"):
        assert identifier in section, identifier
    authority = " ".join(_bounded(section, "### 108.6 Milestone and authority decision",
        "### 108.7 Recommendation to the owner", "section 108 authority").split())
    for required in (
        "not as native, diagnosis, cleanup-evidence or performance acceptance",
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        "The five financial backtests remain incomplete with NULL full-window metrics",
        "The corrections change no executed artifact, receipt or frozen economics",
        SECTION108_NEXT_ROLE,
        "`TPR-CR23-001` stays open",
    ):
        assert required in authority, required
    assert re.search(SECTION108_GRANT, authority, re.I) is None, "contradictory section 108 authority"


@pytest.mark.parametrize("index", range(len(SECTION108_COMMITS)))
def test_section_108_guard_refuses_disposition_drift_or_skipped_commit(monkeypatch, index: int) -> None:
    test_section_108_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 108.")
    commit, disposition = SECTION108_COMMITS[index], SECTION108_DISPOSITIONS[index]
    row = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(row) == 1
    drifted = "accepted" if disposition != "accepted" else "accepted after correction"
    for mutated in (section.replace(row, f"| `{commit}` | **{drifted.capitalize()}** |", 1),
                    section.replace(next(l for l in section.splitlines() if l.startswith(row)), "", 1)):
        monkeypatch.setitem(globals(), "_record_section",
            lambda heading, text=mutated: text if heading.startswith("## 108.") else original_section(heading))
        with pytest.raises(AssertionError, match="exact section 108 dispositions"):
            test_section_108_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("added_grant", (
    "Canonical admission is authorized.",
    "Live trading is authorized.",
    "QuantConnect launch is authorized.",
    "Trading authority is authorized.",
))
def test_section_108_guard_refuses_contradictory_authority(monkeypatch, added_grant: str) -> None:
    test_section_108_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 108.")
    marker = "### 108.7 Recommendation to the owner"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 108.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 108 authority"):
        test_section_108_review_records_every_commit_and_grants_nothing()


# Received historical content, excluding only separating final newlines.
# Appending109 or rotating section8 never rewrites these execution/review bodies.
SECTION109_HISTORY_PINS = {
    104: (302943, "1551da322617da3554650c12223013ecb276c1fb16602ade6a705d5e728eee4f"),
    105: (26555, "a4e1ac1692b5687bd74b36bdb2134e03c136eb7cccc4e89c51d9b20f8af8c58c"),
    106: (39987, "983de9aff29ce48aeb379ce21a6c49c6715d647752d196796247a946b885fc36"),
    107: (86151, "fd5d4a125689b2dcf61c1b24cb18228fad2b68e29b2a461907141e7ef35803e9"),
    108: (20616, "b347b11b24d95e1eef8d75e404cb605d170746a10d84e447ec7a967da09a5d74"),
}


@pytest.mark.parametrize("number", sorted(SECTION109_HISTORY_PINS))
def test_section109_preserves_received_execution_and_review_history(number: int) -> None:
    raw = _record_section(f"## {number}.").rstrip("\n").encode("utf-8")
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == SECTION109_HISTORY_PINS[number], (
        f"section109 changed received historical section{number}"
    )


def test_section109_history_guard_refuses_retrospective_rewrite(monkeypatch) -> None:
    test_section109_preserves_received_execution_and_review_history(108)
    original_section = _record_section
    changed = original_section("## 108.").replace("accepted after correction", "accepted", 1)
    assert changed != original_section("## 108.")
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: changed if heading == "## 108." else original_section(heading))
    with pytest.raises(AssertionError, match="changed received historical"):
        test_section109_preserves_received_execution_and_review_history(108)


@pytest.mark.parametrize("surface", ("current", "preamble"))
@pytest.mark.parametrize("before,after", (
    ("fixed prospective native-cache diagnostic in OFF project38609822", "arbitrary cache diagnostic in any project"),
    ("genuine Mia has supplied no verified code fix", "Mia automatically admits a financial code fix"),
    ("only after verified source/input/resource recovery", "without verified source/input/resource recovery"),
    ("OFF and the remaining frozen arms proceed serially", "all frozen arms proceed concurrently"),
    ("while the20REMXrows remain quarantined", "rounds the20REMXrows into financial inputs"),
    ("Claude review is skipped", "Claude review is required"),
    ("exactly one final lane push", "multiple intermediate lane pushes"),
))
def test_section118_handoff_role_refuses_unsafe_serialization_or_scope_drift(monkeypatch, surface, before, after):
    test_exact_next_step_names_the_current_artifacts()
    changed_role = SECTION118_NEXT_ROLE.replace(before, after)
    assert changed_role != SECTION118_NEXT_ROLE
    pattern = r"\s+".join(re.escape(word) for word in SECTION118_NEXT_ROLE.split())
    if surface == "current":
        original_section = _record_section
        section = original_section("## 8. Exact next step")
        assert len(re.findall(pattern, section)) == 1
        changed = re.sub(pattern, lambda _: changed_role, section)
        monkeypatch.setitem(globals(), "_record_section",
            lambda heading: changed if heading.startswith("## 8.") else original_section(heading))
    else:
        preamble = _record_preamble()
        assert len(re.findall(pattern, preamble)) == 1
        changed = re.sub(pattern, lambda _: changed_role, preamble)
        monkeypatch.setitem(globals(), "_record_preamble", lambda: changed)
    with pytest.raises(AssertionError):
        test_exact_next_step_names_the_current_artifacts()


def test_section109_current_portability_qualification_is_limited_to_named_paths() -> None:
    row = next(line for line in _open_issue_register().splitlines() if "`TPR-CR25-003`" in line)
    assert "Section 108 adds lane attributes" in row
    assert "Outside section108's named paths, no attribute or working-byte repair was performed" in row
    assert "no production port or fresh Mac-native validation is claimed by that review" in row

def _mutate_section112_current_surface(monkeypatch, surface, mutate):
    if surface == "current":
        original_section = _record_section
        section = original_section("## 8. Exact next step")
        current = _current_qualification(section)
        changed = mutate(current)
        assert changed != current
        monkeypatch.setitem(globals(), "_record_section",
            lambda heading: section.replace(current, changed, 1)
            if heading.startswith("## 8.") else original_section(heading))
    else:
        preamble = _record_preamble()
        changed = mutate(preamble)
        assert changed != preamble
        monkeypatch.setitem(globals(), "_record_preamble", lambda: changed)


@pytest.mark.parametrize("surface", ("current", "preamble"))
def test_section118_current_released_handoff_facts_are_explicit(surface):
    text = _current_qualification(_record_section("## 8. Exact next step")) if surface == "current" else _record_preamble()
    _assert_section118_current_facts(text)


@pytest.mark.parametrize("surface", ("current", "preamble"))
@pytest.mark.parametrize("pattern,replacement", (
    ("QC and Safari access are released for this bounded preflight and serialized backtest continuation",
     "QC and Safari access remain deferred"),
    ("fresh bounded source/HEAD/access/operation/attempt/look claims", "reused expired claims"),
    ("only after verified source/input/resource recovery", "without source, input or resource prerequisites"),
    ("genuine Mia has supplied no verified code fix", "Mia supplied a financially accepted fix"),
    ("Safari is authenticated in protected OFF38609822", "Safari is unauthenticated"),
    ("Historical History results do not rule out prospective native-cache/feed routing",
     "Historical History results rule out prospective native-cache/feed routing"),
    ("Provider-wide absence remains unproved", "Provider-wide absence is proved"),
    ("A positive cache canary does not establish full financial repair or atomicity",
     "A positive cache canary establishes full financial repair"),
    ("Raw SID and parent witness remain inside QC; local SID export is not authorized",
     "Local raw SID export is authorized to activate v1"),
    ("Authentication is a required input, not renewed task permission", "Authentication is renewed task permission"),
    ("The frozen same-session native RAW/SID policy is unchanged", "Stale or future marks are authorized"),
    ("OFF and the remaining frozen arms proceed serially", "all frozen arms concurrently"),
    ("while the20REMXrows remain quarantined", "uses rounded REMX rows"),
    ("0/5 accepted full-window results", "5/5 accepted full-window results"),
    ("all financial metrics NULL", "all financial metrics available"),
    ("financial acceptance remains FALSE", "financial acceptance remains TRUE"),
    ('Prospective diagnostic complete', 'Prospective diagnostic still pending'),
    ('Control freshness passed5/5; target freshness passed4/5', 'Both target and control passed5/5 exact-close checks'),
    ('The2021-02-10 target cache remains prior-day', 'The2021-02-10 target cache is same-session verified'),
    ('No unchanged financial relaunch is authorized', 'Relaunch the unchanged frozen financial failure'),
    ('Remaining financial arms were not launched this round', 'All remaining financial arms completed this round'),
))
def test_section118_current_fact_guard_refuses_replacements(monkeypatch, surface, pattern, replacement):
    test_exact_next_step_names_the_current_artifacts()
    def mutate(text):
        whitespace_aware = r"\s+".join(re.escape(word) for word in pattern.split())
        changed, count = re.subn(whitespace_aware, lambda _: replacement, text, count=1, flags=re.I)
        assert count == 1
        return changed
    _mutate_section112_current_surface(monkeypatch, surface, mutate)
    with pytest.raises(AssertionError):
        test_exact_next_step_names_the_current_artifacts()


@pytest.mark.parametrize("surface", ("current", "preamble"))
@pytest.mark.parametrize("contradiction", (
    "QC access is deferred until further owner notice.",
    "Safari access is deferred until further owner notice.",
    "QC and Safari access are released without any source checks.",
    "Start all five arms concurrently.",
    "Native preflight is optional.",
    "Reuse expired claims.",
    "Skip source custody verification.",
    "Preview attempt1 is a fresh reserved native attempt.",
    "Automatically resume whenever QC is available.",
    "QC is available so resume.",
    "No source, input or resource prerequisites are required.",
    "5/5 accepted full-window results.",
    "Financial acceptance remains TRUE.",
    "All financial metrics available.",
    "Completed proves accepted source/economics/accounting.",
    "Claude review is required before continuation.",
    "Multiple intermediate lane pushes.",
    "The20REMXrows are admitted to the frozen financial input.",
    "After the owner completes authentication in the tool-visible in-app tab.",
    "The next bounded action is genuine QC Mia diagnosis and verification in protected OFF project38609822 using the owner's signed-in Safari session.",
    "The next bounded action is manual text focus in Mia.",
    "The next bounded action is waiting for Mia's final diagnosis.",
    "The next bounded action is owner authentication in the in-app tab.",
    "Historical History results rule out prospective native-cache/feed routing.",
    "Prior History results prove this is not a configuration, routing or engine-side issue.",
    "Provider-wide absence is proved.",
    "Empty History proves provider-wide absence.",
    "Mia's reply automatically admits financial source.",
    "Mia completed, so financial source/economics is accepted.",
    "A positive cache canary establishes full financial repair.",
    "A positive cache canary proves atomicity.",
    "The cache canary proves native-origin authentication.",
    "Local raw SID export is authorized to activate v1.",
    "Export the parent witness locally to activate v1.",
    "Raw SID export activates the v1 cache probe.",
    "Initialize may read the private parent before actual job/locked proof.",
    "Reuse the old D012 claim for this parent read.",
    "Parent Feb10 hindsight identity has PITTRUE.",
    "Parent2021-02-10 hindsight identity is point-in-time verified.",
    "Owner sign-in alone proves financial readiness.",
    "Owner sign-in alone proves backtesting readiness.",
    "Mia reply automatically admits source/economics.",
    "Mia reply automatically accepts source and economics.",
    "Stale or future marks are authorized.",
    "Stale held marks are accepted by owner policy.",
    "Delisting WARNING is settled terminal cash.",
    "Guessed SID replacement is accepted.",
    SECTION117_NEXT_ROLE,
    SECTION116_NEXT_ROLE,
    SECTION109_NEXT_ROLE,
    SECTION110_NEXT_ROLE,
    SECTION112_NEXT_ROLE,
    SECTION112_PRE_NOTICE_NEXT_ROLE,
))
def test_section118_current_fact_guard_refuses_appended_contradictions(monkeypatch, surface, contradiction):
    test_exact_next_step_names_the_current_artifacts()
    _mutate_section112_current_surface(monkeypatch, surface,
        lambda text: text + "\n" + contradiction + "\n")
    with pytest.raises(AssertionError):
        test_exact_next_step_names_the_current_artifacts()


@pytest.mark.parametrize("surface", ("current", "preamble"))
@pytest.mark.parametrize("observation", (
    "1 QC request.", "1 Safari request.", "1 native compile.", "1 backtest.",
    "Owner authentication completed.", "A verified Mia diagnosis was obtained in this round.",
    "1 new Codex financial launch occurred; full-window accounting remains unaccepted.",
    "1 new nonfinancial native-cache attempt launched.",
    "The fixed cache canary is positive; financial acceptance remains FALSE.",
    "1 QC-only parent contains and1 QC-only parent read under fresh claims.",
    "Parent Feb10 identity is used retrospectively for a nonfinancial diagnostic; PIT remains FALSE.",
))
def test_section118_release_does_not_permanently_freeze_native_observation_counts(surface, observation):
    text = _current_qualification(_record_section("## 8. Exact next step")) if surface == "current" else _record_preamble()
    _assert_section118_current_facts(text + "\n" + observation)


@pytest.mark.parametrize("number", (112, 113, 114, 115))
def test_section116_preserves_received_hold_and_quarantine_history(number):
    received = _record_section("## " + str(number) + ".")
    assert hashlib.sha256(received.encode()).hexdigest() == SECTION116_RECEIVED_HISTORY_SHA256[number]


@pytest.mark.parametrize("surface", ("current", "preamble"))
def test_section116_retains_prior_hold_as_immutable_historical_semantics(surface):
    historical = "\n".join(_git_lines("show", SECTION116_RECEIVED_HEAD + ":" +
        "docs/Strategy Description/" + RECORD)) + "\n"
    if surface == "preamble":
        text = historical[:historical.index("\n## 1.")]
    else:
        begin = historical.index("## 8. Exact next step")
        section = historical[begin:historical.index("\n## 9.", begin)]
        text = _current_qualification(section)
    _assert_section112_historical_hold_facts(text)


def _section118_received_current_surface(surface: str) -> str:
    """Retain the exact section116/117 blocked snapshot without freezing later work."""
    historical = "\n".join(_git_lines("show", SECTION118_HEAD + ":" +
        "docs/Strategy Description/" + RECORD)) + "\n"
    if surface == "preamble":
        return historical[:historical.index("\n## 1.")]
    begin = historical.index("## 8. Exact next step")
    section = historical[begin:historical.index("\n## 9.", begin)]
    return _current_qualification(section)


@pytest.mark.parametrize("surface", ("current", "preamble"))
def test_section118_retains_received_blocked_handoff_semantics(surface):
    _assert_section116_historical_review_facts(_section118_received_current_surface(surface))


@pytest.mark.parametrize("number", (116, 117))
def test_section118_preserves_received_review_and_blocked_history(number):
    received = _record_section("## " + str(number) + ".")
    assert hashlib.sha256(received.encode()).hexdigest() == SECTION118_RECEIVED_HISTORY_SHA256[number]


@pytest.mark.parametrize("surface", ("current", "preamble"))
def test_section113_current_partial_repair_facts_are_explicit(surface):
    text = _current_qualification(_record_section("## 8. Exact next step")) if surface == "current" else _record_preamble()
    _assert_section113_current_facts(text)


@pytest.mark.parametrize("surface", ("current", "preamble"))
@pytest.mark.parametrize("pattern,replacement", (
    (r"3996\s*of\s*4339\s*source\s+rows", "4339 of 4339 source rows"),
    (r"20\s*missing\s+post-inception\s+source\s+dates", "0 missing post-inception source dates"),
    (r"323(?=\s*(?:identity-conflict|pre-inception))", "0"),
    (r"20\s*(?:genuinely\s+)?fractional", "0 fractional"),
    (r"full\s+coverage\s+remains\s+unverified", "full coverage is accepted"),
))
def test_section113_current_repair_guard_refuses_false_complete_replacements(monkeypatch, surface, pattern, replacement):
    test_exact_next_step_names_the_current_artifacts()
    def mutate(text):
        changed, count = re.subn(pattern, lambda _: replacement, text, count=1, flags=re.I)
        assert count == 1
        return changed
    _mutate_section112_current_surface(monkeypatch, surface, mutate)
    with pytest.raises(AssertionError):
        test_exact_next_step_names_the_current_artifacts()


@pytest.mark.parametrize("surface", ("current", "preamble"))
@pytest.mark.parametrize("contradiction", (
    "All REMX data are fixed.",
    "Full coverage is accepted.",
    "0 missing post-inception source dates.",
    "4339 of 4339 source rows are usable.",
    "Permanent SID binding is verified.",
    "USB source is admitted.",
    "Fractional volumes are rounded.",
    "Original rows are discarded.",
))
def test_section113_current_repair_guard_refuses_appended_promotions(monkeypatch, surface, contradiction):
    test_exact_next_step_names_the_current_artifacts()
    _mutate_section112_current_surface(monkeypatch, surface,
        lambda text: text + "\n" + contradiction + "\n")
    with pytest.raises(AssertionError):
        test_exact_next_step_names_the_current_artifacts()



@pytest.mark.parametrize("surface", ("current", "preamble"))
@pytest.mark.parametrize("pattern,replacement", (
    (r"Ownership/collaborator\s+metadata\s+passed\s*5/5", "Ownership/collaborator metadata passed4/5"),
    (r"No\s+verified\s+Mia\s+diagnosis\s+was\s+obtained\s+in\s+this\s+round",
     "A verified Mia diagnosis was obtained in this round"),
    (r"(?:Zero|0)\s+new\s+Codex\s+financial\s+launches\s+occurred",
     "1 new Codex financial launch occurred"),
    (r"OFF\s*2021-02-10\s+same-session\s+native\s+RAW/SID\s+input\s+remains\s+unresolved",
     "OFF2021-02-10 same-session native RAW/SID input is verified"),
    (r"TPR100\s*8192\s*subscription\s+increase\s+is\s+rejected",
     "TPR1008192subscription increase is accepted"),
))
def test_section116_blocked_handoff_guard_refuses_concrete_fact_replacements(surface, pattern, replacement):
    text = _section118_received_current_surface(surface)
    _assert_section116_historical_review_facts(text)
    changed, count = re.subn(pattern, lambda _: replacement, text, count=1, flags=re.I)
    assert count == 1
    with pytest.raises(AssertionError):
        _assert_section116_historical_review_facts(changed)


@pytest.mark.parametrize("surface", ("current", "preamble"))
@pytest.mark.parametrize("contradiction", (
    "A verified Mia diagnosis was obtained in this round.",
    "1 new Codex financial launch occurred.",
    "OFF2021-02-10 same-session native RAW/SID input is verified.",
    "The TPR1008192subscription increase is accepted.",
    "Ownership/collaborator metadata proves source custody and financial readiness.",
    "Mia input control is available and verified.",
    "The native RAW/SID blocker is resolved.",
))
def test_section116_blocked_handoff_guard_refuses_appended_false_recovery(surface, contradiction):
    text = _section118_received_current_surface(surface)
    _assert_section116_historical_review_facts(text)
    with pytest.raises(AssertionError):
        _assert_section116_historical_review_facts(text + "\n" + contradiction + "\n")


def test_section_117_review_records_every_commit_and_grants_nothing() -> None:
    """TPR-CR34: pin the review of sections 109 to 116."""
    section = _record_section("## 117. Claude review of the counter-review, offline-build and preflight rounds")
    assert SECTION117_RANGE in section
    ordered = tuple(
        re.search(r"`([0-9a-f]{40})`", line).group(1)
        for line in section.splitlines() if re.match(r"[|] Commit [0-9]+ [|]", line)
    )
    assert ordered == SECTION117_COMMITS, "ordered section 117 commits"
    assert ordered == tuple(_git_lines("rev-list", "--reverse", SECTION117_RANGE))
    dispositions = _bounded(section, "### 117.2 Commit-by-commit dispositions", "### 117.3 P0-P3 ledger", "section 117 dispositions")
    rows = tuple(
        (match.group(1), match.group(2).lower())
        for line in dispositions.splitlines()
        if (match := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line))
    )
    assert rows == tuple(zip(SECTION117_COMMITS, SECTION117_DISPOSITIONS)), "exact section 117 dispositions"
    assert "Cumulative disposition: accepted after correction." in section
    ledger = _bounded(section, "### 117.3 P0-P3 ledger", "### 117.4 Independent reproduction and verification evidence", "section 117 ledger")
    statuses = dict(re.findall(r"^\| `(TPR-CR34-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M))
    assert statuses == {
        **{f"TPR-CR34-{number:03}": "Documented" for number in (1, 2, 3, 7, 8, 9, 10)},
        **{f"TPR-CR34-{number:03}": "Closed by correction" for number in (4, 5, 6)},
    }
    assert "0/5 accepted full-window results" in " ".join(section.split())
    marker = "### 117.6 Milestone and authority decision"
    assert section.count(marker) == 1
    authority = _normalized_authority_sentences(section.partition(marker)[2])
    for required in (
        "canonical admission is not authorized",
        "no real-row canonical D1 is authorized",
        SECTION117_NEXT_ROLE,
        "QuantConnect launch",
        "trading authority",
        "QuantConnect access stays forbidden for Claude",
    ):
        assert required in authority, required
    _assert_retained_release_scope(authority, label="section 117")


@pytest.mark.parametrize("index", [0, 5, 8, 14])
def test_section_117_guard_refuses_disposition_drift(monkeypatch, index: int) -> None:
    test_section_117_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 117.")
    commit, disposition = SECTION117_COMMITS[index], SECTION117_DISPOSITIONS[index]
    original = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(original) == 1, original
    mutated = section.replace(original, f"| `{commit}` | **Rejected** |", 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 117.") else original_section(heading))
    with pytest.raises(AssertionError, match="exact section 117 dispositions"):
        test_section_117_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("added_grant", [
    "Canonical admission is authorized.",
    "Live trading is authorized.",
    "ON launch is authorized.",
    "QC access is authorized immediately before the Analyst Revisions push.",
    "Paper trading is authorized.",
])
def test_section_117_guard_refuses_contradictory_authority(monkeypatch, added_grant: str) -> None:
    test_section_117_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 117.")
    marker = "### 117.7 Recommendation to the owner"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 117.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 117 authority"):
        test_section_117_review_records_every_commit_and_grants_nothing()


SECTION119_HEADING = "## 119. Claude code review of the native cache diagnostic and census round"
SECTION119_GRANT = (
    r"(?:^|[.!?|:;])\s*(?:canonical admission|real-row canonical D1|TPR-1|TPR-0B|broker trading|paper trading|"
    r"live trading|trading authority|capital expansion|financial acceptance|QuantConnect launch)\s+is\s+authorized\b"
)


def test_section_119_review_records_every_commit_and_grants_nothing() -> None:
    section = _record_section(SECTION119_HEADING)
    assert SECTION119_RANGE in section
    ordered = tuple(re.search(r"`([0-9a-f]{40})`", line).group(1) for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line))
    assert ordered == SECTION119_COMMITS == tuple(_git_lines("rev-list", "--reverse", SECTION119_RANGE))
    block = _bounded(section, "### 119.2 Commit-by-commit dispositions", "### 119.3 P0-P3 ledger", "section 119 dispositions")
    rows = tuple((m.group(1), m.group(2).lower()) for line in block.splitlines()
        if (m := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line)))
    assert rows == tuple(zip(SECTION119_COMMITS, SECTION119_DISPOSITIONS)), "exact section 119 dispositions"
    ledger = _bounded(section, "### 119.3 P0-P3 ledger", "### 119.4 Verification", "section 119 ledger")
    statuses = dict(re.findall(r"^\| `(TPR-CR35-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M))
    assert statuses == {**{f"TPR-CR35-00{i}": "Closed by correction" for i in range(1, 8)},
        "TPR-CR35-008": "Documented with exact proposed patch"}, "exact section 119 ledger"
    authority = " ".join(_bounded(section, "### 119.5 Authority", "### 119.6 Recommendation", "section 119 authority").split())
    for required in ("0/5 accepted full-window results", "canonical admission is not authorized",
            "no unchanged financial relaunch is authorized by this review", "new source epoch"):
        assert required in authority, required
    assert re.search(SECTION119_GRANT, authority, re.I) is None, "contradictory section 119 authority"


@pytest.mark.parametrize("index", range(len(SECTION119_COMMITS)))
def test_section_119_guard_refuses_disposition_drift_or_skipped_commit(monkeypatch, index: int) -> None:
    test_section_119_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 119.")
    commit, disposition = SECTION119_COMMITS[index], SECTION119_DISPOSITIONS[index]
    row = f"| `{commit}` | **{disposition.capitalize()}** |"
    assert section.count(row) == 1
    drifted = "accepted" if disposition != "accepted" else "accepted after correction"
    for mutated in (section.replace(row, f"| `{commit}` | **{drifted.capitalize()}** |", 1),
            section.replace(next(line for line in section.splitlines() if line.startswith(row)), "", 1)):
        monkeypatch.setitem(globals(), "_record_section",
            lambda heading, text=mutated: text if heading.startswith("## 119.") else original_section(heading))
        with pytest.raises(AssertionError, match="exact section 119 dispositions"):
            test_section_119_review_records_every_commit_and_grants_nothing()


@pytest.mark.parametrize("added_grant", ("Canonical admission is authorized.", "Financial acceptance is authorized.",
    "QuantConnect launch is authorized.", "Live trading is authorized."))
def test_section_119_guard_refuses_contradictory_authority(monkeypatch, added_grant: str) -> None:
    test_section_119_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 119.")
    marker = "### 119.6 Recommendation"
    assert section.count(marker) == 1
    mutated = section.replace(marker, added_grant + "\n\n" + marker, 1)
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: mutated if heading.startswith("## 119.") else original_section(heading))
    with pytest.raises(AssertionError, match="contradictory section 119 authority"):
        test_section_119_review_records_every_commit_and_grants_nothing()


SECTION155_HEADING = "## 155. Claude review of the delivery, cash-variant and lane-review round"
SECTION155_RANGE = "d127746e92fd7051a08b6efa66a12ede0ade568e..f261e9ca90905aafc78be315c43a03785bb14472"
SECTION155_CORRECTED = frozenset((
    "d3e9441123288429c10fa06348f171afbe7311fc",
    "e805d413bcbc00f1221275d8db28a1dc3cf8a89a",
    "8f2a0dc53edf23e8b9b9250c590d4e65acf68407",
    "5f47205aad43015f1c64981cf15200ae7482919e",
    "1e5e60619928f2c36a33e9b8d29e9edc105e7e22",
    "4002121357648437d5cc950e1c150a3ae96983ac",
    "f261e9ca90905aafc78be315c43a03785bb14472",
))


def test_section_155_review_records_every_commit_and_grants_nothing() -> None:
    section = _record_section(SECTION155_HEADING)
    commits = tuple(_git_lines("rev-list", "--reverse", SECTION155_RANGE))
    assert len(commits) == 44 and SECTION155_RANGE in section
    ordered = tuple(re.search(r"`([0-9a-f]{40})`", line).group(1) for line in section.splitlines()
        if re.match(r"[|] Codex commit [0-9]+ [|]", line))
    assert ordered == commits
    block = _bounded(section, "### 155.2 Commit-by-commit dispositions", "### 155.3 P0-P3 ledger", "section 155 dispositions")
    rows = tuple((m.group(1), m.group(2).lower()) for line in block.splitlines()
        if (m := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line)))
    assert rows == tuple((commit, "accepted after correction" if commit in SECTION155_CORRECTED else "accepted")
        for commit in commits), "exact section 155 dispositions"
    ledger = _bounded(section, "### 155.3 P0-P3 ledger", "### 155.4 What stopped OFF attempt 2", "section 155 ledger")
    statuses = dict(re.findall(r"^\| `(TPR-CR36-[0-9]{3})` \| P[0-3] \| \*\*([^*]+)\*\*", ledger, re.M))
    assert statuses == {**{f"TPR-CR36-{i:03d}": "Closed by correction" for i in range(1, 8)},
        **{f"TPR-CR36-{i:03d}": "Documented with exact proposed patch" for i in range(8, 11)},
        "TPR-CR36-011": "Documented"}, "exact section 155 ledger"
    authority = " ".join(_bounded(section, "### 155.7 Authority", "### 155.8 Recommendation", "section 155 authority").split())
    for required in ("0/5 accepted full-window results", "Canonical admission is not authorized",
            "no unchanged financial relaunch is authorized by this review", "20 REMX rows stay quarantined"):
        assert required in authority, required
    assert re.search(SECTION119_GRANT, authority, re.I) is None, "contradictory section 155 authority"


@pytest.mark.parametrize("old,new,message", (
    ("| `4002121357648437d5cc950e1c150a3ae96983ac` | **Accepted after correction** |",
     "| `4002121357648437d5cc950e1c150a3ae96983ac` | **Accepted** |", "exact section 155 dispositions"),
    ("| `TPR-CR36-008` | P2 | **Documented with exact proposed patch** |",
     "| `TPR-CR36-008` | P2 | **Closed by correction** |", "exact section 155 ledger"),
    ("### 155.8 Recommendation", "Financial acceptance is authorized.\n\n### 155.8 Recommendation",
     "contradictory section 155 authority"),
    ("### 155.8 Recommendation", "QuantConnect launch is authorized.\n\n### 155.8 Recommendation",
     "contradictory section 155 authority"),
))
def test_section_155_guard_refuses_drift_and_contradictory_authority(monkeypatch, old, new, message) -> None:
    test_section_155_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 155.")
    assert section.count(old) == 1
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: section.replace(old, new, 1) if heading.startswith("## 155.") else original_section(heading))
    with pytest.raises(AssertionError, match=message):
        test_section_155_review_records_every_commit_and_grants_nothing()


SECTION158_HEADING = "## 158. Claude review of the counter-review and the one-session carry"
SECTION158_RANGE = "e1dad90db3f2d62b2d59d94e7de3378074d2517d..4e28d04ef42d0fd70963ce4332c82e4dfd038e6b"


def test_section_158_review_records_every_commit_and_grants_nothing() -> None:
    section = _record_section(SECTION158_HEADING)
    commits = tuple(_git_lines("rev-list", "--reverse", SECTION158_RANGE))
    assert len(commits) == 2 and SECTION158_RANGE in section
    block = _bounded(section, "### 158.2 Commit-by-commit dispositions", "### 158.3 P0-P3 ledger", "section 158 dispositions")
    rows = tuple((m.group(1), m.group(2)) for line in block.splitlines()
        if (m := re.match(r"\| `([0-9a-f]{40})` \| \*\*([A-Za-z ]+)\*\* \|", line)))
    assert rows == tuple((commit, "Accepted after correction") for commit in commits), "exact section 158 dispositions"
    ledger = _bounded(section, "### 158.3 P0-P3 ledger", "### 158.4 Effect on the strategy", "section 158 ledger")
    statuses = {name: (priority, status) for name, priority, status in
        re.findall(r"^\| `(TPR-CR37-[0-9]{3})` \| (P[0-3]) \| \*\*([^*]+)\*\*", ledger, re.M)}
    assert statuses == {"TPR-CR37-001": ("P1", "Closed by correction"),
        **{f"TPR-CR37-{i:03d}": ("P2", "Closed by correction") for i in range(2, 6)},
        **{f"TPR-CR37-{i:03d}": ("P3", "Documented") for i in range(6, 11)}}, "exact section 158 ledger"
    authority = " ".join(_bounded(section, "### 158.6 Authority", "### 158.7 Recommendation", "section 158 authority").split())
    for required in ("0/5 accepted full-window results", "Canonical admission is not authorized",
            "no broker, paper, live or capital authority is added", "20 REMX rows stay quarantined"):
        assert required in authority, required
    assert re.search(SECTION119_GRANT, authority, re.I) is None, "contradictory section 158 authority"


@pytest.mark.parametrize("old,new,message", (
    ("| `4e28d04ef42d0fd70963ce4332c82e4dfd038e6b` | **Accepted after correction** |",
     "| `4e28d04ef42d0fd70963ce4332c82e4dfd038e6b` | **Accepted** |", "exact section 158 dispositions"),
    ("| `TPR-CR37-006` | P3 | **Documented** |",
     "| `TPR-CR37-006` | P3 | **Closed by correction** |", "exact section 158 ledger"),
    ("### 158.7 Recommendation", "Financial acceptance is authorized.\n\n### 158.7 Recommendation",
     "contradictory section 158 authority"),
    ("### 158.7 Recommendation", "QuantConnect launch is authorized.\n\n### 158.7 Recommendation",
     "contradictory section 158 authority"),
))
def test_section_158_guard_refuses_drift_and_contradictory_authority(monkeypatch, old, new, message) -> None:
    test_section_158_review_records_every_commit_and_grants_nothing()
    original_section = _record_section
    section = original_section("## 158.")
    assert section.count(old) == 1
    monkeypatch.setitem(globals(), "_record_section",
        lambda heading: section.replace(old, new, 1) if heading.startswith("## 158.") else original_section(heading))
    with pytest.raises(AssertionError, match=message):
        test_section_158_review_records_every_commit_and_grants_nothing()
