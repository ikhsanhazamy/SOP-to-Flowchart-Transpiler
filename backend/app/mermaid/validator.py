"""Syntax validator for Mermaid.js flowchart code."""

from __future__ import annotations

import re

from app.core.exceptions import MermaidSyntaxError
from app.schemas.mermaid import MermaidValidationIssue, MermaidValidationReport

_HEADER_RE = re.compile(r"^(flowchart|graph)\s+(TD|TB|LR|RL|BT)\s*$")
_DIRECTIVE_RE = re.compile(
    r"^(?:%%|classDef\b|class\b|style\b|linkStyle\b|click\b|subgraph\b|direction\b)"
)
_RESERVED_NODE_IDS = frozenset(
    {
        "end",
        "subgraph",
        "graph",
        "flowchart",
        "style",
        "class",
        "classdef",
        "click",
        "linkstyle",
        "direction",
        "default",
    }
)
_NODE_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
# Edge arrow patterns supported in Mermaid flowcharts
_EDGE_SPLIT_RE = re.compile(
    r"\s+(?:"
    r"-->\|(?P<pipe_label>[^|]*)\|"
    r"|--\s+(?P<inline_label>[^->\n]+?)\s+-->"
    r"|-\.->\|(?P<dotted_pipe>[^|]*)\|"
    r"|==>\|(?P<thick_pipe>[^|]*)\|"
    r"|-->|-\.->|==>|---"
    r")\s+"
)
_NODE_DECL_RE = re.compile(
    r"^(?P<id>[A-Za-z][A-Za-z0-9_]*)"
    r"(?:"
    r"\(\[(?P<stadium>.*)\]\)"
    r"|\[(?P<rect>.*)\]"
    r"|\{(?P<rhombus>.*)\}"
    r"|\((?P<round>.*)\)"
    r")?$"
)
_UNCLOSED_PIPE_RE = re.compile(r"(?:-->|-\.->|==>)\s*\|[^|\n]*$")


def _strip_quoted_strings(line: str) -> tuple[str, bool]:
    """Remove double-quoted substrings and report whether quotes are balanced."""
    out: list[str] = []
    in_quote = False
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == '"':
            in_quote = not in_quote
            out.append('"')
        elif not in_quote:
            out.append(ch)
        i += 1
    return "".join(out), (not in_quote)


def _check_balanced_delimiters(unquoted_line: str) -> str | None:
    """Check balanced (), [], {} on a line with quoted content already stripped."""
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[str] = []
    for ch in unquoted_line:
        if ch in "([{":
            stack.append(ch)
        elif ch in ")]}":
            if not stack or stack[-1] != pairs[ch]:
                return f"Delimiter penutup '{ch}' tidak memiliki pasangan pembuka yang cocok."
            stack.pop()
    if stack:
        return f"Delimiter pembuka '{stack[-1]}' tidak ditutup."
    return None


def _extract_node_token(token: str) -> tuple[str | None, bool, str | None]:
    """Parse a node token like `N1["Label"]`, `A([Mulai])`, or bare `N1`.

    Returns:
        (node_id, has_shape, error_message)
    """
    cleaned = token.strip()
    if not cleaned:
        return None, False, "Token node kosong."

    match = _NODE_DECL_RE.match(cleaned)
    if not match:
        return None, False, f"Format node tidak valid: '{cleaned}'."

    node_id = match.group("id")
    if node_id in ("end",) or node_id.lower() in (_RESERVED_NODE_IDS - {"end"}):
        return (
            node_id,
            False,
            f"ID node '{node_id}' adalah kata kunci reserved Mermaid.js (gunakan misalnya 'END_NODE').",
        )
    shape_body = (
        match.group("stadium")
        if match.group("stadium") is not None
        else match.group("rect")
        if match.group("rect") is not None
        else match.group("rhombus")
        if match.group("rhombus") is not None
        else match.group("round")
    )
    has_shape = shape_body is not None
    if has_shape:
        inner = shape_body.strip().strip('"').strip()
        if not inner:
            return node_id, True, f"Label node '{node_id}' tidak boleh kosong."

    return node_id, has_shape, None


