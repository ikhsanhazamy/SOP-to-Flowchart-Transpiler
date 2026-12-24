"""Reproducible end-to-end benchmark evaluation on the 25-SOP gold Mermaid dataset.

Usage:
    python backend/scripts/evaluate_pipeline.py
"""

from __future__ import annotations

import csv
import json
import re
import statistics
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.llm.ollama_client import OllamaClient
from app.llm.structurer import LLMSOPStructurer
from app.mermaid.generator import MermaidGenerator
from app.mermaid.validator import MermaidSyntaxValidator
from app.nlp.registry import NLPModelRegistry
from app.parser.graph_validator import FlowchartIRValidator
from app.parser.logical_parser import SOPLogicalParser
from app.schemas.mermaid import TranspileRequest
from app.services.nlp_service import NLPClassificationService
from app.services.transpiler_service import TranspilerService


def _count_reference_stats(mermaid_code: str) -> dict[str, int | bool]:
    decisions = len(re.findall(r"\{[^}]+\}", mermaid_code))
    edges = len(re.findall(r"-->", mermaid_code))
    # Detect back-edge loops in reference (target ID alphabetically earlier than source ID)
    has_loop = False
    for m in re.finditer(r"([A-Z])\s*-->(?:\|[^|]*\|)?\s*([A-Z])\b", mermaid_code):
        if m.group(2) < m.group(1):
            has_loop = True
            break
    return {
        "ref_decisions": decisions,
        "ref_edges": edges,
        "ref_has_loop": has_loop,
    }


def _ir_has_loop(edges: list[dict], node_order: list[str]) -> bool:
    idx_map = {nid: idx for idx, nid in enumerate(node_order)}
    for e in edges:
        src = idx_map.get(e["source"], -1)
        tgt = idx_map.get(e["target"], -1)
        if src >= 0 and tgt >= 0 and tgt <= src:
            return True
    return False


