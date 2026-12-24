"""Deterministic Logical Parser converting classified SOP sentences into FlowchartIR."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.core.exceptions import InvalidSOPInputError
from app.parser.graph_validator import FlowchartIRValidator
from app.parser.rules import (
    are_complementary_conditions,
    derive_question_from_check,
    format_decision_question,
    is_pure_terminal_action,
    parse_classified_sentence,
)
from app.schemas.flowchart_ir import (
    FlowDirection,
    FlowEdge,
    FlowNode,
    FlowchartIR,
    FlowchartMetadata,
    InfoNote,
    LogicalParseResult,
    ParsedClause,
    ValidationIssue,
)
from app.schemas.nlp import SentenceClassification


@dataclass
class _BranchSpec:
    label: str
    clause: ParsedClause


@dataclass
class _DecisionGroup:
    question: str
    branches: list[_BranchSpec] = field(default_factory=list)
    source_sentence_ids: list[int] = field(default_factory=list)


class SOPLogicalParser:
    """Converts 3-class NLP sentence classifications into structured SOP logic and Draft FlowchartIR.

    Handles:
    - Sequential process ordering (`Tindakan`).
    - Informational metadata extraction (`Informasi` -> `info_notes`).
    - Paired dual-branch decisions (`Ya` / `Tidak`) and single-branch conditionals
      with implicit continuation + diagnostic warning.
    - Check-followed-by-branch patterns (`Periksa X. Jika tidak, ... Jika ya, ...`).
    - Loop-back references (`periksa kembali`, `ulangi`, `inspeksi ulang`, etc.).
    - Explicit process termination (`proses selesai`, `akhiri proses`, `hentikan proses`).
    """

    def __init__(self, validator: FlowchartIRValidator | None = None) -> None:
        self.validator = validator or FlowchartIRValidator()

    def parse(
        self,
        classified_sentences: list[SentenceClassification],
        *,
        title: str = "Flowchart SOP",
        direction: FlowDirection = "TD",
        nlp_model: str | None = None,
    ) -> LogicalParseResult:
        """Run full logical parsing and produce a validated Draft FlowchartIR."""
        if not classified_sentences:
            raise InvalidSOPInputError(
                "Daftar kalimat terklasifikasi tidak boleh kosong."
            )

        clauses = [parse_classified_sentence(item) for item in classified_sentences]

        info_notes: list[InfoNote] = []
        procedural_clauses: list[ParsedClause] = []

        for clause in clauses:
            if clause.step_type == "information":
                info_notes.append(
                    InfoNote(
                        sentence_id=clause.sentence_id,
                        text=clause.raw_text,
                    )
                )
            else:
                procedural_clauses.append(clause)

        # Edge case: If every sentence was classified as Informasi, synthesize a fallback process node
        warnings: list[ValidationIssue] = []
        if not procedural_clauses:
            warnings.append(
                ValidationIssue(
                    code="NO_PROCEDURAL_STEPS_DETECTED",
                    severity="warning",
                    message=(
                        "Seluruh kalimat diklasifikasikan sebagai Informasi. "
                        "Menyusun langkah ringkas dari teks SOP agar diagram tetap valid."
                    ),
                )
            )
            for item in classified_sentences:
                procedural_clauses.append(
                    ParsedClause(
                        sentence_id=item.sentence_id,
                        raw_text=item.raw_text,
                        nlp_label=item.label,
                        step_type="action",
                        action_text=item.raw_text.rstrip("."),
                    )
                )

        # Group consecutive clauses into ordered blocks: either a ParsedClause (action/check)
        # or a _DecisionGroup (one or two paired conditional branches)
        blocks = self._group_into_blocks(procedural_clauses)

        # Build nodes and edges for the Draft FlowchartIR
        nodes, edges, build_warnings = self._build_graph(blocks)
        warnings.extend(build_warnings)

        draft_ir = FlowchartIR(
            metadata=FlowchartMetadata(
                title=title.strip() if title and title.strip() else "Flowchart SOP",
                direction=direction,
                nlp_model=nlp_model,
                llm_model=None,
                generation_mode="logical_parser",
            ),
            nodes=nodes,
            edges=edges,
            info_notes=info_notes,
        )

        validation = self.validator.validate(draft_ir)
        validation.warnings.extend(warnings)

        return LogicalParseResult(
            clauses=clauses,
            draft_ir=draft_ir,
            validation=validation,
        )

    def _group_into_blocks(
        self, procedural_clauses: list[ParsedClause]
    ) -> list[ParsedClause | _DecisionGroup]:
        blocks: list[ParsedClause | _DecisionGroup] = []
        last_check_clause: ParsedClause | None = None
        i = 0
        n = len(procedural_clauses)

        while i < n:
            curr = procedural_clauses[i]
            if curr.step_type in ("action", "check"):
                blocks.append(curr)
                if curr.step_type == "check":
                    last_check_clause = curr
                i += 1
                continue

            # curr is a conditional_branch -> check if next clause is its complementary branch
            if i + 1 < n and are_complementary_conditions(curr, procedural_clauses[i + 1]):
                nxt = procedural_clauses[i + 1]
                question = self._choose_decision_question(
                    curr, nxt, last_check_clause
                )

                # Assign clean distinct Ya / Tidak branch labels aligned with the question
                first_lbl, second_lbl = self._align_branch_labels(
                    question, curr, nxt, last_check_clause
                )

                group = _DecisionGroup(
                    question=question,
                    branches=[
                        _BranchSpec(label=first_lbl, clause=curr),
                        _BranchSpec(label=second_lbl, clause=nxt),
                    ],
                    source_sentence_ids=[curr.sentence_id, nxt.sentence_id],
                )
                blocks.append(group)
                i += 2
            else:
                # Single-branch conditional
                if curr.is_short_polarity and last_check_clause is not None:
                    question = derive_question_from_check(last_check_clause.raw_text)
                    branch_lbl = "Tidak" if curr.is_negated_condition else "Ya"
                else:
                    question = format_decision_question(
                        curr.condition_text or curr.raw_text
                    )
                    # Question directly asks the stated condition -> matching branch is "Ya"
                    branch_lbl = "Ya"

                group = _DecisionGroup(
                    question=question,
                    branches=[_BranchSpec(label=branch_lbl, clause=curr)],
                    source_sentence_ids=[curr.sentence_id],
                )
                blocks.append(group)
                i += 1

        return blocks

    @staticmethod
    def _choose_decision_question(
        first: ParsedClause,
        second: ParsedClause,
        last_check: ParsedClause | None,
    ) -> str:
        """Select the clearest positive Indonesian question for a paired Decision node."""
        if (first.is_short_polarity or second.is_short_polarity) and last_check is not None:
            return derive_question_from_check(last_check.raw_text)

        # Prefer the non-negated branch's condition text as the canonical positive question
        if not first.is_negated_condition and first.condition_text:
            return format_decision_question(first.condition_text)
        if not second.is_negated_condition and second.condition_text:
            return format_decision_question(second.condition_text)

        return format_decision_question(first.condition_text or first.raw_text)

    @staticmethod
    def _align_branch_labels(
        question: str,
        first: ParsedClause,
        second: ParsedClause,
        last_check: ParsedClause | None,
    ) -> tuple[str, str]:
        """Determine consistent ('Ya', 'Tidak') labels matching the chosen question."""
        if first.is_negated_condition != second.is_negated_condition:
            if first.is_negated_condition:
                return "Tidak", "Ya"
            return "Ya", "Tidak"

        # Fallback if both look similar polarity
        if last_check is not None and first.is_short_polarity:
            return ("Tidak", "Ya") if first.is_negated_condition else ("Ya", "Tidak")
        return "Ya", "Tidak"

    def _build_graph(
        self, blocks: list[ParsedClause | _DecisionGroup]
    ) -> tuple[list[FlowNode], list[FlowEdge], list[ValidationIssue]]:
        nodes: list[FlowNode] = [
            FlowNode(id="start", type="start", label="Mulai")
        ]
        edges: list[FlowEdge] = []
        warnings: list[ValidationIssue] = []

        # Each open frontier item is (source_node_id, optional_condition_label)
        open_frontiers: list[tuple[str, str | None]] = [("start", None)]

        step_counter = 0
        dec_counter = 0
        last_check_node_id: str | None = None
        last_process_node_id: str | None = None

        def add_edge_unique(
            source: str, target: str, condition: str | None = None
        ) -> None:
            for existing in edges:
                if (
                    existing.source == source
                    and existing.target == target
                    and existing.condition == condition
                ):
                    return
            edges.append(FlowEdge(source=source, target=target, condition=condition))

        def connect_frontiers_to(target_id: str) -> None:
            for src_id, cond in open_frontiers:
                if src_id != target_id:
                    add_edge_unique(src_id, target_id, cond)

        for idx, block in enumerate(blocks):
            has_next_block = idx + 1 < len(blocks)

            if isinstance(block, ParsedClause):
                # Pure terminal statement ("Akhiri proses.") directly closes open frontiers to End
                if is_pure_terminal_action(block.action_text):
                    continue

                step_counter += 1
                node_id = f"step_{step_counter}"
                node = FlowNode(
                    id=node_id,
                    type="process",
                    label=block.action_text or block.raw_text,
                    source_sentence_ids=[block.sentence_id],
                    nlp_label=block.nlp_label,
                )
                nodes.append(node)
                connect_frontiers_to(node_id)

                if block.step_type == "check":
                    last_check_node_id = node_id
                last_process_node_id = node_id

                if block.terminates_process and not has_next_block:
                    open_frontiers = [(node_id, None)]
                else:
                    open_frontiers = [(node_id, None)]
                continue

            # _DecisionGroup
            dec_counter += 1
            dec_id = f"dec_{dec_counter}"
            dec_node = FlowNode(
                id=dec_id,
                type="decision",
                label=block.question,
                source_sentence_ids=block.source_sentence_ids,
                nlp_label="Kondisi",
            )
            nodes.append(dec_node)
            connect_frontiers_to(dec_id)

            next_frontiers: list[tuple[str, str | None]] = []
            terminal_edges: list[tuple[str, str | None]] = []

            for branch in block.branches:
                clause = branch.clause
                action_label = clause.action_text

                # Case A: Consequent purely ends the process (e.g., "Jika sesuai, proses selesai.")
                if is_pure_terminal_action(action_label):
                    terminal_edges.append((dec_id, branch.label))
                    continue

                # Case B: Consequent has an action step
                if action_label:
                    step_counter += 1
                    b_node_id = f"step_{step_counter}"
                    b_node = FlowNode(
                        id=b_node_id,
                        type="process",
                        label=action_label[0].upper() + action_label[1:],
                        source_sentence_ids=[clause.sentence_id],
                        nlp_label=clause.nlp_label,
                    )
                    nodes.append(b_node)
                    add_edge_unique(dec_id, b_node_id, branch.label)

                    if clause.loops_back:
                        loop_target = last_check_node_id or last_process_node_id or dec_id
                        add_edge_unique(b_node_id, loop_target, None)
                    elif clause.terminates_process:
                        terminal_edges.append((b_node_id, None))
                    else:
                        next_frontiers.append((b_node_id, None))
                else:
                    # Condition without explicit action text: forward directly
                    next_frontiers.append((dec_id, branch.label))

            # If decision only had 1 explicit branch in SOP text, add implicit complement edge
            if len(block.branches) == 1:
                only_lbl = block.branches[0].label
                complement_lbl = "Tidak" if only_lbl == "Ya" else "Ya"
                next_frontiers.append((dec_id, complement_lbl))
                warnings.append(
                    ValidationIssue(
                        code="IMPLICIT_COMPLEMENT_BRANCH",
                        severity="warning",
                        message=(
                            f"Kondisi pada '{dec_id}' ({block.question}) hanya memiliki 1 cabang eksplisit "
                            f"('{only_lbl}'). Cabang pelengkap '{complement_lbl}' ditambahkan otomatis."
                        ),
                        node_id=dec_id,
                    )
                )

            # Attach any explicit terminal branches directly to 'end' (end node appended below)
            for src_id, cond in terminal_edges:
                add_edge_unique(src_id, "end", cond)

            # If all branches looped back or terminated, prevent orphan following blocks
            if not next_frontiers and has_next_block:
                # Forward the non-looping branch or fallback edge if next blocks remain
                next_frontiers.append((dec_id, "Lanjut"))

            open_frontiers = next_frontiers

        # Append canonical End node and connect all remaining open frontiers
        end_node = FlowNode(id="end", type="end", label="Selesai")
        nodes.append(end_node)

        for src_id, cond in open_frontiers:
            if src_id != "end":
                add_edge_unique(src_id, "end", cond)

        return nodes, edges, warnings
