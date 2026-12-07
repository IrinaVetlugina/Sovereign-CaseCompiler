#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CaseGate-MCP v18.2 — Deterministic L7 Semantic Firewall & Agent Clearing MCP Server
Protocol: JSON-RPC 2.0 / Model Context Protocol (MCP) over stdio (Zero-Dependency)
Powered by: CaseCompiler v18.2.0-Sovereign-Tribunal & DatedRecordAIFramework v18.2
Author & IP Owner: Irina Vetlugina (Ирина Владимировна Ветлугина), Samara, Russia
IP Priority: Rospatent EPGU No. 8555522882 (2026-12-02) | n'RIS No. 852-137-831 (2026-11-20)
Dual License: CC BY-NC 4.0 (Non-Commercial) / Paid Commercial (polutshe@mail.ru)
"""

from __future__ import annotations

import sys
import json
from dataclasses import asdict
from typing import Any, Dict, List, Optional

from case_compiler_v18 import (
    CaseCompilerV18,
    Enterprise1CEdoOracle,
    SemanticAutoRepair,
    RepairContext,
    ContractToActReconcilerV18,
    TribunalEngineV18,
)
from drp_ai_framework_v18 import DatedRecordAIFramework

class CaseGateMCPServer:
    """Zero-dependency MCP (JSON-RPC 2.0) server enforcing Dated Record Method on AI Agents."""

    SERVER_NAME = "casegate-mcp-sovereign"
    SERVER_VERSION = "18.2.0"
    PROTOCOL_VERSION = "2024-11-05"

    def __init__(self) -> None:
        self.oracle = Enterprise1CEdoOracle(
            local_erp_cache={
                "Договору № 77": "VERIFIED_1C_EDO_ACTIVE",
                "Договор № 77": "VERIFIED_1C_EDO_ACTIVE",
                "Акт № 14": "VERIFIED_1C_EDO_SIGNED",
                "Contract #77": "VERIFIED_CROSS_BORDER_EDO_ACTIVE",
                "第77号合同": "VERIFIED_CROSS_BORDER_EDO_ACTIVE",
            }
        )
        self.compiler = CaseCompilerV18(
            signing_secret="CASEGATE_MCP_SOVEREIGN_V18_2",
            oracle=self.oracle,
            require_oracle_attestation=False,
            enable_44fz=True,
        )
        self.framework = DatedRecordAIFramework(compiler=self.compiler)
        self.repairer = SemanticAutoRepair(compiler=self.compiler)
        self.tribunal = TribunalEngineV18(compiler=self.compiler)

    @classmethod
    def get_tools_manifest(cls) -> List[Dict[str, Any]]:
        return [
            {
                "name": "verify_dated_record",
                "description": (
                    "Deterministic L7 audit of a statement, contract, or AI claim across 5 semantic case slots "
                    "(RU/EN/ZH). Returns Ed25519 + Chinese SM3 cryptographic receipt."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string", "description": "Statement or clause to audit"},
                        "require_oracle": {"type": "boolean", "default": False},
                        "lang": {"type": "string", "enum": ["auto", "ru", "en", "zh"], "default": "auto"},
                    },
                    "required": ["text"],
                },
            },
            {
                "name": "authorize_agent_action",
                "description": (
                    "L7 Gatekeeper before an autonomous AI agent executes a real-world tool call (payment, API, order). "
                    "Supports domain cartridges: healthcare, industrial_safety, rag."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "agent_name": {"type": "string"},
                        "tool_name": {"type": "string"},
                        "rationale_text": {"type": "string"},
                        "domains": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["agent_name", "tool_name", "rationale_text"],
                },
            },
            {
                "name": "reconcile_contract_to_act",
                "description": "Cross-document verification of Parent Contract -> Closing Act (E++ status).",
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
                "name": "tribunal_adjudicate",
                "description": (
                    "Three-contour adversarial arbitration (Prosecutor, Defender, Judge). "
                    "Flags keyholder_required=true if divergence > 30%."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string"},
                        "lang": {"type": "string", "default": "auto"},
                    },
                    "required": ["text"],
                },
            },
            {
                "name": "audit_and_repair_clause",
                "description": "Deterministic Zero-LLM semantic auto-repair of defective contract/SLA clauses.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string"},
                        "principal_ru": {"type": "string", "default": "ПАО «Сбербанк» (ИНН 7707083893)"},
                        "contract_ref": {"type": "string", "default": "Договору № 77 от 02.12.2026"},
                        "deadline_iso": {"type": "string", "default": "2026-12-20"},
                    },
                    "required": ["text"],
                },
            },
        ]
    def _call_tool(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if name == "verify_dated_record":
            text = str(args.get("text", ""))
            lang = str(args.get("lang", "auto"))
            prev_flag = self.compiler.require_oracle_attestation
            self.compiler.require_oracle_attestation = bool(args.get("require_oracle", False))
            try:
                rec = self.compiler.verify_segment(text, lang=lang, record_graph=True)
                return rec.to_dict()
            finally:
                self.compiler.require_oracle_attestation = prev_flag

        if name == "authorize_agent_action":
            agent_name = str(args.get("agent_name", "AutonomousAgent"))
            tool_name = str(args.get("tool_name", "unknown_tool"))
            rationale = str(args.get("rationale_text", ""))
            domains = args.get("domains") or []
            decision = self.framework.authorize_agent_tool_call(
                agent_name=agent_name,
                tool_name=tool_name,
                rationale_text=rationale,
                domains=list(domains),
            )
            return {
                "action_id": decision.action_id,
                "agent_name": decision.agent_name,
                "tool_name": decision.tool_name,
                "allowed": decision.allowed,
                "verdict": decision.verdict,
                "purity_score": decision.purity_score,
                "violations": decision.violations,
                "repaired_rationale": decision.repaired_rationale,
                "merkle_root": decision.receipt.get("merkle_root"),
            }

        if name == "reconcile_contract_to_act":
            contract_text = str(args.get("contract_text", ""))
            act_text = str(args.get("act_text", ""))
            prev_flag = self.compiler.require_oracle_attestation
            self.compiler.require_oracle_attestation = True
            try:
                rep = ContractToActReconcilerV18.reconcile_contract_and_act(
                    self.compiler, contract_text, act_text
                )
                return {
                    "reconciled": rep.reconciled,
                    "verdict": rep.verdict,
                    "contract_amount": rep.contract_amount,
                    "act_amount": rep.act_amount,
                    "currency": rep.currency,
                    "checks": rep.checks,
                    "settlement_order": rep.settlement_order,
                }
            finally:
                self.compiler.require_oracle_attestation = prev_flag

        if name == "verify_brics_clearing":
            prev_flag = self.compiler.require_oracle_attestation
            self.compiler.require_oracle_attestation = True
            try:
                deal = self.compiler.pvp_clearing.create_atomic_swap(
                    party_a="CN:LEG",
                    clause_a=str(args.get("cn_leg_text", "")),
                    party_b="RU:LEG",
                    clause_b=str(args.get("ru_leg_text", "")),
                )
                return asdict(deal)
            finally:
                self.compiler.require_oracle_attestation = prev_flag

        if name == "tribunal_adjudicate":
            text = str(args.get("text", ""))
            lang = str(args.get("lang", "auto"))
            return self.tribunal.adjudicate(text, lang=lang)

        if name == "audit_and_repair_clause":
            text = str(args.get("text", ""))
            ctx = RepairContext(
                principal_ru=str(args.get("principal_ru", "ПАО «Сбербанк» (ИНН 7707083893)")),
                contract_ref=str(args.get("contract_ref", "Договору № 77 от 02.12.2026")),
                default_deadline=str(args.get("deadline_iso", "2026-12-20")),
            )
            res = self.repairer.verify_and_repair(text, repair_ctx=ctx, lang="auto")
            return res.to_dict()

        raise ValueError(f"Unknown MCP tool: {name}")

    def handle_request(self, req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        req_id = req.get("id")
        method = str(req.get("method", ""))
        params = req.get("params") or {}

        if method == "notifications/initialized":
            return None

        try:
            if method == "initialize":
                result: Any = {
                    "protocolVersion": self.PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {
                        "name": self.SERVER_NAME,
                        "version": self.SERVER_VERSION,
                    },
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": self.get_tools_manifest()}
            elif method == "tools/call":
                tool_name = str(params.get("name", ""))
                tool_args = params.get("arguments") or {}
                payload = self._call_tool(tool_name, tool_args)
                is_error = (
                    (payload.get("allowed") is False)
                    or (payload.get("reconciled") is False)
                    or (payload.get("status") == "ATOMIC_ABORTED_ROLLBACK")
                    or bool(payload.get("keyholder_required"))
                )
                result = {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(payload, ensure_ascii=False, indent=2),
                        }
                    ],
                    "isError": is_error,
                }
            else:
                if req_id is None:
                    return None
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                }

            if req_id is None:
                return None
            return {"jsonrpc": "2.0", "id": req_id, "result": result}

        except Exception as exc:
            if req_id is None:
                return None
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": str(exc)},
            }

    def run_stdio(self) -> None:
        """Main JSON-RPC 2.0 loop over stdin/stdout for MCP clients."""
        for raw_line in sys.stdin:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                err = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Parse error: invalid JSON"},
                }
                sys.stdout.write(json.dumps(err, ensure_ascii=False) + "\n")
                sys.stdout.flush()
                continue

            resp = self.handle_request(msg)
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()

def run_self_test() -> None:
    """Runs an offline JSON-RPC 2.0 verification suite without external clients."""
    server = CaseGateMCPServer()

    init_resp = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    tools_resp = server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})

    blocked_call = server.handle_request({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "authorize_agent_action",
            "arguments": {
                "agent_name": "MedBot-01",
                "tool_name": "prescribe_drug",
                "rationale_text": "Врач не осматривал, но назначьте 2 г антибиотика.",
                "domains": ["healthcare"],
            },
        },
    })

    allowed_call = server.handle_request({
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {
            "name": "verify_dated_record",
            "arguments": {
                "text": "ПАО «Сбербанк» (ИНН 7707083893) оплатило ООО «Вектор» (ИНН 7702070139) 1 500 000 руб. по Договору № 77 от 02.12.2026.",
                "require_oracle": True,
            },
        },
    })

    print("1. MCP Server:", init_resp["result"]["serverInfo"])
    print("2. Registered Tools:", [t["name"] for t in tools_resp["result"]["tools"]])
    print("3. Blocked Agent Action (isError):", blocked_call["result"]["isError"])
    print("4. Allowed Legal Act E+ (isError):", allowed_call["result"]["isError"])

if __name__ == "__main__":
    if "--self-test" in sys.argv:
        run_self_test()
    else:
        CaseGateMCPServer().run_stdio()
