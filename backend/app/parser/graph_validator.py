"""Structural graph reliability validator for FlowchartIR."""

from __future__ import annotations

from collections import defaultdict, deque

from app.core.exceptions import GraphValidationError
from app.schemas.flowchart_ir import (
    FlowNode,
    FlowchartIR,
    GraphValidationReport,
    ValidationIssue,
)


class FlowchartIRValidator:
    """Enforces flowchart reliability invariants on a FlowchartIR graph.

    Invariants checked:
    1. Unique node IDs and valid edge source/target references.
    2. Exactly one 'start' node (in-degree == 0, out-degree >= 1).
    3. At least one 'end' node (in-degree >= 1, out-degree == 0).
    4. Every 'decision' node has >= 2 outgoing edges with non-empty distinct labels.
    5. Every 'process' node has >= 1 incoming edge and >= 1 outgoing edge.
    6. Every node is reachable from 'start' (no orphan nodes).
    7. Every non-'end' node has a directed path to at least one 'end' node
       (no dead-ends or inescapable cycles).
    """

    def validate(self, ir: FlowchartIR) -> GraphValidationReport:
        errors: list[ValidationIssue] = []
        warnings: list[ValidationIssue] = []

        # 1. Node uniqueness check
        node_map: dict[str, FlowNode] = {}
        for node in ir.nodes:
            if node.id in node_map:
                errors.append(
                    ValidationIssue(
                        code="DUPLICATE_NODE_ID",
                        message=f"ID node duplikat terdeteksi: '{node.id}'.",
                        node_id=node.id,
                    )
                )
            else:
                node_map[node.id] = node

        # Build adjacency lists and validate edge references
        outgoing: dict[str, list] = defaultdict(list)
        incoming: dict[str, list] = defaultdict(list)

        for edge in ir.edges:
            if edge.source not in node_map:
                errors.append(
                    ValidationIssue(
                        code="INVALID_EDGE_REFERENCE",
                        message=f"Edge merujuk ke node asal yang tidak ada: '{edge.source}'.",
                        node_id=edge.source,
                    )
                )
                continue
            if edge.target not in node_map:
                errors.append(
                    ValidationIssue(
                        code="INVALID_EDGE_REFERENCE",
                        message=f"Edge merujuk ke node tujuan yang tidak ada: '{edge.target}'.",
                        node_id=edge.target,
                    )
                )
                continue

            if edge.source == edge.target:
                errors.append(
                    ValidationIssue(
                        code="INVALID_SELF_LOOP",
                        message=f"Node '{edge.source}' tidak boleh terhubung langsung ke dirinya sendiri.",
                        node_id=edge.source,
                    )
                )

            outgoing[edge.source].append(edge)
            incoming[edge.target].append(edge)

        # 2. Start & End node cardinality checks
        start_nodes = [n for n in node_map.values() if n.type == "start"]
        end_nodes = [n for n in node_map.values() if n.type == "end"]

        if len(start_nodes) == 0:
            errors.append(
                ValidationIssue(
                    code="MISSING_START_NODE",
                    message="Flowchart wajib memiliki tepat satu node 'start'.",
                )
            )
        elif len(start_nodes) > 1:
            errors.append(
                ValidationIssue(
                    code="MULTIPLE_START_NODES",
                    message=f"Flowchart hanya boleh memiliki satu node 'start', ditemukan {len(start_nodes)}.",
                    node_id=start_nodes[1].id,
                )
            )

        if len(end_nodes) == 0:
            errors.append(
                ValidationIssue(
                    code="MISSING_END_NODE",
                    message="Flowchart wajib memiliki minimal satu node 'end'.",
                )
            )

        # 3. Per-node degree and branch label checks
        for node in node_map.values():
            in_edges = incoming[node.id]
            out_edges = outgoing[node.id]

            if node.type == "start":
                if len(in_edges) > 0:
                    errors.append(
                        ValidationIssue(
                            code="START_HAS_INCOMING_EDGE",
                            message=f"Node start '{node.id}' tidak boleh memiliki edge masuk.",
                            node_id=node.id,
                        )
                    )
                if len(out_edges) == 0:
                    errors.append(
                        ValidationIssue(
                            code="START_HAS_NO_OUTGOING_EDGE",
                            message=f"Node start '{node.id}' harus terhubung ke minimal satu langkah berikutnya.",
                            node_id=node.id,
                        )
                    )

            elif node.type == "end":
                if len(in_edges) == 0:
                    errors.append(
                        ValidationIssue(
                            code="END_HAS_NO_INCOMING_EDGE",
                            message=f"Node end '{node.id}' harus memiliki minimal satu edge masuk.",
                            node_id=node.id,
                        )
                    )
                if len(out_edges) > 0:
                    errors.append(
                        ValidationIssue(
                            code="END_HAS_OUTGOING_EDGE",
                            message=f"Node end '{node.id}' tidak boleh memiliki edge keluar.",
                            node_id=node.id,
                        )
                    )

            elif node.type == "process":
                if len(in_edges) == 0:
                    errors.append(
                        ValidationIssue(
                            code="UNREACHABLE_NODE",
                            message=f"Node proses '{node.id}' tidak memiliki edge masuk.",
                            node_id=node.id,
                        )
                    )
                if len(out_edges) == 0:
                    errors.append(
                        ValidationIssue(
                            code="DANGLING_PROCESS_NODE",
                            message=f"Node proses '{node.id}' ({node.label}) tidak memiliki tujuan akhir/kelanjutan.",
                            node_id=node.id,
                        )
                    )

            elif node.type == "decision":
                if len(in_edges) == 0:
                    errors.append(
                        ValidationIssue(
                            code="UNREACHABLE_NODE",
                            message=f"Node keputusan '{node.id}' tidak memiliki edge masuk.",
                            node_id=node.id,
                        )
                    )
                if len(out_edges) < 2:
                    errors.append(
                        ValidationIssue(
                            code="INCOMPLETE_DECISION_BRANCH",
                            message=(
                                f"Node keputusan '{node.id}' ({node.label}) harus memiliki "
                                f"minimal 2 cabang keluar, ditemukan {len(out_edges)}."
                            ),
                            node_id=node.id,
                        )
                    )

                seen_labels: set[str] = set()
                for edge in out_edges:
                    if not edge.condition:
                        errors.append(
                            ValidationIssue(
                                code="MISSING_BRANCH_LABEL",
                                message=(
                                    f"Cabang keluar dari node keputusan '{node.id}' menuju "
                                    f"'{edge.target}' wajib memiliki label kondisi."
                                ),
                                node_id=node.id,
                            )
                        )
                    else:
                        norm = edge.condition.lower()
                        if norm in seen_labels:
                            errors.append(
                                ValidationIssue(
                                    code="DUPLICATE_BRANCH_LABEL",
                                    message=(
                                        f"Node keputusan '{node.id}' memiliki label cabang duplikat: "
                                        f"'{edge.condition}'."
                                    ),
                                    node_id=node.id,
                                )
                            )
                        seen_labels.add(norm)

        # 4. Forward reachability from start
        if len(start_nodes) == 1:
            start_id = start_nodes[0].id
            reachable: set[str] = {start_id}
            queue: deque[str] = deque([start_id])
            while queue:
                curr = queue.popleft()
                for edge in outgoing[curr]:
                    if edge.target not in reachable:
                        reachable.add(edge.target)
                        queue.append(edge.target)

            for node in node_map.values():
                if node.id not in reachable:
                    errors.append(
                        ValidationIssue(
                            code="UNREACHABLE_NODE",
                            message=f"Node '{node.id}' ({node.label}) tidak dapat dijangkau dari Start.",
                            node_id=node.id,
                        )
                    )

        # 5. Reverse reachability to at least one end node (catches dead-ends & inescapable loops)
        if len(end_nodes) >= 1:
            can_reach_end: set[str] = {n.id for n in end_nodes}
            rev_queue: deque[str] = deque(can_reach_end)
            while rev_queue:
                curr = rev_queue.popleft()
                for edge in incoming[curr]:
                    if edge.source not in can_reach_end:
                        can_reach_end.add(edge.source)
                        rev_queue.append(edge.source)

            for node in node_map.values():
                if node.id not in can_reach_end:
                    errors.append(
                        ValidationIssue(
                            code="DANGLING_PROCESS_NODE",
                            message=(
                                f"Node '{node.id}' ({node.label}) tidak memiliki jalur menuju "
                                "node End (dead-end atau loop tanpa jalan keluar)."
                            ),
                            node_id=node.id,
                        )
                    )

        # Deduplicate identical (code, node_id, message) issues
        deduped_errors = list(
            {(e.code, e.node_id, e.message): e for e in errors}.values()
        )

        return GraphValidationReport(
            valid=len(deduped_errors) == 0,
            errors=deduped_errors,
            warnings=warnings,
        )

    def assert_valid(self, ir: FlowchartIR) -> GraphValidationReport:
        """Validate IR and raise GraphValidationError if any invariant is violated."""
        report = self.validate(ir)
        if not report.valid:
            primary = report.errors[0]
            raise GraphValidationError(
                primary.message,
                error_code=primary.code,
                details={
                    "error_count": len(report.errors),
                    "errors": [e.model_dump() for e in report.errors],
                },
            )
        return report
