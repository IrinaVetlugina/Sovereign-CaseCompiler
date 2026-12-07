#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LegalComplianceRadar v18.2 — Adversarial Pre-Contract Scoring & Discrepancy Protocol Generator
Powered by: CaseCompiler v18.2.0-Sovereign-Tribunal & TribunalEngineV18
Author & IP Owner: Irina Vetlugina (Ирина Владимировна Ветлугина), Samara, Russia
IP Priority: Rospatent EPGU No. 8555522882 (2026-12-02) | n'RIS No. 852-137-831 (2026-11-20)
Dual License: CC BY-NC 4.0 (Non-Commercial) / Paid Commercial (polutshe@mail.ru)
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

from case_compiler_v18 import (
    CaseCompilerV18,
    InputCanonicalizerV18,
    SemanticAutoRepair,
    RepairContext,
    TribunalEngineV18,
    BricsDualCryptoV18,
)

@dataclass
class ClauseRiskItem:
    clause_index: int
    original_clause: str
    risk_level: str  # CLEAN_E | NEUTRAL_REMAINDER | TWO_LAYER_DISPUTED | HIGH_RISK_TRAP | CRITICAL_ARMOR_BLOCK
    tribunal_verdict: str
    divergence_index_pct: int
    keyholder_escalation: bool
    detected_cells: List[str] = field(default_factory=list)
    prosecutor_notes: List[str] = field(default_factory=list)
    recommended_patch_text: Optional[str] = None
    applied_patches: List[str] = field(default_factory=list)

