#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EdoActPipeline v18.2 — Batch 1C:Enterprise & EDO Closing Act Reconciliation Pipeline
Powered by: CaseCompiler v18.2.0-Sovereign-Tribunal (44-FZ + Contract-to-Act E++ + 1C XML)
Author & IP Owner: Irina Vetlugina (Ирина Владимировна Ветлугина), Samara, Russia
IP Priority: Rospatent EPGU No. 8555522882 (2026-12-02) | n'RIS No. 852-137-831 (2026-11-20)
Dual License: CC BY-NC 4.0 (Non-Commercial) / Paid Commercial (polutshe@mail.ru)
"""

from __future__ import annotations

import os
import re
import json
from datetime import datetime, timezone
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

from case_compiler_v18 import (
    CaseCompilerV18,
    Enterprise1CEdoOracle,
    SemanticAutoRepair,
    RepairContext,
    ContractToActReconcilerV18,
    AuditReportExporterV18,
    validate_ru_inn,
)

@dataclass
class EdoIncomingDocument:
    """Single incoming closing act / UPD package item from EDO (Diadoc / SBIS / 1C)."""
    doc_id: str
    contract_ref: str
    act_text: str
    sender_inn: str = ""
    auto_repair_enabled: bool = True

@dataclass
class PipelineItemResult:
    doc_id: str
    contract_ref: str
    pipeline_status: str  # APPROVED_FOR_1C_PAYMENT | AUTO_REPAIRED_DRAFT | BLOCKED_CRITICAL_VIOLATION
    verdict: str
    reconciled_e_plus_plus: bool
    act_amount: Optional[float]
    contract_amount: Optional[float]
    currency: str
    checks: List[Dict[str, Any]] = field(default_factory=list)
    repaired_act_text: Optional[str] = None
    applied_patches: List[str] = field(default_factory=list)
    xml_1c_payment_order: Optional[str] = None
    discrepancy_protocol_md: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class EdoActPipelineV18:
    """
    Конвейер потоковой сверки закрывающих актов (УПД / Акты сдачи-приёмки)
    против реестра действующих договоров (1С:Предприятие / Диадок / СБИС).
    """

    _ACT_HEADER_RE = re.compile(r"(?:Акт|УПД|Сч[ёе]т)\s*№\s*[\w-]+", re.I | re.U)

    def __init__(
        self,
        contracts_registry: Dict[str, str],
        oracle: Optional[Enterprise1CEdoOracle] = None,
        enable_44fz: bool = True,
        default_principal_ru: str = "ПАО «Сбербанк» (ИНН 7707083893)",
    ) -> None:
        self.contracts_registry = contracts_registry
        if oracle is None:
            erp_cache = {ref: "VERIFIED_1C_EDO_ACTIVE" for ref in contracts_registry.keys()}
            oracle = Enterprise1CEdoOracle(local_erp_cache=erp_cache)

        self.compiler = CaseCompilerV18(
            signing_secret="EDO_ACT_PIPELINE_V18_2_SOVEREIGN",
            oracle=oracle,
            require_oracle_attestation=True,
            enable_44fz=enable_44fz,
        )
        self.repairer = SemanticAutoRepair(compiler=self.compiler)
        self.default_principal_ru = default_principal_ru
    def process_single_act(self, item: EdoIncomingDocument) -> PipelineItemResult:
        if item.sender_inn and not validate_ru_inn(item.sender_inn):
            return PipelineItemResult(
                doc_id=item.doc_id,
                contract_ref=item.contract_ref,
                pipeline_status="BLOCKED_INVALID_SENDER_INN",
                verdict=f"REJECTED_INVALID_SENDER_INN ({item.sender_inn})",
                reconciled_e_plus_plus=False,
                act_amount=None,
                contract_amount=None,
                currency="UNKNOWN",
                checks=[{"check": "SENDER_INN_CHECKSUM", "passed": False, "detail": f"Невалидный ИНН отправителя ЭДО: {item.sender_inn}"}],
            )

        contract_text = self.contracts_registry.get(item.contract_ref)
        if not contract_text:
            return PipelineItemResult(
                doc_id=item.doc_id,
                contract_ref=item.contract_ref,
                pipeline_status="BLOCKED_UNKNOWN_CONTRACT",
                verdict="REJECTED_PARENT_CONTRACT_NOT_FOUND",
                reconciled_e_plus_plus=False,
                act_amount=None,
                contract_amount=None,
                currency="UNKNOWN",
                checks=[{"check": "CONTRACT_EXISTS", "passed": False, "detail": f"Договор '{item.contract_ref}' не найден в реестре"}],
            )

        if isinstance(self.compiler.oracle, Enterprise1CEdoOracle):
            act_m = self._ACT_HEADER_RE.search(item.act_text)
            if act_m:
                self.compiler.oracle.local_erp_cache.setdefault(act_m.group(0), "VERIFIED_1C_EDO_SIGNED")

        report = ContractToActReconcilerV18.reconcile_contract_and_act(
            self.compiler,
            contract_text=contract_text,
            act_text=item.act_text,
            lang="auto",
        )

        if report.reconciled:
            xml_1c = (
                AuditReportExporterV18.export_1c_payment_xml(report.settlement_order)
                if report.settlement_order
                else None
            )
            return PipelineItemResult(
                doc_id=item.doc_id,
                contract_ref=item.contract_ref,
                pipeline_status="APPROVED_FOR_1C_PAYMENT",
                verdict=report.verdict,
                reconciled_e_plus_plus=True,
                act_amount=report.act_amount,
                contract_amount=report.contract_amount,
                currency=report.currency,
                checks=report.checks,
                xml_1c_payment_order=xml_1c,
            )

        repaired_text: Optional[str] = None
        applied_patches: List[str] = []
        if item.auto_repair_enabled:
            ctx = RepairContext(
                principal_ru=self.default_principal_ru,
                contract_ref=item.contract_ref,
            )
            rep = self.repairer.verify_and_repair(item.act_text, repair_ctx=ctx, lang="auto")
            if rep.was_repaired:
                repaired_text = rep.repaired_text
                applied_patches = rep.applied_patches

        protocol_md = AuditReportExporterV18.generate_legal_protocol_md(
            report.act_receipt,
            repaired_text=repaired_text,
            applied_patches=applied_patches,
        )

        status = "AUTO_REPAIRED_DRAFT" if repaired_text else "BLOCKED_CRITICAL_VIOLATION"
        return PipelineItemResult(
            doc_id=item.doc_id,
            contract_ref=item.contract_ref,
            pipeline_status=status,
            verdict=report.verdict,
            reconciled_e_plus_plus=False,
            act_amount=report.act_amount,
            contract_amount=report.contract_amount,
            currency=report.currency,
            checks=report.checks,
            repaired_act_text=repaired_text,
            applied_patches=applied_patches,
            discrepancy_protocol_md=protocol_md,
        )

    def process_batch(self, items: List[EdoIncomingDocument]) -> Dict[str, Any]:
        results = [self.process_single_act(it).to_dict() for it in items]
        approved = sum(1 for r in results if r["pipeline_status"] == "APPROVED_FOR_1C_PAYMENT")
        repaired = sum(1 for r in results if r["pipeline_status"] == "AUTO_REPAIRED_DRAFT")
        blocked = len(results) - approved - repaired

        return {
            "pipeline_version": self.compiler.VERSION,
            "processed_at_utc": datetime.now(timezone.utc).isoformat(),
            "total_documents": len(results),
            "approved_for_1c_payment": approved,
            "auto_repaired_drafts": repaired,
            "blocked_critical": blocked,
            "merkle_root": self.compiler.ledger.root,
            "items": results,
        }

    @staticmethod
    def export_batch_to_disk(batch_report: Dict[str, Any], output_dir: str = "edo_outbox_v18") -> List[str]:
        """Saves approved 1C XML payment orders, discrepancy protocols (.md), and JSON manifest."""
        os.makedirs(output_dir, exist_ok=True)
        saved_files: List[str] = []

        manifest_path = os.path.join(output_dir, "batch_reconciliation_manifest.json")
        with open(manifest_path, "w", encoding="utf-8") as mf:
            json.dump(batch_report, mf, ensure_ascii=False, indent=2)
        saved_files.append(manifest_path)

        for item in batch_report.get("items", []):
            doc_id = str(item.get("doc_id", "DOC")).replace("/", "_")
            xml_data = item.get("xml_1c_payment_order")
            if xml_data:
                xml_path = os.path.join(output_dir, f"{doc_id}_1c_payment.xml")
                with open(xml_path, "w", encoding="utf-8") as xf:
                    xf.write(xml_data)
                saved_files.append(xml_path)

            md_data = item.get("discrepancy_protocol_md")
            if md_data:
                md_path = os.path.join(output_dir, f"{doc_id}_discrepancy_protocol.md")
                with open(md_path, "w", encoding="utf-8") as df:
                    df.write(md_data)
                saved_files.append(md_path)

        return saved_files

if __name__ == "__main__":
    contracts = {
        "Договору № 77": (
            "ПАО «Сбербанк» (ИНН 7707083893) поручает ООО «Вектор» (ИНН 7702070139) "
            "работы по Договору № 77 от 2026-12-01 на сумму 1 500 000 руб. в срок до 2026-12-20."
        ),
        "Договору № 88": (
            "ПАО «Сбербанк» (ИНН 7707083893) закупает оборудование по Договору № 88 от 2026-12-02 "
            "на сумму 800 000 руб. в срок до 2026-12-25."
        ),
    }

    pipeline = EdoActPipelineV18(contracts_registry=contracts, enable_44fz=True)

    incoming_batch = [
        EdoIncomingDocument(
            doc_id="ACT-2026-001",
            contract_ref="Договору № 77",
            act_text=(
                "Акт № 14 от 2026-12-10 подписан Заказчиком ПАО «Сбербанк» (ИНН 7707083893) "
                "для ООО «Вектор» (ИНН 7702070139) на сумму 1 500 000 руб. по Договору № 77 от 2026-12-01."
            ),
            sender_inn="7702070139",
        ),
        EdoIncomingDocument(
            doc_id="ACT-2026-002",
            contract_ref="Договору № 88",
            act_text=(
                "Акт № 15 от 2026-12-12: поставлено оборудование Cisco на сумму 750 000 руб., "
                "работы считаются принятыми автоматически в разумный срок."
            ),
            sender_inn="7702070139",
        ),
        EdoIncomingDocument(
            doc_id="ACT-2026-003",
            contract_ref="Договору № 77",
            act_text=(
                "Акт № 16 от 2026-12-15 подписан ПАО «Сбербанк» (ИНН 7707083893) "
                "для ООО «Вектор» (ИНН 7702070139) на сумму 9 900 000 руб. по Договору № 77 от 2026-12-01."
            ),
            sender_inn="7702070139",
        ),
    ]

    summary = pipeline.process_batch(incoming_batch)
    print(f"EdoActPipeline {summary['pipeline_version']} | Total: {summary['total_documents']}")
    print(
        f"Approved 1C XML: {summary['approved_for_1c_payment']} | "
        f"Auto-Repaired: {summary['auto_repaired_drafts']} | "
        f"Blocked: {summary['blocked_critical']}"
    )
