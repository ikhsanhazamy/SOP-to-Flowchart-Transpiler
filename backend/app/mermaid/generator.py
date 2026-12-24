"""Deterministic Mermaid.js flowchart generator from validated FlowchartIR JSON."""

from __future__ import annotations

import re

from app.mermaid.validator import MermaidSyntaxValidator
from app.parser.graph_validator import FlowchartIRValidator
from app.schemas.flowchart_ir import FlowDirection, FlowNode, FlowchartIR
from app.schemas.mermaid import MermaidValidationReport

_WHITESPACE_RE = re.compile(r"\s+")
_FORBIDDEN_EDGE_CHARS_RE = re.compile(r'[|"\[\]{}<>;`]')
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")

# Mermaid v10+ lexer treats lowercase `end` (and directive keywords) as reserved tokens.
# Using them as bare node IDs triggers `Parse error ... got 'end'` in Mermaid.js.
_MERMAID_RESERVED_NODE_IDS = frozenset(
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


def build_safe_node_id_map(nodes: list[FlowNode]) -> dict[str, str]:
    """Map any Mermaid-reserved node ID (such as lowercase 'end') to a safe unique ID."""
    used: set[str] = {
        n.id for n in nodes if n.id.lower() not in _MERMAID_RESERVED_NODE_IDS
    }
    id_map: dict[str, str] = {}

    for node in nodes:
        raw_id = node.id
        if raw_id.lower() not in _MERMAID_RESERVED_NODE_IDS:
            id_map[raw_id] = raw_id
            continue

        base = "END_NODE" if raw_id.lower() == "end" else f"node_{raw_id}"
        candidate = base
        suffix = 2
        while candidate in used or candidate.lower() in _MERMAID_RESERVED_NODE_IDS:
            candidate = f"{base}_{suffix}"
            suffix += 1
        used.add(candidate)
        id_map[raw_id] = candidate

    return id_map


def sanitize_mermaid_label(text: str, *, max_length: int = 120) -> str:
    """Sanitize a node label so it is guaranteed safe inside double-quoted Mermaid shapes.

    Mermaid v10+ supports parentheses, brackets, colons, and punctuation inside
    double-quoted labels (`N1["..."]`, `N2(["..."])`, `N3{"..."}`), provided
    double quotes, control characters, semicolons, angle brackets, and newlines
    are normalized or escaped.
    """
    cleaned = _CONTROL_CHARS_RE.sub(" ", text or "")
    cleaned = cleaned.replace('"', "'")
    cleaned = cleaned.replace("`", "'")
    cleaned = cleaned.replace(";", ",")
    cleaned = cleaned.replace("<", "‹").replace(">", "›")
    cleaned = cleaned.replace("#", "No.")
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()

    if len(cleaned) > max_length:
        cleaned = cleaned[: max_length - 3].rstrip(" ,;:-") + "..."

    return cleaned or "Langkah"


def sanitize_mermaid_edge_label(text: str, *, max_length: int = 48) -> str:
    """Sanitize an edge condition label for Mermaid `-->|Label|` syntax."""
    cleaned = _CONTROL_CHARS_RE.sub(" ", text or "")
    cleaned = cleaned.replace("-->", "-")
    cleaned = _FORBIDDEN_EDGE_CHARS_RE.sub("", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()

    if len(cleaned) > max_length:
        cleaned = cleaned[: max_length - 3].rstrip(" ,;:-") + "..."

    return cleaned or "Ya"


def format_mermaid_node(node: FlowNode, *, node_id: str | None = None) -> str:
    """Render a single FlowNode into its standard Mermaid shape declaration."""
    safe_id = node_id or node.id
    safe_label = sanitize_mermaid_label(node.label)
    if node.type in ("start", "end"):
        return f'    {safe_id}(["{safe_label}"])'
    if node.type == "decision":
        return f'    {safe_id}{{"{safe_label}"}}'
    return f'    {safe_id}["{safe_label}"]'


class MermaidGenerator:
    """Converts a validated FlowchartIR JSON object into clean Mermaid.js flowchart code."""

    def __init__(
        self,
        *,
        graph_validator: FlowchartIRValidator | None = None,
        syntax_validator: MermaidSyntaxValidator | None = None,
    ) -> None:
        self.graph_validator = graph_validator or FlowchartIRValidator()
        self.syntax_validator = syntax_validator or MermaidSyntaxValidator()

    def generate(
        self,
        ir: FlowchartIR,
        *,
        direction: FlowDirection | None = None,
        validate_graph: bool = True,
        validate_syntax: bool = True,
    ) -> tuple[str, MermaidValidationReport]:
        """Generate and validate Mermaid flowchart syntax from a FlowchartIR.

        Returns:
            (mermaid_code, mermaid_validation_report)
        """
        if validate_graph:
            self.graph_validator.assert_valid(ir)

        resolved_direction: FlowDirection = direction or ir.metadata.direction
        id_map = build_safe_node_id_map(ir.nodes)
        lines: list[str] = [f"flowchart {resolved_direction}"]

        # Emit all node declarations deterministically
        for node in ir.nodes:
            lines.append(format_mermaid_node(node, node_id=id_map[node.id]))

        # Emit all directed edges
        for edge in ir.edges:
            src = id_map.get(edge.source, edge.source)
            tgt = id_map.get(edge.target, edge.target)
            if edge.condition:
                safe_cond = sanitize_mermaid_edge_label(edge.condition)
                lines.append(f"    {src} -->|{safe_cond}| {tgt}")
            else:
                lines.append(f"    {src} --> {tgt}")

        code = "\n".join(lines)

        if validate_syntax:
            syntax_report = self.syntax_validator.assert_valid(code)
        else:
            syntax_report = self.syntax_validator.validate(code)

        return code, syntax_report
