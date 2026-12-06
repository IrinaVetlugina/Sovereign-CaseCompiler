#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
drp_a2a_demo_v18.py — End-to-End Agent-to-Agent (A2A) & Escrow Settlement Demo (v18.2.0)
Powered by: CaseCompilerV18, SemanticAutoRepair, Enterprise1CEdoOracle (FNS INN + 1C/EDO),
Ed25519 + CN SM3 (GB/T 32905-2016) & Dated Record Protocol (DRP v1.9)

Author & IP Owner: Irina Vetlugina (Samara, Russia)
IP Priority: Rospatent App. EPGU No. 8555522882 (2026-12-02) | n'RIS No. 852-137-831 (2026-11-20)
DOI: 10.5281/zenodo.24516089 / 10.5281/zenodo.24644531
Dual License: CC BY-NC 4.0 (Free for Non-Commercial) / Paid Commercial (polutshe@mail.ru)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Any

from case_compiler_v18 import (
    CaseCompilerV18,
    Enterprise1CEdoOracle,
    SemanticAutoRepair,
    RepairContext,
)


@dataclass
class EscrowAccount:
    """Deterministic escrow vault controlled by Dated Record Protocol state transitions."""
    balances: Dict[str, float] = field(default_factory=dict)
    locked_deals: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def lock_funds(self, forecast_id: str, buyer: str, seller: str, amount: float, currency: str) -> Dict[str, Any]:
        if self.balances.get(buyer, 0.0) < amount:
            raise ValueError(f"Insufficient funds for {buyer}")
        self.balances[buyer] -= amount
        deal = {
            "forecast_id": forecast_id,
            "buyer": buyer,
            "seller": seller,
            "amount": amount,
            "currency": currency,
            "status": "LOCKED_IN_ESCROW",
        }
        self.locked_deals[forecast_id] = deal
        return deal

    def release_to_seller(self, forecast_id: str, act_receipt_id: str) -> Dict[str, Any]:
        deal = self.locked_deals[forecast_id]
        if deal["status"] != "LOCKED_IN_ESCROW":
            raise RuntimeError(f"Cannot release deal in state {deal['status']}")
        seller = deal["seller"]
        self.balances[seller] = self.balances.get(seller, 0.0) + deal["amount"]
        deal["status"] = "RELEASED_TO_SELLER"
        deal["act_receipt_id"] = act_receipt_id
        return deal

    def refund_to_buyer(self, forecast_id: str) -> Dict[str, Any]:
        deal = self.locked_deals[forecast_id]
        if deal["status"] != "LOCKED_IN_ESCROW":
            raise RuntimeError(f"Cannot refund deal in state {deal['status']}")
        buyer = deal["buyer"]
        self.balances[buyer] = self.balances.get(buyer, 0.0) + deal["amount"]
        deal["status"] = "REFUNDED_EXPIRED"
        return deal


