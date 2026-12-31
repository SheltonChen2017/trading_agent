"""Small, deterministic, offline Form 4 XML fixture parser.

The parser is not an EDGAR client. Callers must supply accession and public
acceptance metadata from an immutable source boundary. XML rows are never
silently discarded: every non-derivative and derivative transaction becomes
a :class:`ParsedTransaction` with a named pre-aggregation disposition.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from decimal import Decimal, DecimalException, InvalidOperation, localcontext
from xml.etree import ElementTree

from research.insider_buying.contracts import (
    CANONICAL_SPEC,
    AvailabilityPrecision,
    ClassificationOutcome,
    ContractError,
    ExecutionRule,
    FilingEnvelope,
    PARSED_OWNERSHIP_FORMS,
    ParsedFiling,
    ParsedTransaction,
    PublicAvailability,
    ReportingOwner,
    TransactionDiagnostic,
)


MAX_XML_BYTES = 2 * 1024 * 1024
_PRIVATE_WORDS = (
    "private purchase",
    "private transaction",
    "privately negotiated",
)
_RANGE_WORDS = ("price range", "range of prices", "prices ranging")
_PLAN_WORDS = ("10b5-1", "10b5 1")
_DECIMAL_RE = re.compile(r"^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)$")
_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_COMMON_STOCK_TITLE_RE = re.compile(
    r"^(?:class\s+(?:[a-z]|[0-9]{1,2})\s+)?common stock"
    r"(?:,\s*(?:"
    r"no par value|"
    r"par value\s+\$?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)"
    r"(?:\s+per share)?|"
    r"\$?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)\s+par value"
    r"(?:\s+per share)?"
    r"))?$",
    re.IGNORECASE | re.ASCII,
)
_PRICE_NUMBER_BODY = (
    r"(?:[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|"
    r"[0-9]+(?:\.[0-9]+)?|\.[0-9]+)"
)
_PRICE_NUMBER_CORE = r"\$?" + _PRICE_NUMBER_BODY
_PRICE_CURRENCY_CORE = r"\$" + _PRICE_NUMBER_BODY
_PRICE_NUMBER_TOKEN = (
    r"(?<![0-9A-Za-z_])" + _PRICE_NUMBER_CORE + r"(?![0-9A-Za-z_])"
)
_PRICE_CURRENCY_TOKEN = (
    r"(?<![0-9A-Za-z_])" + _PRICE_CURRENCY_CORE + r"(?![0-9A-Za-z_])"
)
_PRICE_RANGE_PATTERNS = (
    re.compile(
        r"\bprices?(?:\s+per\s+share)?\s+"
        r"(?:"
        r"(?:(?:that|which)\s+)?"
        r"(?:range(?:d|s|ing)?|var(?:y|ies|ied|ying))\b|"
        r"(?:of|paid\s+for)\s+the\s+shares\s+"
        r"(?:range(?:d|s|ing)?|var(?:y|ies|ied|ying))\b|"
        r"(?:in|within)\s+(?:(?:the|a)\s+)?range\b|"
        r"reflects?\s+executions?\s+in\s+(?:a\s+)?range\b"
        r")",
        re.IGNORECASE | re.ASCII,
    ),
    re.compile(
        r"\bprices?(?:\s+per\s+share)?\s+"
        r"(?:(?:was|were|is|are)\s+)?"
        r"(?:"
        r"(?:between|from)\s+"
        + _PRICE_NUMBER_TOKEN
        + r"\s+(?:and|to|through)\s+"
        + _PRICE_NUMBER_TOKEN
        + r"|"
        + _PRICE_NUMBER_TOKEN
        + r"\s+(?:to|through)\s+"
        + _PRICE_NUMBER_TOKEN
        + r")\b",
        re.IGNORECASE | re.ASCII,
    ),
    re.compile(
        r"(?:"
        r"\b(?:between|from)\s+"
        + _PRICE_NUMBER_TOKEN
        + r"\s+(?:and|to|through)\s+"
        + _PRICE_NUMBER_TOKEN
        + r"|"
        + _PRICE_NUMBER_TOKEN
        + r"\s*(?:-|\u2013|\u2014|and|to|through)\s*"
        + _PRICE_NUMBER_TOKEN
        + r")\s+per\s+share\b",
        re.IGNORECASE | re.ASCII,
    ),
    re.compile(
        r"\bprices?(?:\s+per\s+share)?\s+"
        r"(?:"
        r"(?:(?:was|were|is|are|of)\s+)?"
        + _PRICE_CURRENCY_TOKEN
        + r"\s*(?:-|\u2013|\u2014|and)\s*"
        + _PRICE_CURRENCY_TOKEN
        + r"\b|as\s+low\s+as\s+"
        + _PRICE_CURRENCY_TOKEN
        + r"\s+and\s+as\s+high\s+as\s+"
        + _PRICE_CURRENCY_TOKEN
        + r"\b)",
        re.IGNORECASE | re.ASCII,
    ),
)
_MAX_DECIMAL_TEXT_LENGTH = 128
_MAX_DECIMAL_DIGITS = 64
_MAX_DECIMAL_SCALE = 64
_XML_DECLARATION_RE = re.compile(
    r"^<\?xml\s+[^>]*?encoding\s*=\s*(['\"])(?P<encoding>[^'\"]+)\1[^>]*?\?>",
    re.IGNORECASE,
)


class Form4ParseError(ContractError):
    """The supplied filing cannot satisfy the pinned offline schema."""


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _children(element: ElementTree.Element, name: str):
    return [child for child in element if _local_name(child.tag) == name]


def _descendants(element: ElementTree.Element, name: str):
    return [child for child in element.iter() if _local_name(child.tag) == name]


def _first(element: ElementTree.Element, name: str):
    matches = _descendants(element, name)
    if len(matches) > 1:
        raise Form4ParseError(
            f"REFUSED: XML schema field appears more than once: {name}"
        )
    return matches[0] if matches else None


def _at(element: ElementTree.Element, path: tuple[str, ...]):
    """Return the field at its exact ownership-schema path, or None if absent.

    A uniquely named field under any other parent is refused. Accepting it by
    name alone would let, say, a code in an unrelated wrapper classify a row.
    """

    target = _first(element, path[-1])
    if target is None:
        return None
    node = element
    for step in path:
        matches = _children(node, step)
        if len(matches) != 1:
            raise Form4ParseError(
                f"REFUSED: XML schema field is misplaced: {path[-1]}"
            )
        node = matches[0]
    if node is not target:
        raise Form4ParseError(f"REFUSED: XML schema field is misplaced: {path[-1]}")
    return node


def _text(element: ElementTree.Element | None, *path: str) -> str | None:
    if element is None:
        return None
    name = path[-1]
    target = _at(element, path)
    if target is None:
        return None
    if list(target) or (target.tail is not None and target.tail.strip()):
        raise Form4ParseError(
            f"REFUSED: XML scalar field contains mixed content: {name}"
        )
    if target.text is None:
        return None
    value = target.text.strip()
    return value or None


def _value(element: ElementTree.Element, *path: str) -> str | None:
    container_name = path[-1]
    container = _at(element, path)
    if container is None:
        return None
    if (
        container.attrib
        or (container.text is not None and container.text.strip())
        or (container.tail is not None and container.tail.strip())
    ):
        raise Form4ParseError(
            f"REFUSED: XML value container contains mixed content: {container_name}"
        )
    for child in container:
        child_name = _local_name(child.tag)
        if child_name not in {"value", "footnoteId"}:
            raise Form4ParseError(
                "REFUSED: XML value container has an unsupported child: "
                f"{container_name}"
            )
        if child_name == "value" and child.attrib:
            raise Form4ParseError(
                f"REFUSED: XML value field has unsupported attributes: {container_name}"
            )
        if child_name == "footnoteId":
            if "id" not in child.attrib or not child.attrib["id"].strip():
                raise Form4ParseError(
                    "REFUSED: transaction footnote reference id is missing"
                )
            if (
                list(child)
                or (child.text is not None and child.text.strip())
                or (child.tail is not None and child.tail.strip())
                or set(child.attrib) != {"id"}
            ):
                raise Form4ParseError(
                    "REFUSED: XML value footnote reference is malformed: "
                    f"{container_name}"
                )
    return _text(container, "value")


def _required_text(element: ElementTree.Element, name: str) -> str:
    value = _text(element, name)
    if value is None:
        raise Form4ParseError(f"REFUSED: required XML field is missing: {name}")
    return value


def _parse_bool(raw: str | None) -> bool | None:
    if raw is None:
        return None
    normalized = raw.strip()
    if normalized in {"1", "true"}:
        return True
    if normalized in {"0", "false"}:
        return False
    return None


def _parse_decimal(raw: str | None) -> Decimal | None:
    if raw is None:
        return None
    normalized = raw.strip()
    if (
        not normalized
        or len(normalized) > _MAX_DECIMAL_TEXT_LENGTH
        or _DECIMAL_RE.fullmatch(normalized) is None
    ):
        return None
    try:
        value = Decimal(normalized)
    except (InvalidOperation, AttributeError):
        return None
    value_tuple = value.as_tuple()
    if (
        not value.is_finite()
        or len(value_tuple.digits) > _MAX_DECIMAL_DIGITS
        or abs(value_tuple.exponent) > _MAX_DECIMAL_SCALE
    ):
        return None
    return value


def _multiply_decimals(
    first: Decimal | None, second: Decimal | None
) -> Decimal | None:
    if first is None or second is None:
        return None
    precision = max(
        28,
        len(first.as_tuple().digits) + len(second.as_tuple().digits),
    )
    try:
        with localcontext() as context:
            context.prec = precision
            result = first * second
    except DecimalException:
        return None
    return result if result.is_finite() else None


def _parse_date(raw: str | None) -> date | None:
    if raw is None:
        return None
    normalized = raw.strip()
    if _DATE_RE.fullmatch(normalized) is None:
        return None
    try:
        return date.fromisoformat(normalized)
    except ValueError:
        return None


def _normalize_cik(raw: str, field: str) -> str:
    if re.fullmatch(r"[0-9]{1,10}", raw) is None:
        raise Form4ParseError(f"REFUSED: {field} is not a numeric CIK")
    return raw.zfill(10)


def _availability(value: datetime | date) -> PublicAvailability:
    if isinstance(value, datetime):
        if value.utcoffset() is None:
            raise Form4ParseError(
                "REFUSED: acceptance timestamp must include a timezone"
            )
        return PublicAvailability(
            accepted_at=value,
            accepted_date=value.date(),
            precision=AvailabilityPrecision.ACCEPTANCE_TIMESTAMP,
            execution_rule=ExecutionRule.NEXT_REGULAR_OPEN_AFTER_ACCEPTANCE,
        )
    if isinstance(value, date):
        return PublicAvailability(
            accepted_at=None,
            accepted_date=value,
            precision=AvailabilityPrecision.ACCEPTANCE_DATE_ONLY,
            execution_rule=ExecutionRule.NEXT_REGULAR_OPEN_AFTER_ACCEPTANCE_DATE,
        )
    raise Form4ParseError("REFUSED: acceptance metadata must be a date or datetime")


def _common_stock(title: str | None) -> bool:
    """Recognize only a narrow provisional common-stock title grammar.

    Raw filing text cannot establish a point-in-time security/share-class
    identity.  This guard therefore accepts only an explicit common-stock
    title (with an optional class and par-value suffix) and fails closed on
    rights, units, warrants, options, and other compound instruments.
    """

    if title is None:
        return False
    normalized = re.sub(r"\s+", " ", title.strip())
    return _COMMON_STOCK_TITLE_RE.fullmatch(normalized) is not None


def _footnote_features(text: str) -> tuple[bool, bool, bool]:
    """Classify one immutable footnote once, without cross-footnote synthesis."""

    normalized = re.sub(r"\s+", " ", text.strip())
    lowered = normalized.lower()
    price_range_mentioned = any(word in lowered for word in _RANGE_WORDS) or any(
        pattern.search(normalized) is not None
        for pattern in _PRICE_RANGE_PATTERNS
    )
    private_purchase_mentioned = any(word in lowered for word in _PRIVATE_WORDS)
    plan_mentioned = any(word in lowered for word in _PLAN_WORDS)
    return price_range_mentioned, private_purchase_mentioned, plan_mentioned


def _flat_footnote_definitions(
    root: ElementTree.Element,
) -> tuple[ElementTree.Element, ...]:
    """Return one flat, root-level footnote inventory or refuse the XML.

    ``Element.itertext()`` on nested ``footnote`` elements repeats every
    descendant's prose in each ancestor.  Besides crossing footnote lineage,
    that permits quadratic retained text and regex work inside a bounded raw
    XML envelope.  The provisional parser therefore accepts only one plain
    root-level ``footnotes`` container whose children are flat definitions.
    """

    containers = _descendants(root, "footnotes")
    definitions = _descendants(root, "footnote")
    if not containers:
        if definitions:
            raise Form4ParseError(
                "REFUSED: footnote XML structure is incomplete or ambiguous"
            )
        return ()

    direct_containers = _children(root, "footnotes")
    if len(containers) != 1 or len(direct_containers) != 1:
        raise Form4ParseError(
            "REFUSED: footnote XML structure is incomplete or ambiguous"
        )
    container = containers[0]
    if direct_containers[0] is not container:
        raise Form4ParseError(
            "REFUSED: footnote XML structure is incomplete or ambiguous"
        )

    direct_definitions = _children(container, "footnote")
    if (
        container.attrib
        or (container.text is not None and container.text.strip())
        or (container.tail is not None and container.tail.strip())
        or len(direct_definitions) != len(container)
        or tuple(id(node) for node in direct_definitions)
        != tuple(id(node) for node in definitions)
    ):
        raise Form4ParseError(
            "REFUSED: footnote XML structure is incomplete or ambiguous"
        )

    for node in direct_definitions:
        if (
            set(node.attrib) != {"id"}
            or list(node)
            or (node.tail is not None and node.tail.strip())
        ):
            raise Form4ParseError(
                "REFUSED: footnote XML structure is incomplete or ambiguous"
            )
    return tuple(direct_definitions)


def _footnote_references(element: ElementTree.Element) -> tuple[str, ...]:
    ids: set[str] = set()
    for node in element.iter():
        if _local_name(node.tag) != "footnoteId":
            continue
        footnote_id = node.attrib.get("id", "").strip()
        if not footnote_id:
            raise Form4ParseError("REFUSED: transaction footnote reference id is missing")
        ids.add(footnote_id)
    return tuple(sorted(ids))


def _classify(
    *,
    form_type: str,
    owners: tuple[ReportingOwner, ...],
    derivative: bool,
    security_title: str | None,
    transaction_date: date | None,
    transaction_code: str | None,
    acquired_disposed: str | None,
    shares: Decimal | None,
    price: Decimal | None,
    purchase_value: Decimal | None,
    direct_indirect: str | None,
    price_range_mentioned: bool,
    unresolved_footnote: bool,
) -> tuple[ClassificationOutcome, ...]:
    reasons: list[ClassificationOutcome] = []

    def add(outcome: ClassificationOutcome) -> None:
        if outcome not in reasons:
            reasons.append(outcome)

    if form_type not in CANONICAL_SPEC.allowed_forms:
        add(ClassificationOutcome.EXCLUDE_UNSUPPORTED_FORM)
    elif form_type != CANONICAL_SPEC.primary_form:
        add(ClassificationOutcome.EXCLUDE_AMENDED_FILING)
    if derivative:
        add(ClassificationOutcome.EXCLUDE_DERIVATIVE)
    if len(owners) != 1:
        add(ClassificationOutcome.EXCLUDE_MULTIPLE_REPORTING_OWNERS)
    if not owners or any(not owner.relationship_complete for owner in owners):
        add(ClassificationOutcome.EXCLUDE_INCOMPLETE_OWNER_RELATIONSHIP)
    has_ineligible_ten_percent_owner = any(
        owner.is_ten_percent_owner
        and not (owner.is_director or owner.is_officer)
        for owner in owners
    )
    if has_ineligible_ten_percent_owner:
        add(ClassificationOutcome.EXCLUDE_TEN_PERCENT_OWNER)
    if (
        owners
        and all(not owner.is_director and not owner.is_officer for owner in owners)
    ):
        add(ClassificationOutcome.EXCLUDE_NO_OFFICER_OR_DIRECTOR)
    if not _common_stock(security_title):
        add(ClassificationOutcome.EXCLUDE_NON_COMMON_STOCK)
    code = transaction_code
    if code == "S":
        add(ClassificationOutcome.EXCLUDE_SALE)
    elif code == "G":
        add(ClassificationOutcome.EXCLUDE_GIFT)
    elif code == "A":
        add(ClassificationOutcome.EXCLUDE_AWARD_OR_GRANT)
    elif code != CANONICAL_SPEC.transaction_code:
        add(ClassificationOutcome.EXCLUDE_NON_PURCHASE_TRANSACTION_CODE)
    if acquired_disposed != CANONICAL_SPEC.acquired_disposed_code:
        add(ClassificationOutcome.EXCLUDE_NOT_ACQUIRED)
    if direct_indirect != CANONICAL_SPEC.ownership_nature:
        add(ClassificationOutcome.EXCLUDE_INDIRECT_OWNERSHIP)
    if transaction_date is None:
        add(ClassificationOutcome.EXCLUDE_MISSING_TRANSACTION_DATE)
    if shares is None or shares <= 0:
        add(ClassificationOutcome.EXCLUDE_NONPOSITIVE_SHARES)

    if price_range_mentioned:
        add(ClassificationOutcome.EXCLUDE_PRICE_RANGE)
    if price is None or price <= 0:
        add(ClassificationOutcome.EXCLUDE_MISSING_OR_NONPOSITIVE_PRICE)
    if shares is not None and price is not None and purchase_value is None:
        add(ClassificationOutcome.EXCLUDE_UNREPRESENTABLE_PURCHASE_VALUE)
    if unresolved_footnote:
        add(ClassificationOutcome.EXCLUDE_UNRESOLVED_FOOTNOTE)

    if not reasons:
        return (ClassificationOutcome.ELIGIBLE_FOR_LOT_AGGREGATION,)
    return tuple(reasons)


def _diagnostics(
    *,
    owners: tuple[ReportingOwner, ...],
    private_purchase_mentioned: bool,
    plan_mentioned: bool,
    aff10b5_one: bool | None,
) -> tuple[TransactionDiagnostic, ...]:
    """Return retained PDF-defined features without changing eligibility."""

    flags: list[TransactionDiagnostic] = []

    def add(flag: TransactionDiagnostic) -> None:
        if flag not in flags:
            flags.append(flag)

    if private_purchase_mentioned:
        add(TransactionDiagnostic.PRIVATE_PURCHASE_FOOTNOTE_MENTION)
    if aff10b5_one is True:
        add(TransactionDiagnostic.TEN_B5_1_PLAN)
    elif plan_mentioned:
        add(TransactionDiagnostic.TEN_B5_1_FOOTNOTE_MENTION)
    if any(
        owner.is_ten_percent_owner and (owner.is_director or owner.is_officer)
        for owner in owners
    ):
        add(
            TransactionDiagnostic.TEN_PERCENT_OWNER_WITH_OFFICER_OR_DIRECTOR_ROLE
        )
    return tuple(flags)


def parse_form4_xml(
    xml_bytes: bytes,
    *,
    accession_number: str,
    acceptance: datetime | date,
    source_name: str,
    amends_accession: str | None = None,
) -> ParsedFiling:
    """Parse one trusted byte image without performing any external access."""

    if not isinstance(xml_bytes, bytes):
        raise Form4ParseError("REFUSED: XML source must be bytes")
    if not xml_bytes or len(xml_bytes) > MAX_XML_BYTES:
        raise Form4ParseError("REFUSED: XML source is empty or exceeds 2 MiB")
    if b"\x00" in xml_bytes:
        raise Form4ParseError("REFUSED: Form 4 XML must be UTF-8 encoded")
    try:
        decoded_source = xml_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise Form4ParseError(
            "REFUSED: Form 4 XML must be UTF-8 encoded"
        ) from exc
    upper_source = decoded_source.upper()
    if "<!DOCTYPE" in upper_source or "<!ENTITY" in upper_source:
        raise Form4ParseError("REFUSED: DTD/entity declarations are prohibited")
    declaration = _XML_DECLARATION_RE.match(decoded_source)
    if (
        declaration is not None
        and declaration.group("encoding").casefold() != "utf-8"
    ):
        raise Form4ParseError("REFUSED: XML declaration must specify UTF-8")
    try:
        root = ElementTree.fromstring(decoded_source)
    except ElementTree.ParseError as exc:
        raise Form4ParseError(f"REFUSED: malformed Form 4 XML: {exc}") from exc
    if _local_name(root.tag) != "ownershipDocument":
        raise Form4ParseError("REFUSED: root element is not ownershipDocument")

    form_type = _required_text(root, "documentType")
    if form_type not in PARSED_OWNERSHIP_FORMS:
        raise Form4ParseError(
            f"REFUSED: unsupported ownership-document form {form_type}"
        )
    if (form_type == "4/A") != (amends_accession is not None):
        raise Form4ParseError(
            "REFUSED: form type and amendment-lineage metadata disagree"
        )

    issuer = _at(root, ("issuer",))
    if issuer is None:
        raise Form4ParseError("REFUSED: issuer block is missing")
    issuer_cik = _normalize_cik(_required_text(issuer, "issuerCik"), "issuer CIK")
    issuer_name = _required_text(issuer, "issuerName")
    issuer_symbol = _text(issuer, "issuerTradingSymbol")

    owners: list[ReportingOwner] = []
    owner_blocks = _children(root, "reportingOwner")
    if len(owner_blocks) != len(_descendants(root, "reportingOwner")):
        raise Form4ParseError("REFUSED: reporting owner block is misplaced")
    for block in owner_blocks:
        owner_id = _at(block, ("reportingOwnerId",))
        relationship = _at(block, ("reportingOwnerRelationship",))
        if owner_id is None:
            raise Form4ParseError("REFUSED: reporting owner identity is missing")
        owners.append(
            ReportingOwner(
                owner_cik=_normalize_cik(
                    _required_text(owner_id, "rptOwnerCik"), "reporting owner CIK"
                ),
                owner_name=_required_text(owner_id, "rptOwnerName"),
                is_director=_parse_bool(_text(relationship, "isDirector")),
                is_officer=_parse_bool(_text(relationship, "isOfficer")),
                is_ten_percent_owner=_parse_bool(
                    _text(relationship, "isTenPercentOwner")
                ),
                is_other=_parse_bool(_text(relationship, "isOther")),
                officer_title=_text(relationship, "officerTitle"),
            )
        )
    owner_tuple = tuple(owners)

    footnote_map: dict[str, str] = {}
    footnote_feature_map: dict[str, tuple[bool, bool, bool]] = {}
    for node in _flat_footnote_definitions(root):
        footnote_id = node.attrib.get("id", "").strip()
        text = (node.text or "").strip()
        if not footnote_id or not text:
            raise Form4ParseError("REFUSED: footnote id/text is incomplete")
        if footnote_id in footnote_map:
            raise Form4ParseError(f"REFUSED: duplicate footnote id {footnote_id}")
        footnote_map[footnote_id] = text
        footnote_feature_map[footnote_id] = _footnote_features(text)

    source_sha256 = hashlib.sha256(xml_bytes).hexdigest()
    envelope = FilingEnvelope(
        accession_number=accession_number,
        form_type=form_type,
        issuer_cik=issuer_cik,
        issuer_name=issuer_name,
        issuer_symbol_raw=issuer_symbol,
        availability=_availability(acceptance),
        source_name=source_name,
        source_sha256=source_sha256,
        amends_accession=amends_accession,
    )

    transaction_nodes: list[tuple[ElementTree.Element, bool]] = []
    raw_transaction_nodes = {
        id(row): derivative
        for row_name, derivative in (
            ("nonDerivativeTransaction", False),
            ("derivativeTransaction", True),
        )
        for row in _descendants(root, row_name)
    }
    for table_name, row_name, derivative in (
        ("nonDerivativeTable", "nonDerivativeTransaction", False),
        ("derivativeTable", "derivativeTransaction", True),
    ):
        for table in _children(root, table_name):
            transaction_nodes.extend(
                (row, derivative) for row in _children(table, row_name)
            )
    collected_transaction_nodes = {
        id(row): derivative for row, derivative in transaction_nodes
    }
    if (
        len(collected_transaction_nodes) != len(transaction_nodes)
        or collected_transaction_nodes != raw_transaction_nodes
    ):
        raise Form4ParseError(
            "REFUSED: transaction XML structure is incomplete or ambiguous"
        )

    # The SEC schema carries this flag once per document, not per transaction:
    # it says at least one reported transaction was made under a plan.
    aff10b5_one = _parse_bool(_text(root, "aff10b5One"))
    transactions: list[ParsedTransaction] = []
    for row_index, (row, derivative) in enumerate(transaction_nodes):
        security_title = _value(row, "securityTitle")
        transaction_date = _parse_date(_value(row, "transactionDate"))
        transaction_code = _text(row, "transactionCoding", "transactionCode")
        acquired_disposed = _value(
            row, "transactionAmounts", "transactionAcquiredDisposedCode"
        )
        shares = _parse_decimal(_value(row, "transactionAmounts", "transactionShares"))
        price = _parse_decimal(
            _value(row, "transactionAmounts", "transactionPricePerShare")
        )
        shares_owned_after = _parse_decimal(
            _value(row, "postTransactionAmounts", "sharesOwnedFollowingTransaction")
        )
        direct_indirect = _value(row, "ownershipNature", "directOrIndirectOwnership")
        references = _footnote_references(row)
        unresolved = any(reference not in footnote_map for reference in references)
        texts = tuple(footnote_map[item] for item in references if item in footnote_map)
        features = tuple(
            footnote_feature_map[item]
            for item in references
            if item in footnote_feature_map
        )
        price_range_mentioned = any(item[0] for item in features)
        private_purchase_mentioned = any(item[1] for item in features)
        plan_mentioned = any(item[2] for item in features)
        purchase_value = _multiply_decimals(shares, price)
        outcomes = _classify(
            form_type=form_type,
            owners=owner_tuple,
            derivative=derivative,
            security_title=security_title,
            transaction_date=transaction_date,
            transaction_code=transaction_code,
            acquired_disposed=acquired_disposed,
            shares=shares,
            price=price,
            purchase_value=purchase_value,
            direct_indirect=direct_indirect,
            price_range_mentioned=price_range_mentioned,
            unresolved_footnote=unresolved,
        )
        diagnostics = _diagnostics(
            owners=owner_tuple,
            private_purchase_mentioned=private_purchase_mentioned,
            plan_mentioned=plan_mentioned,
            aff10b5_one=aff10b5_one,
        )
        event_id = hashlib.sha256(
            f"{accession_number}:{source_sha256}:{row_index}:{int(derivative)}".encode()
        ).hexdigest()
        transactions.append(
            ParsedTransaction(
                event_id=event_id,
                accession_number=accession_number,
                source_sha256=source_sha256,
                row_index=row_index,
                derivative=derivative,
                security_title_raw=security_title,
                transaction_date=transaction_date,
                transaction_code=transaction_code,
                acquired_disposed_code=acquired_disposed,
                shares=shares,
                price_per_share=price,
                purchase_value_usd=purchase_value,
                shares_owned_after=shares_owned_after,
                direct_indirect=direct_indirect,
                aff10b5_one=aff10b5_one,
                footnote_ids=references,
                footnote_texts=texts,
                outcomes=outcomes,
                diagnostics=diagnostics,
            )
        )

    return ParsedFiling(
        envelope=envelope,
        reporting_owners=owner_tuple,
        footnotes=tuple(sorted(footnote_map.items())),
        transactions=tuple(transactions),
    )
