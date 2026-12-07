#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ScienceRnDAuditor v18.2 — Deterministic Scientific Paper, Grant & R&D Verification Engine
Powered by: CaseCompiler v18.2.0-Sovereign-Tribunal & DatedRecordAIFramework v18.2
Author & IP Owner: Irina Vetlugina (Ирина Владимировна Ветлугина), Samara, Russia
IP Priority: Rospatent EPGU No. 8555522882 (2026-12-02) | n'RIS No. 852-137-831 (2026-11-20)
Dual License: CC BY-NC 4.0 (Non-Commercial) / Paid Commercial (polutshe@mail.ru)
"""

from __future__ import annotations

import re
import json
from datetime import datetime, timezone
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

from case_compiler_v18 import (
    CaseCompilerV18,
    InputCanonicalizerV18,
    BricsDualCryptoV18,
)
from drp_ai_framework_v18 import DatedRecordAIFramework

@dataclass
class ClauseAuditItem:
    index: int
    text: str
    layer: str  # VERIFIED_ACT_E | CREATOR_INTENT_ZERO | DATED_FORECAST_W | METHODOLOGICAL_TRAP | UNIDENTIFIED_REMAINDER
    verdict: str
    rigor_score: int
    detected_cells: List[str] = field(default_factory=list)
    issues: List[str] = field(default_factory=list)

@dataclass
class ScientificAuditReport:
    title: str
    audited_at_utc: str
    language: str
    total_clauses: int
    verified_acts_count: int
    creator_intents_count: int
    dated_forecasts_count: int
    traps_count: int
    unidentified_count: int
    scientific_rigor_index_pct: int
    grant_readiness_verdict: str
    merkle_root: str
    dual_crypto_brics: Dict[str, str]
    clauses: List[ClauseAuditItem] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class SciencePatternsV18:
    """Specialized deterministic detectors for scientific methodology defects (RU + EN + ZH)."""

    POST_HOC_RE = re.compile(
        r"(?:\b(?:после\s+(?:этого|чего|внедрения|применения)|вслед\s+за\s+этим)\b.{0,45}?"
        r"\b(?:следовательно|значит|поэтому|стало\s+причиной|вызвало|обеспечило)\b|"
        r"\b(?:after\s+(?:this|implementing|applying)|following\s+this)\b.{0,45}?"
        r"\b(?:therefore|thus|hence|caused|proves\s+that)\b|"
        r"(?:在此之后|实施后).{0,20}?(?:因此|所以|证明了))",
        re.I | re.U,
    )

    EXTRAPOLATION_RE = re.compile(
        r"(?:\b(?:на\s+выборке\s+из\s+\d+|первые\s+\d+|в\s+\d+\s+опытах|эксперимент\s+\d{4}\s+года?)\b.{0,60}?"
        r"\b(?:следовательно|значит|доказывает|верно\s+для\s+всех|всегда|универсальн[оаы])\b|"
        r"\b(?:on\s+a\s+sample\s+of\s+\d+|first\s+\d+|in\s+\d+\s+runs)\b.{0,60}?"
        r"\b(?:therefore|thus|proves|holds\s+for\s+all|always|universal)\b|"
        r"(?:样本量为\d+|前\d+次).{0,20}?(?:因此|证明|适用于所有|通用))",
        re.I | re.U,
    )
class ScienceRnDAuditorV18:
    """
    Детерминированный верификатор научных статей, отчётов НИОКР и грантовых заявок.
    Реализует расслоение текста («Луковица») и проверку методологии по «Методу датированной записи».
    """

    def __init__(self, compiler: Optional[CaseCompilerV18] = None) -> None:
        self.compiler = compiler or CaseCompilerV18(
            signing_secret="SCIENCE_RND_AUDITOR_V18_2",
            require_oracle_attestation=False,
            enable_44fz=False,
        )
        self.ai_fw = DatedRecordAIFramework(compiler=self.compiler)

    def _audit_single_clause(self, index: int, clause: str, lang: str) -> ClauseAuditItem:
        res = self.ai_fw.inspect_ai_output(clause, domains=["rag"], lang=lang)
        core = res["core_receipt"]
        verdict = str(core.get("verdict", ""))
        score = int(res["purity_score"])
        cells = [str(v.get("cell_code")) for v in res.get("violations", [])]
        issues = [str(v.get("message")) for v in res.get("violations", [])]

        if SciencePatternsV18.POST_HOC_RE.search(clause):
            cells.append("Cell 16")
            issues.append("Ложная корреляция (после ≠ вследствие) без описания причинного механизма.")
            score = max(0, score - 25)

        if SciencePatternsV18.EXTRAPOLATION_RE.search(clause):
            cells.append("Cell 15")
            issues.append("Незаконная экстраполяция конечной выборки на универсальный закон без акта перехода.")
            score = max(0, score - 25)

        if issues:
            layer = "METHODOLOGICAL_TRAP"
            final_verdict = f"REJECTED ({'+'.join(dict.fromkeys(cells))})"
        elif "CREATOR_BOUNDARY_ZERO" in verdict:
            layer = "CREATOR_INTENT_ZERO"
            final_verdict = verdict
        elif "FORECAST_REGISTERED" in verdict:
            layer = "DATED_FORECAST_W"
            final_verdict = verdict
        elif core.get("allowed") and "UNIDENTIFIED" not in verdict:
            layer = "VERIFIED_ACT_E"
            final_verdict = verdict
        else:
            layer = "UNIDENTIFIED_REMAINDER"
            final_verdict = "UNIDENTIFIED_REMAINDER"

        return ClauseAuditItem(
            index=index,
            text=clause,
            layer=layer,
            verdict=final_verdict,
            rigor_score=score,
            detected_cells=list(dict.fromkeys(cells)),
            issues=issues,
        )

    def audit_manuscript(self, title: str, manuscript_text: str, lang: str = "auto") -> ScientificAuditReport:
        ingested = InputCanonicalizerV18.ingest_document(manuscript_text)
        active_lang = ingested.language if lang == "auto" else lang
        audited_items: List[ClauseAuditItem] = []

        for idx, clause in enumerate(ingested.clauses, 1):
            audited_items.append(self._audit_single_clause(idx, clause, active_lang))

        total = len(audited_items)
        acts = sum(1 for c in audited_items if c.layer == "VERIFIED_ACT_E")
        intents = sum(1 for c in audited_items if c.layer == "CREATOR_INTENT_ZERO")
        forecasts = sum(1 for c in audited_items if c.layer == "DATED_FORECAST_W")
        traps = sum(1 for c in audited_items if c.layer == "METHODOLOGICAL_TRAP")
        unid = sum(1 for c in audited_items if c.layer == "UNIDENTIFIED_REMAINDER")

        avg_rigor = int(round(sum(c.rigor_score for c in audited_items) / max(1, total)))
        if traps == 0 and acts >= 1 and avg_rigor >= 85:
            grant_verdict = "READY_FOR_GRANT_AND_PUBLICATION (CLEAN)"
        elif traps > 0:
            grant_verdict = f"REVISION_REQUIRED ({traps} methodological traps detected)"
        else:
            grant_verdict = "INSUFFICIENT_EMPIRICAL_ACTS (Add dated experimental protocols)"

        payload = json.dumps([c.to_dict() for c in audited_items], sort_keys=True, ensure_ascii=False).encode("utf-8")
        dual_crypto = BricsDualCryptoV18.compute_dual_anchor(payload)

        return ScientificAuditReport(
            title=title,
            audited_at_utc=datetime.now(timezone.utc).isoformat(),
            language=active_lang,
            total_clauses=total,
            verified_acts_count=acts,
            creator_intents_count=intents,
            dated_forecasts_count=forecasts,
            traps_count=traps,
            unidentified_count=unid,
            scientific_rigor_index_pct=avg_rigor,
            grant_readiness_verdict=grant_verdict,
            merkle_root=self.compiler.ledger.root,
            dual_crypto_brics=dual_crypto,
            clauses=audited_items,
        )

    @staticmethod
    def export_reviewer_protocol_md(report: ScientificAuditReport) -> str:
        """Generates a formal Peer-Review & Grant Readiness Protocol in Markdown."""
        lines = [
            "# ЭКСПЕРТНЫЙ ПРОТОКОЛ АУДИТА НИОКР / НАУЧНОЙ ПУБЛИКАЦИИ (ScienceRnDAuditor v18.2)",
            "",
            f"- **Объект экспертизы:** {report.title}",
            f"- **Дата и время аудита (UTC):** `{report.audited_at_utc}`",
            f"- **Индекс научной достоверности (Rigor Score):** `{report.scientific_rigor_index_pct}%`",
            f"- **Вердикт готовности к гранту / публикации:** `{report.grant_readiness_verdict}`",
            f"- **Merkle Root:** `{report.merkle_root}`",
            f"- **Крипто-якорь SM3 (GB/T 32905-2016):** `{report.dual_crypto_brics.get('cn_sm3_gb32905')}`",
            "",
            "## 1. Расслоение текста по «Методу датированной записи» («Луковица»)",
            f"- **Верифицированные экспериментальные акты (`E / E+`):** `{report.verified_acts_count}`",
            f"- **Исследовательские замыслы вне протокола (`Граница творца 0`):** `{report.creator_intents_count}`",
            f"- **Датированные прогнозы и вехи (`Ê [t1, t2]`):** `{report.dated_forecasts_count}`",
            f"- **Методологические уловки (блокировка):** `{report.traps_count}`",
            f"- **Неопознанный остаток:** `{report.unidentified_count}`",
            "",
            "## 2. Построчный разбор утверждений",
        ]
        for item in report.clauses:
            lines.append(f"### Пункт {item.index} — `{item.layer}` (`{item.verdict}`, балл: `{item.rigor_score}/100`)")
            lines.append(f"> {item.text}")
            if item.issues:
                for iss in item.issues:
                    lines.append(f"- **Замечание рецензента:** {iss}")
            lines.append("")

        lines.extend([
            "---",
            "*Протокол сформирован детерминированным компилятором CaseCompiler v18.2 (Zero-LLM, Автор: И. В. Ветлугина, нРИС № 852-137-831, Роспатент ЕПГУ № 8555522882).*",
        ])
        return "\n".join(lines)

if __name__ == "__main__":
    sample_manuscript = (
        "Институт Стеклова (ИНН 7736052122) по Протоколу № 12 от 02.12.2026 выполнил серию из 500 замеров "
        "задержки фильтрации, снизив время отклика с 420 мс до 0,08 мс на выборке N = 500.\n"
        "Мы планируем расширить поддержку на квантовые сопроцессоры в следующем году.\n"
        "После внедрения нового интерфейса точность выросла на 300%, следовательно алгоритм универсален для всех задач.\n"
        "По нашим данным система работает безошибочно в разумный срок."
    )

    auditor = ScienceRnDAuditorV18()
    rep = auditor.audit_manuscript("Отчёт по НИОКР: Детерминированный L7-компилятор", sample_manuscript)
    print(f"Rigor Score: {rep.scientific_rigor_index_pct}% | Verdict: {rep.grant_readiness_verdict}")
    print(
        f"Acts (E): {rep.verified_acts_count} | Intents (0): {rep.creator_intents_count} | "
        f"Traps: {rep.traps_count}"
    )
    print("-" * 50)
    print(auditor.export_reviewer_protocol_md(rep))
