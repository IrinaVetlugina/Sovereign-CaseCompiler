#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mcp_server_v18.py — Zero-Dependency Model Context Protocol (MCP / JSON-RPC 2.0 stdio) Server
Exposes CaseCompiler v18.2.0-Sovereign-Tribunal & DatedRecordAIFramework as native L7 Guardrail tools.
Author & IP Owner: Irina Vetlugina (Samara, Russia) | Rospatent EPGU No. 8555522882 | n'RIS No. 852-137-831
"""
from __future__ import annotations

import sys
import json
from dataclasses import asdict
from typing import Dict, Any

from case_compiler_v18 import (
    CaseCompilerV18,
    Enterprise1CEdoOracle,
    SemanticAutoRepair,
    RepairContext,
    ContractToActReconcilerV18,
    TribunalEngineV18,
)
from drp_ai_framework_v18 import DatedRecordAIFramework

ORACLE = Enterprise1CEdoOracle(
    local_erp_cache={
        "Договору № 77": "VERIFIED_1C_EDO_ACTIVE",
        "Договор № 77": "VERIFIED_1C_EDO_ACTIVE",
        "Акт № 14": "VERIFIED_1C_EDO_SIGNED",
        "Contract #77": "VERIFIED_CROSS_BORDER_EDO_ACTIVE",
        "第77号合同": "VERIFIED_CROSS_BORDER_EDO_ACTIVE",
    }
)
COMPILER = CaseCompilerV18(oracle=ORACLE, require_oracle_attestation=False, enable_44fz=True)
REPAIRER = SemanticAutoRepair(compiler=COMPILER)
AI_FW = DatedRecordAIFramework(compiler=COMPILER)
TRIBUNAL = TribunalEngineV18(compiler=COMPILER)

DEFAULT_REPAIR_CTX = RepairContext(
    principal_name="ПАО «Сбербанк» (ИНН 7707083893)",
    contract_ref="Договору № 77 от 02.12.2026",
    default_deadline="2026-12-20",
)

TOOLS_SCHEMA = [
    {
        "name": "verify_and_repair_record",
        "description": "Deterministic L7 verification and Zero-LLM auto-repair for contracts, 44-FZ procurement, and financial records (RU + EN + ZH).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Contract clause or financial statement to verify"},
                "auto_repair": {"type": "boolean", "default": True},
            },
            "required": ["text"],
        },
    },
    {
        "name": "guard_agent_action",
        "description": "L7 Firewall for autonomous AI Agent actions and RAG answers with industry cartridges (healthcare, industrial_safety, rag).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ai_text": {"type": "string", "description": "Proposed AI Agent action rationale or RAG response"},
                "domains": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional cartridges: healthcare, industrial_safety, rag",
                },
            },
            "required": ["ai_text"],
        },
    },
    {
        "name": "verify_brics_clearing",
        "description": "Atomic PvP cross-border clearing verification (Russia INN + China USCC + SM3 crypto seal).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ru_leg_text": {"type": "string"},
                "cn_leg_text": {"type": "string"},
            },
            "required": ["ru_leg_text", "cn_leg_text"],
        },
    },
    {
        "name": "reconcile_contract_and_act",
        "description": "Cross-document consistency verification across Parent Contract -> Closing Act (E++).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "contract_text": {"type": "string"},
                "act_text": {"type": "string"},
            },
            "required": ["contract_text", "act_text"],
        },
    },
    {
        "name": "tribunal_adjudicate",
        "description": "Three-contour adversarial arbitration (Prosecutor, Defender, Judge) for two-layer clauses with Keyholder escalation (>30%).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
            },
            "required": ["text"],
        },
    },
]


def handle_tool_call(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "verify_and_repair_record":
        raw_text = str(args.get("text", ""))
        auto_repair = bool(args.get("auto_repair", True))
        if auto_repair:
            rep = REPAIRER.verify_and_repair(raw_text, repair_ctx=DEFAULT_REPAIR_CTX, lang="auto")
            return {
                "was_repaired": rep.was_repaired,
                "applied_patches": rep.applied_patches,
                "repaired_text": rep.repaired_text,
                "receipt": rep.repaired_receipt if rep.was_repaired else rep.initial_receipt,
            }
        rec = COMPILER.verify_segment(raw_text, lang="auto").to_dict()
        return {
            "was_repaired": False,
            "applied_patches": [],
            "repaired_text": raw_text,
            "receipt": rec,
        }

    if name == "guard_agent_action":
        return AI_FW.inspect_ai_output(
            ai_text=str(args.get("ai_text", "")),
            domains=list(args.get("domains", [])),
            repair_ctx=DEFAULT_REPAIR_CTX,
        )

    if name == "verify_brics_clearing":
        prev_oracle_flag = COMPILER.require_oracle_attestation
        COMPILER.require_oracle_attestation = True
        try:
            deal = COMPILER.pvp_clearing.create_atomic_swap(
                party_a="CN:LEG",
                clause_a=str(args.get("cn_leg_text", "")),
                party_b="RU:LEG",
                clause_b=str(args.get("ru_leg_text", "")),
            )
            return asdict(deal)
        finally:
            COMPILER.require_oracle_attestation = prev_oracle_flag

    if name == "reconcile_contract_and_act":
        prev_oracle_flag = COMPILER.require_oracle_attestation
        COMPILER.require_oracle_attestation = True
        try:
            rep = ContractToActReconcilerV18.reconcile_contract_and_act(
                compiler=COMPILER,
                contract_text=str(args.get("contract_text", "")),
                act_text=str(args.get("act_text", "")),
            )
            return asdict(rep)
        finally:
            COMPILER.require_oracle_attestation = prev_oracle_flag

    if name == "tribunal_adjudicate":
        return TRIBUNAL.adjudicate(str(args.get("text", "")))

    raise ValueError(f"Unknown MCP tool: {name}")


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req_id = None
        try:
            req = json.loads(line)
            req_id = req.get("id")
            method = req.get("method", "")
            params = req.get("params") or {}

            if method == "initialize":
                result: Dict[str, Any] = {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "case-compiler-v18-mcp", "version": "18.2.0"},
                }
            elif method == "notifications/initialized":
                continue
            elif method == "tools/list":
                result = {"tools": TOOLS_SCHEMA}
            elif method == "tools/call":
                tool_out = handle_tool_call(params.get("name", ""), params.get("arguments") or {})
                result = {"content": [{"type": "text", "text": json.dumps(tool_out, ensure_ascii=False, indent=2)}]}
            else:
                result = {}

            if req_id is not None:
                response = {"jsonrpc": "2.0", "id": req_id, "result": result}
                sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
                sys.stdout.flush()

        except Exception as exc:
            if req_id is not None:
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32603, "message": str(exc)},
                }
                sys.stdout.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()


if __name__ == "__main__":
    main()