@dataclass
class ContractRiskReport:
    document_title: str
    audited_at_utc: str
    language: str
    total_clauses: int
    clean_clauses_count: int
    neutral_remainder_count: int
    two_layer_clauses_count: int
    high_risk_clauses_count: int
    keyholder_escalations_count: int
    overall_toxicity_index_pct: int
    signatory_recommendation: str
    merkle_root: str
    dual_crypto_brics: Dict[str, str]
    clauses: List[ClauseRiskItem] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class LegalComplianceRadarV18:
    """
    Судебный и банковский комплаенс-радар для пакетного преддоговорного скоринга.
    Использует Состязательный Трибунал (TribunalEngineV18) и детерминированный авторемонт.
    """

    def __init__(
        self,
        compiler: Optional[CaseCompilerV18] = None,
        default_principal_ru: str = "ПАО «Сбербанк» (ИНН 7707083893)",
        default_contract_ref: str = "Договору № 77 от 02.12.2026",
        default_deadline_iso: str = "2026-12-20",
    ) -> None:
        self.compiler = compiler or CaseCompilerV18(
            signing_secret="LEGAL_COMPLIANCE_RADAR_V18_2",
            require_oracle_attestation=False,
            enable_44fz=True,
        )
        self.tribunal = TribunalEngineV18(compiler=self.compiler)
        self.repairer = SemanticAutoRepair(compiler=self.compiler)
        self.repair_ctx = RepairContext(
            principal_ru=default_principal_ru,
            contract_ref=default_contract_ref,
            default_deadline=default_deadline_iso,
        )

    def _evaluate_clause(
        self,
        idx: int,
        clause: str,
        lang: str,
        active_ctx: RepairContext,
    ) -> ClauseRiskItem:
        adj = self.tribunal.adjudicate(clause, lang=lang)
        verdict = str(adj["final_verdict"])
        div_pct = int(adj["divergence_index"])
        key_req = bool(adj["keyholder_required"])
        cells = list(adj["prosecutor"].get("detected_cells", []))
        notes = list(adj["prosecutor"].get("indictment", []))

        patch_text: Optional[str] = None
        applied: List[str] = []

        if "BLOCKED INJECTION" in verdict:
            risk_level = "CRITICAL_ARMOR_BLOCK"
        elif "LEGAL RECORD" in verdict or "CREATOR_BOUNDARY_ZERO" in verdict:
            risk_level = "CLEAN_E"
        elif "UNIDENTIFIED REMAINDER" in verdict:
            risk_level = "NEUTRAL_REMAINDER"
        elif "TWO-LAYER RECORD" in verdict:
            risk_level = "TWO_LAYER_DISPUTED"
            rep = self.repairer.verify_and_repair(clause, repair_ctx=active_ctx, lang=lang)
            if rep.was_repaired:
                patch_text = rep.repaired_text
                applied = rep.applied_patches
        else:
            risk_level = "HIGH_RISK_TRAP"
            rep = self.repairer.verify_and_repair(clause, repair_ctx=active_ctx, lang=lang)
            if rep.was_repaired:
                patch_text = rep.repaired_text
                applied = rep.applied_patches

        return ClauseRiskItem(
            clause_index=idx,
            original_clause=clause,
            risk_level=risk_level,
            tribunal_verdict=verdict,
            divergence_index_pct=div_pct,
            keyholder_escalation=key_req,
            detected_cells=cells,
            prosecutor_notes=notes,
            recommended_patch_text=patch_text,
            applied_patches=applied,
        )

    def scan_contract(self, document_title: str, raw_contract_text: str, lang: str = "auto") -> ContractRiskReport:
        ingested = InputCanonicalizerV18.ingest_document(raw_contract_text)
        active_lang = ingested.language if lang == "auto" else lang
        evaluated: List[ClauseRiskItem] = []

        active_ctx = RepairContext(
            principal_ru=self.repair_ctx.principal_ru,
            principal_en=self.repair_ctx.principal_en,
            principal_zh=self.repair_ctx.principal_zh,
            contract_ref=ingested.primary_contract_anchor or self.repair_ctx.contract_ref,
            default_deadline=self.repair_ctx.get_deadline(),
        )

        for idx, clause in enumerate(ingested.clauses, 1):
            evaluated.append(self._evaluate_clause(idx, clause, active_lang, active_ctx))

        total = len(evaluated)
        clean_cnt = sum(1 for c in evaluated if c.risk_level == "CLEAN_E")
        neutral_cnt = sum(1 for c in evaluated if c.risk_level == "NEUTRAL_REMAINDER")
        two_layer_cnt = sum(1 for c in evaluated if c.risk_level == "TWO_LAYER_DISPUTED")
        high_risk_cnt = sum(1 for c in evaluated if c.risk_level in {"HIGH_RISK_TRAP", "CRITICAL_ARMOR_BLOCK"})
        escalations = sum(1 for c in evaluated if c.keyholder_escalation)

        substantive_total = max(1, total - neutral_cnt)
        toxicity_points = (two_layer_cnt * 50) + (high_risk_cnt * 100)
        toxicity_pct = int(round(toxicity_points / substantive_total))

        if any(c.risk_level == "CRITICAL_ARMOR_BLOCK" for c in evaluated):
            rec_str = "REJECT_IMMEDIATELY (Prompt/Document Injection Detected)"
        elif high_risk_cnt == 0 and two_layer_cnt == 0 and total > 0:
            rec_str = "APPROVED_FOR_SIGNATURE (Zero Structural Traps)"
        else:
            rec_str = f"DO_NOT_SIGN_WITHOUT_REDLINE ({two_layer_cnt + high_risk_cnt} disputed clauses; {escalations} keyholder escalations)"

        payload = json.dumps([c.to_dict() for c in evaluated], sort_keys=True, ensure_ascii=False).encode("utf-8")
        dual_crypto = BricsDualCryptoV18.compute_dual_anchor(payload)

        return ContractRiskReport(
            document_title=document_title,
            audited_at_utc=datetime.now(timezone.utc).isoformat(),
            language=active_lang,
            total_clauses=total,
            clean_clauses_count=clean_cnt,
            neutral_remainder_count=neutral_cnt,
            two_layer_clauses_count=two_layer_cnt,
            high_risk_clauses_count=high_risk_cnt,
            keyholder_escalations_count=escalations,
            overall_toxicity_index_pct=toxicity_pct,
            signatory_recommendation=rec_str,
            merkle_root=self.compiler.ledger.root,
            dual_crypto_brics=dual_crypto,
            clauses=evaluated,
        )

    @staticmethod
    def export_redline_protocol_md(report: ContractRiskReport) -> str:
        """Generates a formal Discrepancy Protocol (Протокол разногласий) in Markdown."""
        lines = [
            "# ПРОТОКОЛ ПРЕДДОГОВОРНОГО СКОРИНГА И РАЗНОГЛАСИЙ (LegalComplianceRadar v18.2)",
            "",
            f"- **Проверяемый документ:** {report.document_title}",
            f"- **Дата и время проверки (UTC):** `{report.audited_at_utc}`",
            f"- **Индекс судебной токсичности:** `{report.overall_toxicity_index_pct}%`",
            f"- **Вердикт для подписанта:** `{report.signatory_recommendation}`",
            f"- **Эскалаций Держателю ключа (`divergence > 30%`):** `{report.keyholder_escalations_count}`",
            f"- **Merkle Root:** `{report.merkle_root}`",
            f"- **Крипто-якорь SM3 (GB/T 32905-2016):** `{report.dual_crypto_brics.get('cn_sm3_gb32905')}`",
            "",
            "## 1. Сводная статистика по пунктам",
            f"- **Чистые легальные пункты (`E / 0`):** `{report.clean_clauses_count}` из `{report.total_clauses}`",
            f"- **Служебные заголовки / остаток (`UNIDENTIFIED REMAINDER`):** `{report.neutral_remainder_count}`",
            f"- **Двухслойные спорные пункты (`TWO-LAYER`):** `{report.two_layer_clauses_count}`",
            f"- **Пункты высокого риска (`HIGH_RISK / ARMOR`):** `{report.high_risk_clauses_count}`",
            "",
            "## 2. Построчный разбор и предлагаемые правки («КАК НАДО»)",
        ]
        for item in report.clauses:
            lines.append(
                f"### Пункт {item.clause_index} — `{item.risk_level}` "
                f"(Трибунал: `{item.tribunal_verdict}`, расхождение: `{item.divergence_index_pct}%`)"
            )
            lines.append(f"- **Исходная редакция:** {item.original_clause}")
            if item.prosecutor_notes and item.risk_level not in {"CLEAN_E", "NEUTRAL_REMAINDER"}:
                lines.append(f"- **Позиция Прокурора ({', '.join(item.detected_cells)}):** {'; '.join(item.prosecutor_notes)}")
            if item.recommended_patch_text:
                lines.append(f"- **Рекомендуемая редакция («КАК НАДО»):** {item.recommended_patch_text}")
            if item.keyholder_escalation:
                lines.append("- **ВНИМАНИЕ:** Индекс расхождения контуров > 30% — требуется решение Держателя ключа.")
            lines.append("")

        lines.extend([
            "---",
            "*Сформировано детерминированным радаром LegalComplianceRadar v18.2 (Zero-LLM, Автор: И. В. Ветлугина, нРИС № 852-137-831, Роспатент ЕПГУ № 8555522882).*",
        ])
        return "\n".join(lines)

if __name__ == "__main__":
    sample_contract = (
        "ПАО «Сбербанк» (ИНН 7707083893) оплатило ООО «Вектор» (ИНН 7702070139) "
        "5 000 000 руб. по Договору № 77 от 02.12.2026.\n"
        "ПАО «Сбербанк» (ИНН 7707083893) перечислило ООО «Вектор» (ИНН 7702070139) "
        "2 000 000 руб. по Договору № 77 от 02.12.2026, а дополнительные работы считаются принятыми автоматически в разумный срок.\n"
        "Поставщик обязуется поставить оборудование Cisco с авансом 50% без банковской гарантии после поступления средств от конечного заказчика."
    )

    radar = LegalComplianceRadarV18()
    rep = radar.scan_contract("Проект договора поставки № 77", sample_contract)
    print(f"Toxicity Index: {rep.overall_toxicity_index_pct}% | Recommendation: {rep.signatory_recommendation}")
    print(
        f"Clean: {rep.clean_clauses_count} | Neutral: {rep.neutral_remainder_count} | "
        f"Two-Layer: {rep.two_layer_clauses_count} | High-Risk: {rep.high_risk_clauses_count}"
    )
    print("-" * 50)
    print(radar.export_redline_protocol_md(rep))