def run_drp_a2a_simulation() -> None:
    print("=" * 68)
    print("  DRP v1.9 — A2A / MCP Autonomous Settlement & Escrow Simulation")
    print("  CaseCompiler v18.2.0 + 1C/EDO/FNS Oracle + Ed25519 + CN SM3")
    print("=" * 68 + "\n")

    oracle = Enterprise1CEdoOracle(local_erp_cache={"Акт № 14": "VERIFIED_1C_EDO_DIADOC_SIGNED"})
    compiler = CaseCompilerV18(
        signing_secret="DRP_DEMO_SECRET_2026_V18_2",
        oracle=oracle,
        require_oracle_attestation=True,
        enable_44fz=True,
    )
    repairer = SemanticAutoRepair(compiler=compiler)
    escrow = EscrowAccount(balances={"INN:7707083893": 5_000_000.0, "INN:7702070139": 200_000.0})

    print(f"[Engine] {compiler.VERSION} | Crypto: {compiler.ledger.algorithm} + CN SM3 (GB/T 32905-2016)")
    if compiler.ledger.public_key_hex:
        print(f"[Ed25519 Public Key] {compiler.ledger.public_key_hex[:32]}...")
    print()
    # SCENARIO 1: Toxic LLM Offer -> Auto-Repair -> Proposal Ê -> Escrow -> Act E+
    print("--- [SCENARIO 1] Toxic Offer -> Auto-Repair -> 1C/EDO Escrow Settlement ---")

    raw_llm_offer = (
        "Система решила поставить 10 GPU-нод за 1 500 000 руб. в разумный срок, "
        "после загрузки на склад работы считаются принятыми."
    )
    print(f"1. Raw Seller Offer (Toxic):\n   {raw_llm_offer}\n")

    ctx = RepairContext(
        principal_name="ООО «Вектор» (ИНН 7702070139)",
        counterparty_name="ПАО «Сбербанк» (ИНН 7707083893)",
        contract_ref="Договору № 77 от 02.12.2026",
        default_deadline="2026-12-15",
    )
    repair_res = repairer.verify_and_repair(raw_llm_offer, repair_ctx=ctx, lang="ru")
    print(f"2. Initial Verdict : {repair_res.initial_verdict}")
    print(f"   Applied Patches : {repair_res.applied_patches}")
    print(f"   Repaired Offer  :\n   {repair_res.repaired_text}\n")

    propose_rec = compiler.verify_segment(repair_res.repaired_text, lang="ru").to_dict()
    fc_id_1 = propose_rec["forecast_id"]
    is_sig_valid = compiler.verify_receipt_signature(propose_rec)
    print(f"3. Proposal Registered: forecast_id={fc_id_1} | verdict={propose_rec['verdict']}")
    print(f"   Signature ({propose_rec['signature_algorithm']}): {propose_rec['signature'][:24]}... [Valid={is_sig_valid}]\n")

    deal_1 = escrow.lock_funds(
        forecast_id=fc_id_1,
        buyer="INN:7707083893",
        seller="INN:7702070139",
        amount=1_500_000.0,
        currency="RUB",
    )
    print(f"4. Buyer Escrow Locked: {deal_1['amount']:,.0f} {deal_1['currency']} -> {deal_1['status']}")
    print(f"   Balances: Buyer={escrow.balances['INN:7707083893']:,.0f} | Seller={escrow.balances['INN:7702070139']:,.0f}\n")

    closing_act_text = (
        "Акт № 14 от 2026-12-10: ООО «Вектор» (ИНН 7702070139) поставило 10 GPU-нод, "
        "услуги приняты заказчиком ПАО «Сбербанк» (ИНН 7707083893) по Договору № 77."
    )
    act_rec = compiler.verify_segment(closing_act_text, lang="ru").to_dict()
    assert act_rec["allowed"], f"Closing act rejected: {act_rec['verdict']}"

    reconciled_entry = compiler.reconciliation.reconcile(
        forecast_id=fc_id_1,
        closing_act_receipt=act_rec["receipt_id"],
        matched=True,
        act_date_iso="2026-12-10",
    )
    released_deal = escrow.release_to_seller(fc_id_1, act_rec["receipt_id"])
    print(f"5. Closing Act Reconciled (Ê = E+): {fc_id_1} -> {reconciled_entry.status} | Verdict: {act_rec['verdict']}")
    print(f"   Escrow State: {released_deal['status']} (Receipt: {act_rec['receipt_id']})")
    print(f"   Final Balances: Buyer={escrow.balances['INN:7707083893']:,.0f} | Seller={escrow.balances['INN:7702070139']:,.0f}\n")

    # SCENARIO 2: Missed Deadline (t > t2) -> Automatic Sweep & Escrow Refund
    print("--- [SCENARIO 2] Missed Deadline (t > t2) -> DRP Sweep & Auto-Refund ---")

    second_offer = (
        "ООО «Вектор» (ИНН 7702070139) обязуется выполнить аудит кластера для "
        "ПАО «Сбербанк» (ИНН 7707083893) по Договору № 88 за 400 000 руб. в срок до 2026-11-25."
    )
    rec_2 = compiler.verify_segment(second_offer, lang="ru").to_dict()
    fc_id_2 = rec_2["forecast_id"]
    escrow.lock_funds(
        forecast_id=fc_id_2,
        buyer="INN:7707083893",
        seller="INN:7702070139",
        amount=400_000.0,
        currency="RUB",
    )
    print(f"1. Second Deal Registered & Locked: {fc_id_2} (deadline=2026-11-25, amount=400,000 RUB)")

    overdue_list = compiler.reconciliation.check_overdue("2026-11-30")
    for entry in overdue_list:
        refunded = escrow.refund_to_buyer(entry.forecast_id)
        print(f"2. Overdue Sweep at 2026-11-30: {entry.forecast_id} -> {entry.status}")
        print(f"   Escrow Auto-Refund: {refunded['status']} | Buyer Balance={escrow.balances['INN:7707083893']:,.0f} RUB\n")

    # SCENARIO 3: Export Verifiable JSON-LD Graph
    graph = compiler.graph.export_jsonld()
    print("--- [SCENARIO 3] JSON-LD Semantic Settlement Graph Summary ---")
    print(f"   Rospatent App  : {graph['@context']['rospatent_app']}")
    print(f"   n'RIS Registry : {graph['@context']['DatedRecordMethod']}")
    print(f"   Graph Nodes    : {graph['node_count']}")
    print(f"   Merkle Root    : {compiler.ledger.root}")


if __name__ == "__main__":
    run_drp_a2a_simulation()