class MermaidSyntaxValidator:
    """Validates Mermaid.js flowchart syntax before rendering or exporting."""

    def validate(self, code: str) -> MermaidValidationReport:
        errors: list[MermaidValidationIssue] = []
        warnings: list[MermaidValidationIssue] = []

        if not code or not code.strip():
            errors.append(
                MermaidValidationIssue(
                    code="EMPTY_MERMAID_CODE",
                    message="Kode Mermaid tidak boleh kosong.",
                    line=1,
                )
            )
            return MermaidValidationReport(valid=False, errors=errors)

        raw_lines = code.splitlines()
        direction: str | None = None
        header_line_idx: int | None = None

        for idx, raw_line in enumerate(raw_lines, start=1):
            stripped = raw_line.strip()
            if not stripped or stripped.startswith("%%"):
                continue
            header_match = _HEADER_RE.match(stripped)
            if not header_match:
                errors.append(
                    MermaidValidationIssue(
                        code="INVALID_MERMAID_HEADER",
                        message=(
                            "Baris pertama kode Mermaid wajib berupa header flowchart valid, "
                            "misalnya 'flowchart TD' atau 'flowchart LR'."
                        ),
                        line=idx,
                    )
                )
            else:
                direction = header_match.group(2)
            header_line_idx = idx
            break

        if header_line_idx is None:
            errors.append(
                MermaidValidationIssue(
                    code="EMPTY_MERMAID_CODE",
                    message="Kode Mermaid hanya berisi komentar atau baris kosong.",
                    line=1,
                )
            )
            return MermaidValidationReport(valid=False, errors=errors)

        declared_nodes: set[str] = set()
        referenced_nodes: set[str] = set()
        edge_count = 0

        for idx, raw_line in enumerate(raw_lines, start=1):
            if idx <= header_line_idx:
                continue

            stripped = raw_line.strip()
            if not stripped or stripped == "end" or _DIRECTIVE_RE.match(stripped):
                continue

            unquoted, quotes_ok = _strip_quoted_strings(stripped)
            if not quotes_ok:
                errors.append(
                    MermaidValidationIssue(
                        code="UNBALANCED_QUOTES",
                        message="Tanda kutip ganda (\") tidak berpasangan.",
                        line=idx,
                    )
                )
                continue

            if ";" in unquoted:
                if ";" in unquoted[:-1]:
                    errors.append(
                        MermaidValidationIssue(
                            code="UNESCAPED_SEMICOLON",
                            message="Karakter titik koma (';') tidak diizinkan di tengah baris Mermaid.",
                            line=idx,
                        )
                    )
                    continue
                stripped = stripped[:-1].strip()
                unquoted = unquoted[:-1].strip()
                if not stripped:
                    continue

            delim_err = _check_balanced_delimiters(unquoted)
            if delim_err:
                errors.append(
                    MermaidValidationIssue(
                        code="UNBALANCED_DELIMITERS",
                        message=delim_err,
                        line=idx,
                    )
                )
                continue

            if _UNCLOSED_PIPE_RE.search(unquoted):
                errors.append(
                    MermaidValidationIssue(
                        code="UNCLOSED_EDGE_LABEL",
                        message="Label edge dengan delimiter '|' tidak ditutup dengan benar.",
                        line=idx,
                    )
                )
                continue

            # Check if line contains one or more edges
            edge_matches = list(_EDGE_SPLIT_RE.finditer(stripped))
            if edge_matches:
                # Validate edge label content (no empty `||`)
                label_error = False
                for m in edge_matches:
                    for group_name in ("pipe_label", "dotted_pipe", "thick_pipe"):
                        val = m.group(group_name)
                        if val is not None and not val.strip():
                            errors.append(
                                MermaidValidationIssue(
                                    code="EMPTY_EDGE_LABEL",
                                    message="Label cabang edge '|...|' tidak boleh kosong.",
                                    line=idx,
                                )
                            )
                            label_error = True
                if label_error:
                    continue

                # Split line into node segments around edge connectors
                segments: list[str] = []
                last_pos = 0
                for m in edge_matches:
                    segments.append(stripped[last_pos : m.start()].strip())
                    last_pos = m.end()
                segments.append(stripped[last_pos:].strip())

                if any(not seg for seg in segments):
                    errors.append(
                        MermaidValidationIssue(
                            code="MALFORMED_EDGE",
                            message="Edge Mermaid harus memiliki node asal dan node tujuan yang lengkap.",
                            line=idx,
                        )
                    )
                    continue

                parsed_ids: list[str] = []
                seg_ok = True
                for seg in segments:
                    node_id, has_shape, tok_err = _extract_node_token(seg)
                    if tok_err or node_id is None:
                        errors.append(
                            MermaidValidationIssue(
                                code="INVALID_NODE_SYNTAX",
                                message=tok_err or f"Sintaks node tidak valid: '{seg}'.",
                                line=idx,
                            )
                        )
                        seg_ok = False
                        break
                    parsed_ids.append(node_id)
                    referenced_nodes.add(node_id)
                    if has_shape:
                        declared_nodes.add(node_id)

                if seg_ok:
                    edge_count += len(edge_matches)
            else:
                # Standalone node declaration
                if "-->" in unquoted or "-.->" in unquoted or "==>" in unquoted:
                    errors.append(
                        MermaidValidationIssue(
                            code="MALFORMED_EDGE",
                            message="Format panah edge Mermaid tidak valid (periksa spasi dan node asal/tujuan).",
                            line=idx,
                        )
                    )
                    continue

                node_id, has_shape, tok_err = _extract_node_token(stripped)
                if tok_err or node_id is None:
                    errors.append(
                        MermaidValidationIssue(
                            code="INVALID_STATEMENT",
                            message=tok_err or f"Baris sintaks Mermaid tidak dikenali: '{stripped}'.",
                            line=idx,
                        )
                    )
                    continue

                if not _NODE_ID_RE.match(node_id):
                    errors.append(
                        MermaidValidationIssue(
                            code="INVALID_NODE_ID",
                            message=f"ID node '{node_id}' tidak valid.",
                            line=idx,
                        )
                    )
                    continue

                referenced_nodes.add(node_id)
                if has_shape:
                    declared_nodes.add(node_id)

        all_nodes = declared_nodes | referenced_nodes
        if not errors:
            if len(all_nodes) < 2:
                errors.append(
                    MermaidValidationIssue(
                        code="INSUFFICIENT_NODES",
                        message="Flowchart Mermaid harus memiliki minimal 2 node.",
                    )
                )
            if edge_count < 1:
                errors.append(
                    MermaidValidationIssue(
                        code="MISSING_EDGES",
                        message="Flowchart Mermaid harus memiliki minimal 1 edge penghubung.",
                    )
                )

        undeclared = sorted(referenced_nodes - declared_nodes)
        if undeclared:
            warnings.append(
                MermaidValidationIssue(
                    code="UNDECLARED_NODE_SHAPES",
                    severity="warning",
                    message=(
                        "Node berikut dipakai pada edge tanpa deklarasi bentuk eksplisit: "
                        + ", ".join(undeclared)
                    ),
                )
            )

        return MermaidValidationReport(
            valid=len(errors) == 0,
            direction=direction,
            node_count=len(all_nodes),
            edge_count=edge_count,
            errors=errors,
            warnings=warnings,
        )

    def assert_valid(self, code: str) -> MermaidValidationReport:
        """Validate Mermaid code and raise MermaidSyntaxError if invalid."""
        report = self.validate(code)
        if not report.valid:
            primary = report.errors[0]
            raise MermaidSyntaxError(
                primary.message,
                details={
                    "error_count": len(report.errors),
                    "errors": [e.model_dump() for e in report.errors],
                },
            )
        return report