def main() -> None:
    settings = get_settings()
    dataset_path = PROJECT_ROOT / "research" / "datasets" / "sop_dataset_mermaid.csv"
    mt5_eval_path = PROJECT_ROOT / "research" / "evaluation" / "mt5_evaluasi_sop.csv"
    output_path = PROJECT_ROOT / "research" / "evaluation" / "pipeline_benchmark_metrics.json"

    registry = NLPModelRegistry(settings)
    nlp_service = NLPClassificationService(settings, registry)
    logical_parser = SOPLogicalParser()
    graph_validator = FlowchartIRValidator()
    mermaid_validator = MermaidSyntaxValidator()
    mermaid_generator = MermaidGenerator(
        graph_validator=graph_validator,
        syntax_validator=mermaid_validator,
    )
    ollama_client = OllamaClient(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        timeout_seconds=settings.ollama_timeout_seconds,
    )
    llm_structurer = LLMSOPStructurer(ollama_client, validator=graph_validator)
    service = TranspilerService(
        nlp_service=nlp_service,
        logical_parser=logical_parser,
        llm_structurer=llm_structurer,
        graph_validator=graph_validator,
        mermaid_generator=mermaid_generator,
        mermaid_validator=mermaid_validator,
    )

    with dataset_path.open("r", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    per_sample: list[dict] = []
    valid_graphs = 0
    valid_mermaids = 0
    decision_matches = 0
    loop_ref_total = 0
    loop_detected_matches = 0
    nlp_latencies: list[float] = []
    total_latencies: list[float] = []
    label_totals = {"Tindakan": 0, "Kondisi": 0, "Informasi": 0}

    for idx, row in enumerate(rows, start=1):
        sop_text = row["input"].strip()
        ref_mermaid = row["output"].strip()
        ref_stats = _count_reference_stats(ref_mermaid)

        res = service.transpile(
            TranspileRequest(
                text=sop_text,
                title=f"Benchmark SOP #{idx}",
                direction="TD",
                use_llm=False,
            )
        )

        if res.graph_validation.valid:
            valid_graphs += 1
        if res.mermaid_validation.valid:
            valid_mermaids += 1

        pred_decisions = sum(1 for n in res.flowchart_ir.nodes if n.type == "decision")
        if (pred_decisions > 0) == (ref_stats["ref_decisions"] > 0):
            decision_matches += 1

        node_ids = [n.id for n in res.flowchart_ir.nodes]
        pred_has_loop = _ir_has_loop(
            [e.model_dump() for e in res.flowchart_ir.edges], node_ids
        )
        if ref_stats["ref_has_loop"]:
            loop_ref_total += 1
            if pred_has_loop:
                loop_detected_matches += 1

        for s in res.sentences:
            label_totals[s.label] = label_totals.get(s.label, 0) + 1

        nlp_latencies.append(res.timings_ms["nlp_ms"])
        total_latencies.append(res.timings_ms["total_ms"])

        per_sample.append(
            {
                "id": idx,
                "sentence_count": len(res.sentences),
                "pred_nodes": len(res.flowchart_ir.nodes),
                "pred_edges": len(res.flowchart_ir.edges),
                "pred_decisions": pred_decisions,
                "ref_decisions": ref_stats["ref_decisions"],
                "pred_has_loop": pred_has_loop,
                "ref_has_loop": ref_stats["ref_has_loop"],
                "graph_valid": res.graph_validation.valid,
                "mermaid_valid": res.mermaid_validation.valid,
                "total_ms": res.timings_ms["total_ms"],
            }
        )

    # Read mT5 baseline evaluation for direct scientific comparison
    mt5_summary = None
    if mt5_eval_path.exists():
        with mt5_eval_path.open("r", encoding="utf-8") as f:
            mt5_rows = list(csv.DictReader(f))
        mt5_valid = sum(
            1 for r in mt5_rows if str(r.get("valid_mermaid", "")).lower() == "true"
        )
        mt5_exact = sum(
            1 for r in mt5_rows if str(r.get("exact_match", "")).lower() == "true"
        )
        mt5_summary = {
            "samples": len(mt5_rows),
            "valid_mermaid_count": mt5_valid,
            "valid_mermaid_rate": round(mt5_valid / max(1, len(mt5_rows)), 4),
            "exact_match_rate": round(mt5_exact / max(1, len(mt5_rows)), 4),
        }

    total = len(rows)
    summary = {
        "benchmark_dataset": str(dataset_path.relative_to(PROJECT_ROOT)),
        "total_sops": total,
        "nlp_model": registry.get_classifier().model_name,
        "pipeline_mode": "logical_parser (NLP + Logical Parser + Graph Validator + Mermaid Generator)",
        "graph_validity_count": valid_graphs,
        "graph_validity_rate": round(valid_graphs / max(1, total), 4),
        "mermaid_syntax_validity_count": valid_mermaids,
        "mermaid_syntax_validity_rate": round(valid_mermaids / max(1, total), 4),
        "decision_presence_agreement_rate": round(decision_matches / max(1, total), 4),
        "loop_recall_on_cyclic_sops": {
            "detected": loop_detected_matches,
            "reference_cyclic_sops": loop_ref_total,
            "recall": round(loop_detected_matches / max(1, loop_ref_total), 4),
        },
        "predicted_sentence_labels": label_totals,
        "latency_ms": {
            "nlp_mean": round(statistics.mean(nlp_latencies), 2),
            "total_mean": round(statistics.mean(total_latencies), 2),
            "total_median": round(statistics.median(total_latencies), 2),
            "total_max": round(max(total_latencies), 2),
        },
        "mt5_small_legacy_baseline": mt5_summary,
        "samples": per_sample,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=== BENCHMARK PIPELINE SOP-TO-FLOWCHART TRANSPILER ===")
    print(f"Dataset              : {total} SOP Indonesia (sop_dataset_mermaid.csv)")
    print(f"NLP Model            : {summary['nlp_model']}")
    print(f"Graph Validity       : {valid_graphs}/{total} ({summary['graph_validity_rate']*100:.1f}%)")
    print(f"Mermaid Syntax Valid : {valid_mermaids}/{total} ({summary['mermaid_syntax_validity_rate']*100:.1f}%)")
    print(f"Decision Detection   : {decision_matches}/{total} ({summary['decision_presence_agreement_rate']*100:.1f}%)")
    print(f"Loop Recall          : {loop_detected_matches}/{loop_ref_total} ({summary['loop_recall_on_cyclic_sops']['recall']*100:.1f}%)")
    print(f"Mean Total Latency   : {summary['latency_ms']['total_mean']} ms (median {summary['latency_ms']['total_median']} ms)")
    if mt5_summary:
        print(f"Baseline mT5-small   : {mt5_summary['valid_mermaid_count']}/{mt5_summary['samples']} valid Mermaid ({mt5_summary['valid_mermaid_rate']*100:.1f}%)")
    print(f"Saved report to      : {output_path}")


if __name__ == "__main__":
    main()
