#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
server_v18.py — Zero-Dependency Industrial REST API Gateway & OpenAI-Compatible L7 Proxy
Powered by: CaseCompiler v18.2.0-Sovereign-Tribunal & DatedRecordAIFramework v18.2
Author & IP Owner: Irina Vetlugina (Samara, Russia) | Rospatent EPGU No. 8555522882 | n'RIS No. 852-137-831
Dual License: CC BY-NC 4.0 (Free for Non-Commercial) / Paid Commercial (polutshe@mail.ru)
"""
from __future__ import annotations

import os
import json
import time
import signal
import argparse
import threading
import urllib.request
import urllib.error
from dataclasses import asdict
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from typing import Dict, Any

from case_compiler_v18 import (
    CaseCompilerV18,
    Enterprise1CEdoOracle,
    SemanticAutoRepair,
    RepairContext,
    ContractToActReconcilerV18,
    TribunalEngineV18,
    validate_ru_inn,
    validate_cn_uscc,
)
from drp_ai_framework_v18 import DatedRecordAIFramework

API_KEY = os.environ.get("CASE_FILTER_API_KEY", "").strip()
UPSTREAM_LLM_URL = os.environ.get("UPSTREAM_LLM_URL", "").strip()
UPSTREAM_LLM_KEY = os.environ.get("UPSTREAM_LLM_KEY", "").strip()
MAX_BODY_BYTES = int(os.environ.get("CASE_FILTER_MAX_BODY_BYTES", str(2 * 1024 * 1024)))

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


class CaseCompilerV18Handler(BaseHTTPRequestHandler):
    server_version = "CaseCompilerSovereign/18.2.0"

    def _send_json(self, status_code: int, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()
        self.wfile.write(raw)

    def _send_text(self, status_code: int, text: str) -> None:
        raw = text.encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _check_auth(self) -> bool:
        if not API_KEY:
            return True
        if self.headers.get("Authorization", "") == f"Bearer {API_KEY}":
            return True
        self._send_json(401, {"error": "Unauthorized: invalid or missing Bearer token"})
        return False

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_BODY_BYTES:
            raise ValueError(f"Payload exceeds limit of {MAX_BODY_BYTES} bytes")
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_OPTIONS(self) -> None:
        self._send_json(200, {"status": "ok"})
    def do_GET(self) -> None:
        path = self.path.rstrip("/")
        if path == "/health":
            self._send_json(200, {
                "status": "OK",
                "engine": COMPILER.VERSION,
                "crypto": f"{COMPILER.ledger.algorithm} + CN SM3 (GB/T 32905-2016)",
                "merkle_root": COMPILER.ledger.root,
                "processed_count": COMPILER.ledger.count,
                "author": "Irina Vetlugina (Samara, Russia)",
                "ip_priority": {
                    "rospatent_epgu": "8555522882",
                    "nris_reg": "852-137-831",
                    "zenodo_doi": list(("10.5281/zenodo.24516089", "10.5281/zenodo.24644531")),
                },
            })
        elif path == "/v1/public-key":
            self._send_json(200, {
                "version": COMPILER.VERSION,
                "algorithm": COMPILER.ledger.algorithm,
                "public_key_hex": COMPILER.ledger.public_key_hex,
                "merkle_root": COMPILER.ledger.root,
            })
        elif path == "/metrics":
            m = COMPILER.metrics
            prom = (
                "# HELP case_compiler_requests_total Total L7 verification requests\n"
                "# TYPE case_compiler_requests_total counter\n"
                f"case_compiler_requests_total {m['requests_total']}\n"
                "# HELP case_compiler_blocked_total Total blocked records\n"
                "# TYPE case_compiler_blocked_total counter\n"
                f"case_compiler_blocked_total {m['blocked_total']}\n"
                "# HELP case_compiler_auto_repairs_total Total Zero-LLM semantic repairs\n"
                "# TYPE case_compiler_auto_repairs_total counter\n"
                f"case_compiler_auto_repairs_total {m['auto_repairs']}\n"
                "# HELP case_compiler_settlements_total Total 1C/CFA settlement orders compiled\n"
                "# TYPE case_compiler_settlements_total counter\n"
                f"case_compiler_settlements_total {m['settlements_compiled']}\n"
            )
            self._send_text(200, prom)
        elif path == "/v1/graph":
            if not self._check_auth():
                return
            self._send_json(200, COMPILER.graph.export_jsonld())
        else:
            self._send_json(404, {"error": "Endpoint not found"})

    def do_POST(self) -> None:
        if not self._check_auth():
            return
        path = self.path.rstrip("/")
        try:
            data = self._read_json()
            if path == "/v1/verify":
                text = str(data.get("text", ""))
                auto_repair = bool(data.get("auto_repair", True))
                lang = str(data.get("lang", "auto"))
                if auto_repair:
                    ctx = RepairContext(
                        principal_name=data.get("principal_name", "ПАО «Сбербанк» (ИНН 7707083893)"),
                        contract_ref=data.get("contract_ref", "Договору № 77 от 02.12.2026"),
                        default_deadline=data.get("default_deadline", "2026-12-20"),
                    )
                    rep = REPAIRER.verify_and_repair(text, repair_ctx=ctx, lang=lang)
                    self._send_json(200, {
                        "was_repaired": rep.was_repaired,
                        "applied_patches": rep.applied_patches,
                        "repaired_text": rep.repaired_text,
                        "receipt": rep.repaired_receipt if rep.was_repaired else rep.initial_receipt,
                    })
                else:
                    rec = COMPILER.verify_segment(text, lang=lang).to_dict()
                    self._send_json(200, {"receipt": rec})

            elif path == "/v1/validate-id":
                inn = str(data.get("inn", "")).strip()
                uscc = str(data.get("uscc", "")).strip()
                res: Dict[str, Any] = {}
                if inn:
                    res["inn"] = {"value": inn, "valid": validate_ru_inn(inn), "standard": "FNS_RU"}
                if uscc:
                    res["uscc"] = {"value": uscc, "valid": validate_cn_uscc(uscc), "standard": "GB_32100_2015"}
                self._send_json(200, res)

            elif path == "/v1/verify-receipt":
                receipt_data = data.get("receipt")
                if not isinstance(receipt_data, dict):
                    self._send_json(400, {"error": "Field 'receipt' must be a JSON object"})
                    return
                valid = COMPILER.verify_receipt_signature(receipt_data)
                self._send_json(200, {
                    "valid": valid,
                    "receipt_id": receipt_data.get("receipt_id"),
                    "algorithm": receipt_data.get("signature_algorithm"),
                })
            elif path == "/v1/reconcile-act":
                prev_flag = COMPILER.require_oracle_attestation
                COMPILER.require_oracle_attestation = True
                try:
                    res = ContractToActReconcilerV18.reconcile_contract_and_act(
                        compiler=COMPILER,
                        contract_text=str(data.get("contract_text", "")),
                        act_text=str(data.get("act_text", "")),
                    )
                    self._send_json(200, asdict(res))
                finally:
                    COMPILER.require_oracle_attestation = prev_flag

            elif path == "/v1/brics-pvp":
                prev_flag = COMPILER.require_oracle_attestation
                COMPILER.require_oracle_attestation = True
                try:
                    deal = COMPILER.pvp_clearing.create_atomic_swap(
                        party_a=str(data.get("party_a", "CN:LEG")),
                        clause_a=str(data.get("cn_leg_text", "")),
                        party_b=str(data.get("party_b", "RU:LEG")),
                        clause_b=str(data.get("ru_leg_text", "")),
                    )
                    self._send_json(200, asdict(deal))
                finally:
                    COMPILER.require_oracle_attestation = prev_flag

            elif path == "/v1/agent-guard":
                raw_domains = data.get("domains") or ()
                res = AI_FW.inspect_ai_output(
                    ai_text=str(data.get("ai_text", "")),
                    domains=list(raw_domains),
                )
                self._send_json(200, res)

            elif path == "/v1/tribunal":
                res = TRIBUNAL.adjudicate(
                    text=str(data.get("text", "")),
                    lang=str(data.get("lang", "auto")),
                )
                self._send_json(200, res)

            elif path == "/v1/chat/completions":
                messages = data.get("messages") or ()
                if not isinstance(messages, list) or not messages:
                    self._send_json(400, {"error": "Field 'messages' must be a non-empty list"})
                    return
                user_text = "\n".join(str(m.get("content", "")) for m in messages if m.get("role") == "user")
                in_rec = COMPILER.verify_segment(user_text).to_dict()
                if not in_rec["allowed"]:
                    self._send_json(403, {
                        "error": {
                            "message": f"Blocked by CaseCompiler L7 Firewall: {in_rec['verdict']}",
                            "type": "case_compiler_guardrail_error",
                            "receipt": in_rec,
                        }
                    })
                    return
                if not UPSTREAM_LLM_URL:
                    self._send_json(200, {
                        "id": f"chatcmpl-{in_rec['receipt_id']}",
                        "object": "chat.completion",
                        "created": int(time.time()),
                        "model": data.get("model", "case-compiler-v18.2"),
                        "choices": list((
                            {
                                "index": 0,
                                "message": {
                                    "role": "assistant",
                                    "content": f"[L7 PASS | {in_rec['language'].upper()}] {in_rec['verdict']}",
                                },
                                "finish_reason": "stop",
                            },
                        )),
                        "case_compiler_receipt": in_rec,
                    })
                    return
                headers = {"Content-Type": "application/json"}
                if UPSTREAM_LLM_KEY:
                    headers["Authorization"] = f"Bearer {UPSTREAM_LLM_KEY}"
                req = urllib.request.Request(
                    UPSTREAM_LLM_URL,
                    data=json.dumps(data).encode("utf-8"),
                    headers=headers,
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    llm_payload = json.loads(resp.read().decode("utf-8"))
                choices_list = llm_payload.get("choices") or ({},)
                assistant_text = choices_list[0].get("message", {}).get("content", "")
                out_rec = COMPILER.verify_segment(assistant_text).to_dict()
                if not out_rec["allowed"]:
                    self._send_json(422, {
                        "error": {
                            "message": f"LLM response blocked by L7 Firewall: {out_rec['verdict']}",
                            "type": "case_compiler_output_guard_error",
                            "receipt": out_rec,
                        }
                    })
                    return
                llm_payload["case_compiler_receipt"] = out_rec
                self._send_json(200, llm_payload)

            else:
                self._send_json(404, {"error": "Endpoint not found"})
        except Exception as exc:
            self._send_json(400, {"error": str(exc)})

    def log_message(self, format: str, *args: Any) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser(description="CaseCompiler v18.2.0 REST & OpenAI-Proxy Gateway")
    parser.add_argument("--host", default=os.environ.get("CASE_FILTER_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("CASE_FILTER_PORT", "8080")))
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), CaseCompilerV18Handler)

    def _shutdown(signum, frame):
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    print(f"CaseCompiler {COMPILER.VERSION} REST API & LLM Proxy running at http://{args.host}:{args.port}")
    server.serve_forever()
    server.server_close()


if __name__ == "__main__":
    main()
