from __future__ import annotations

import json
from pathlib import Path

DEFAULT_KNOWLEDGE_DIR = Path("06_TEXT_ANALYZER/knowledge/psycho_lab")

FINDING_MECHANISMS = {
    "open_loops": ["curiosity", "cognitive_engagement"],
    "scene_turn": ["character_identification", "promise_payoff"],
    "stakes": ["suspense"],
    "emotional_transition": ["emotional_dynamics", "empathy"],
    "motif_echoes": ["reader_memory"],
    "promise_payoff_balance": ["promise_payoff", "curiosity"],
    "ending_impulse": ["curiosity", "suspense"],
}


def load_knowledge_bundle(directory: Path = DEFAULT_KNOWLEDGE_DIR) -> dict:
    """Load the editorial knowledge library; no network access or manuscript mutation."""
    filenames = {
        "references": ("research_references.json", "references"),
        "mechanisms": ("engagement_mechanisms.json", "mechanisms"),
        "techniques": ("narrative_techniques.json", "techniques"),
        "evidence_levels": ("evidence_levels.json", "levels"),
        "nlp": ("nlp_and_rhetoric.json", "concepts"),
    }
    bundle = {}
    for key, (filename, list_key) in filenames.items():
        path = directory / filename
        if not path.is_file():
            raise FileNotFoundError(f"Missing Psycho Lab knowledge file: {path}")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or not isinstance(payload.get(list_key), list):
            raise ValueError(f"Invalid Psycho Lab knowledge schema: {path}")
        bundle[key] = payload
    bundle["mechanism_index"] = {
        item["id"]: item for item in bundle["mechanisms"]["mechanisms"]
        if isinstance(item, dict) and item.get("id")
    }
    bundle["reference_index"] = {
        item["id"]: item for item in bundle["references"]["references"]
        if isinstance(item, dict) and item.get("id")
    }
    bundle["technique_index"] = {
        item["id"]: item for item in bundle["techniques"]["techniques"]
        if isinstance(item, dict) and item.get("id")
    }
    return bundle


def recommendations_for_finding(finding: dict, bundle: dict, max_mechanisms: int = 2) -> list[dict]:
    """Attach grounded editorial concepts to a deterministic finding, never rewrite prose."""
    recommendations = []
    for mechanism_id in FINDING_MECHANISMS.get(finding.get("kind"), [])[:max_mechanisms]:
        mechanism = bundle["mechanism_index"].get(mechanism_id)
        if not mechanism:
            continue
        references = []
        for reference_id in mechanism.get("related_references", []):
            reference = bundle["reference_index"].get(reference_id)
            if reference:
                references.append({
                    "id": reference["id"],
                    "title": reference["title"],
                    "year": reference.get("year"),
                    "doi": reference.get("doi"),
                    "url": reference.get("url"),
                    "evidence_level": reference.get("evidence_level"),
                })
        techniques = [
            {"id": item["id"], "name": item["name"], "purpose": item["purpose"]}
            for item in bundle["techniques"]["techniques"]
            if item.get("mechanism") == mechanism_id
        ][:2]
        recommendations.append({
            "mechanism_id": mechanism_id,
            "mechanism": mechanism["name"],
            "description": mechanism["description"],
            "evidence_level": mechanism.get("evidence_level", "D"),
            "editor_questions": mechanism.get("editor_questions", []),
            "cautions": mechanism.get("cautions", []),
            "techniques": techniques,
            "references": references,
            "interpretation": "Тематическая связь для редакторской проверки, не доказательство эффекта и не команда переписывать сцену.",
        })
    return recommendations


def enrich_report_with_knowledge(report: dict, bundle: dict) -> dict:
    """Enrich an existing Psycho report in memory without altering source documents."""
    for scene in report.get("scenes", []):
        for finding in scene.get("findings", []):
            finding["knowledge"] = recommendations_for_finding(finding, bundle)
    report["knowledge_base"] = {
        "name": "Mercury Psycho Lab",
        "version": "1.0",
        "mechanisms": len(bundle["mechanism_index"]),
        "techniques": len(bundle["technique_index"]),
        "references": len(bundle["reference_index"]),
        "nlp_concepts": len(bundle["nlp"]["concepts"]),
        "evidence_levels": len(bundle["evidence_levels"]["levels"]),
        "disclaimer": "Библиотека предлагает проверяемые редакторские вопросы. Она не измеряет воздействие на читателя и не гарантирует результат.",
    }
    return report
