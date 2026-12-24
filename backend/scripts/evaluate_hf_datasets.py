"""Cross-dataset generalization evaluation on genuine, unmodified Hugging Face datasets.

Evaluates the NLP Agent end-to-end (NLP -> Logical Parser -> Graph Validator ->
Mermaid Generator -> Mermaid Syntax Validator) on unseen real-world data:
1. ghaniashafiqa/Dataset_Prosedur_Akademik (178 real Indonesian academic SOPs)
2. ColosseumofRome/wiki_lingua [indonesian] (300 real id.wikihow.com procedural guides)
3. RonnieAllen/mermaid-flowchart-dataset (196 real Mermaid.js flowchart diagrams)

Usage:
    python backend/scripts/evaluate_hf_datasets.py
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.exceptions import TranspilerError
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


def _evaluate_text_corpus(
    service: TranspilerService,
    texts: list[tuple[str, str]],
) -> dict[str, Any]:
    total = len(texts)
    evaluated = 0
    skipped = 0
    graph_valid = 0
    mermaid_valid = 0
    with_decisions = 0
    total_sentences = 0
    total_nodes = 0
    total_edges = 0
    label_counts = {"Tindakan": 0, "Kondisi": 0, "Informasi": 0}
    latencies: list[float] = []
    errors: list[dict[str, str]] = []

    for title, text in texts:
        cleaned = (text or "").strip()
        if len(cleaned) < 10:
            skipped += 1
            continue
        evaluated += 1
        try:
            res = service.transpile(
                TranspileRequest(
                    text=cleaned,
                    title=title[:80] or "SOP HF",
                    direction="TD",
                    use_llm=False,
                )
            )
            if res.graph_validation.valid:
                graph_valid += 1
            if res.mermaid_validation.valid:
                mermaid_valid += 1
            if any(n.type == "decision" for n in res.flowchart_ir.nodes):
                with_decisions += 1
            total_sentences += len(res.sentences)
            total_nodes += len(res.flowchart_ir.nodes)
            total_edges += len(res.flowchart_ir.edges)
            for s in res.sentences:
                label_counts[s.label] = label_counts.get(s.label, 0) + 1
            latencies.append(res.timings_ms["total_ms"])
        except TranspilerError as exc:
            errors.append({"title": title[:60], "code": exc.error_code, "message": exc.message})

    return {
        "total_records": total,
        "evaluated_records": evaluated,
        "skipped_short_records": skipped,
        "graph_valid_count": graph_valid,
        "graph_valid_rate": round(graph_valid / max(1, evaluated), 4),
        "mermaid_valid_count": mermaid_valid,
        "mermaid_valid_rate": round(mermaid_valid / max(1, evaluated), 4),
        "records_with_decision_nodes": with_decisions,
        "total_sentences_classified": total_sentences,
        "label_distribution": label_counts,
        "avg_nodes_per_flowchart": round(total_nodes / max(1, graph_valid), 2),
        "avg_edges_per_flowchart": round(total_edges / max(1, graph_valid), 2),
        "latency_ms": {
            "mean": round(statistics.mean(latencies), 2) if latencies else 0.0,
            "median": round(statistics.median(latencies), 2) if latencies else 0.0,
            "max": round(max(latencies), 2) if latencies else 0.0,
        },
        "error_count": len(errors),
        "sample_errors": errors[:5],
    }


def main() -> None:
    settings = get_settings()
    external_dir = PROJECT_ROOT / "data" / "external"
    output_path = PROJECT_ROOT / "research" / "evaluation" / "hf_external_benchmark_metrics.json"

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

    # 1. ghaniashafiqa/Dataset_Prosedur_Akademik (178 Indonesian academic SOPs)
    prosedur_path = external_dir / "hf_prosedur_akademik_id.json"
    prosedur_data = json.loads(prosedur_path.read_text(encoding="utf-8"))
    prosedur_texts = [
        (str(r.get("Question", "")).strip(), str(r.get("Answer", "")).strip())
        for r in prosedur_data
    ]
    print(f"[1/3] Mengevaluasi {len(prosedur_texts)} SOP asli dari ghaniashafiqa/Dataset_Prosedur_Akademik...")
    prosedur_metrics = _evaluate_text_corpus(service, prosedur_texts)

    # 2. ColosseumofRome/wiki_lingua [indonesian] (300 real Indonesian WikiHow procedural guides)
    wiki_path = external_dir / "hf_wikilingua_id_300.json"
    wiki_data = json.loads(wiki_path.read_text(encoding="utf-8"))
    wiki_texts: list[tuple[str, str]] = []
    for item in wiki_data:
        article = item.get("article", {})
        sections = article.get("section_name") or []
        summaries = article.get("summary") or []
        title = sections[0] if sections else item.get("url", "WikiHow ID").rsplit("/", 1)[-1].replace("-", " ")
        # Use genuine procedural summary steps (first section) verbatim
        proc_text = summaries[0] if summaries else ""
        wiki_texts.append((str(title), str(proc_text)))

    print(f"[2/3] Mengevaluasi {len(wiki_texts)} panduan prosedural asli dari ColosseumofRome/wiki_lingua (indonesian)...")
    wiki_metrics = _evaluate_text_corpus(service, wiki_texts)

    # 3. RonnieAllen/mermaid-flowchart-dataset (196 external Mermaid flowcharts)
    mermaid_path = external_dir / "hf_mermaid_flowchart_dataset.jsonl"
    mermaid_rows = [
        json.loads(line)
        for line in mermaid_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    print(f"[3/3] Memverifikasi {len(mermaid_rows)} diagram Mermaid asli dari RonnieAllen/mermaid-flowchart-dataset...")
    m_valid = 0
    m_nodes: list[int] = []
    m_edges: list[int] = []
    for row in mermaid_rows:
        code = str(row.get("mermaid", ""))
        rep = mermaid_validator.validate(code)
        if rep.valid:
            m_valid += 1
            m_nodes.append(rep.node_count)
            m_edges.append(rep.edge_count)

    mermaid_corpus_metrics = {
        "total_diagrams": len(mermaid_rows),
        "validator_accepted_count": m_valid,
        "validator_accepted_rate": round(m_valid / max(1, len(mermaid_rows)), 4),
        "avg_nodes": round(statistics.mean(m_nodes), 2) if m_nodes else 0.0,
        "avg_edges": round(statistics.mean(m_edges), 2) if m_edges else 0.0,
    }

    report = {
        "nlp_model": registry.get_classifier().model_name,
        "evaluation_note": (
            "Evaluasi generalisasi zero-shot pada dataset sekunder publik ASLI dari Hugging Face "
            "(tanpa modifikasi teks dan tanpa kebocoran data latih)."
        ),
        "datasets": {
            "ghaniashafiqa/Dataset_Prosedur_Akademik": prosedur_metrics,
            "ColosseumofRome/wiki_lingua (indonesian, 300)": wiki_metrics,
            "RonnieAllen/mermaid-flowchart-dataset": mermaid_corpus_metrics,
        },
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n=== HASIL EVALUASI DATASET SEKUNDER HUGGING FACE ===")
    print(
        f"1. Prosedur Akademik ID (178 SOP asli): "
        f"Graph Valid {prosedur_metrics['graph_valid_count']}/{prosedur_metrics['evaluated_records']} "
        f"({prosedur_metrics['graph_valid_rate']*100:.1f}%), "
        f"Mermaid Valid {prosedur_metrics['mermaid_valid_count']}/{prosedur_metrics['evaluated_records']} "
        f"({prosedur_metrics['mermaid_valid_rate']*100:.1f}%), "
        f"Kalimat: {prosedur_metrics['total_sentences_classified']}, "
        f"Rata-rata: {prosedur_metrics['latency_ms']['mean']} ms"
    )
    print(
        f"2. WikiLingua Indonesia (300 panduan asli): "
        f"Graph Valid {wiki_metrics['graph_valid_count']}/{wiki_metrics['evaluated_records']} "
        f"({wiki_metrics['graph_valid_rate']*100:.1f}%), "
        f"Mermaid Valid {wiki_metrics['mermaid_valid_count']}/{wiki_metrics['evaluated_records']} "
        f"({wiki_metrics['mermaid_valid_rate']*100:.1f}%), "
        f"Kalimat: {wiki_metrics['total_sentences_classified']}, "
        f"Rata-rata: {wiki_metrics['latency_ms']['mean']} ms"
    )
    print(
        f"3. Mermaid Flowchart Dataset (196 diagram asli): "
        f"Diterima Validator {mermaid_corpus_metrics['validator_accepted_count']}/{mermaid_corpus_metrics['total_diagrams']} "
        f"({mermaid_corpus_metrics['validator_accepted_rate']*100:.1f}%)"
    )
    print(f"Laporan tersimpan di: {output_path}")


if __name__ == "__main__":
    main()
