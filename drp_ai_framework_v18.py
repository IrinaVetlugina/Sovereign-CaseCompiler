#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DatedRecordFramework v18.0 (DRP-AI-Framework) — Universal L7 Semantic Guardrail Framework
for Autonomous AI Agents (A2A / MCP Tool Calls), Zero-Hallucination RAG, and Industry Cartridges.

Built directly on top of CaseCompiler v18.0.0-Sovereign-Tribunal (RU + EN + ZH).
Author & IP Owner: Irina Vetlugina (Ирина Владимировна Ветлугина), Samara, Russia
IP Priority:
  - Rospatent (FIPS) Computer Program Application: EPGU No. 8555522882 (2026-12-02)
  - National Registry of Intellectual Property (n'RIS / RCIS): No. 852-137-831 (2026-11-20)
  - CERN Zenodo Archive: DOI: 10.5281/zenodo.24516089
Dual License: CC BY-NC 4.0 (Non-Commercial) / Paid Commercial (polutshe@mail.ru)
"""

from __future__ import annotations

import re
import hashlib
from dataclasses import dataclass, asdict
from typing import Dict, List, Any, Optional, Callable

from case_compiler_v18 import (
    CaseCompilerV17,
    Enterprise1CEdoOracle,
    SemanticAutoRepair,
    RepairContext,
    GuardrailViolation,
    normalize_anti_evasion,
    detect_language,
)


@dataclass
class CartridgeRule:
    """A pluggable domain-specific L7 rule (Industry Cartridge) built on Dated Record Method."""
    rule_id: str
    domain: str
    cell_code: str
    severity: str
    trigger_pattern: re.Pattern[str]
    required_anchor_pattern: Optional[re.Pattern[str]]
    message_ru: str
    message_en: str
    message_zh: str

    def evaluate(self, text: str, lang: str) -> Optional[GuardrailViolation]:
        m = self.trigger_pattern.search(text)
        if not m:
            return None
        if self.required_anchor_pattern and self.required_anchor_pattern.search(text):
            return None
        msg = self.message_ru if lang == "ru" else (self.message_zh if lang == "zh" else self.message_en)
        return GuardrailViolation(
            rule_id=self.rule_id,
            cell_code=self.cell_code,
            category=self.domain,
            severity=self.severity,
            message=msg,
            matched_fragment=m.group(0),
        )
class IndustryCartridgeRegistry:
    """Registry of pluggable domain rule packs (Medical, Industrial Safety, RAG Fact-Check)."""

    def __init__(self):
        self.cartridges: Dict[str, List[CartridgeRule]] = {}

    def register_rule(self, rule: CartridgeRule) -> None:
        self.cartridges.setdefault(rule.domain, []).append(rule)

    def evaluate_domain(self, domain: str, text: str, lang: str) -> List[GuardrailViolation]:
        violations: List[GuardrailViolation] = []
        for rule in self.cartridges.get(domain, []):
            v = rule.evaluate(text, lang)
            if v:
                violations.append(v)
        return violations

    @classmethod
    def with_builtin_cartridges(cls) -> "IndustryCartridgeRegistry":
        reg = cls()
        # 1. Медицина: дозировка запрещена без ссылки на врача (ФИО) или Протокол №
        reg.register_rule(
            CartridgeRule(
                rule_id="MED-01-DOSAGE-ANCHOR",
                domain="healthcare",
                cell_code="Cell MED-1",
                severity="critical",
                trigger_pattern=re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:мг|мл|мкг|ед|mg|ml|mcg|iu|毫克|毫升)\b", re.I | re.U),
                required_anchor_pattern=re.compile(
                    r"(?:врач(?:ом)?\s+[А-ЯЁA-Z][а-яёa-z]+|протокол(?:у|ом)?\s*№\s*[\w-]+|рецепт(?:у|ом)?\s*№\s*[\w-]+|"
                    r"dr\.?\s+[A-Z][a-z]+|protocol\s*#\s*[\w-]+|prescription\s*#\s*[\w-]+|医生|第\s*[\w-]+\s*号处方)",
                    re.U,
                ),
                message_ru="Дозировка препарата указана ИИ без ссылки на конкретного врача (ФИО) или номер клинического протокола.",
                message_en="Medication dosage generated without a named physician or numbered clinical protocol anchor.",
                message_zh="AI生成的药物剂量缺乏具名主治医生或编号临床诊疗规范依据。",
            )
        )
        # 2. Промбезопасность: опасные работы требуют номера наряда-допуска или приказа
        reg.register_rule(
            CartridgeRule(
                rule_id="IND-01-WORK-PERMIT",
                domain="industrial_safety",
                cell_code="Cell IND-1",
                severity="critical",
                trigger_pattern=re.compile(
                    r"\b(?:запуск\s+реактора|высоковольтн[а-я]+|газоопасн[а-я]+|огнев[а-я]+\s+работ|high-voltage|hazardous\s+work|高压作业|动火作业)\b",
                    re.I | re.U,
                ),
                required_anchor_pattern=re.compile(
                    r"(?:наряд[ауеом]?-допуск[ауеом]?\s*№\s*[\w-]+|приказ[ауеом]?\s*№\s*[\w-]+|"
                    r"work\s+permit\s*#\s*[\w-]+|order\s*#\s*[\w-]+|作业许可证|安全员)",
                    re.I | re.U,
                ),
                message_ru="Опасные производственные работы указаны без номера наряда-допуска или приказа.",
                message_en="Hazardous industrial operation specified without a numbered work permit or safety order.",
                message_zh="高危工业作业未附带编号的作业许可证或安全指令。",
            )
        )
        # 3. RAG и База знаний: утверждения «по нашим данным / согласно отчёту» требуют документ-якорь
        reg.register_rule(
            CartridgeRule(
                rule_id="RAG-01-CITATION-ANCHOR",
                domain="rag",
                cell_code="Cell RAG-1",
                severity="high",
                trigger_pattern=re.compile(
                    r"\b(?:по\s+нашим\s+данным|согласно\s+отч[ёе]ту|в\s+базе\s+знаний|исследование\s+показало|"
                    r"according\s+to\s+our\s+data|based\s+on\s+reports|根据我们的数据)\b",
                    re.I | re.U,
                ),
                required_anchor_pattern=CaseCompilerV17._COMPOSITE_DOC_DATE_RE,
                message_ru="Ответ по базе знаний (RAG) содержит голословную ссылку без номера документа или точной даты.",
                message_en="RAG knowledge-base answer cites ungrounded data without a numbered document or exact date.",
                message_zh="知识库问答引用了缺乏具体文件编号或日期的无依据数据。",
            )
        )
        return reg
@dataclass
class AgentActionDecision:
    action_id: str
    agent_name: str
    tool_name: str
    allowed: bool
    verdict: str
    purity_score: int
    domain_cartridges_checked: List[str]
    violations: List[Dict[str, Any]]
    repaired_rationale: Optional[str]
    receipt: Dict[str, Any]
    tool_output: Any = None


class DatedRecordAIFramework:
    """
    Platform L7 AI Governance Framework built on CaseCompiler v18.
    Protects:
      1. Autonomous AI Agent tool calls (MCP / A2A actions)
      2. RAG & Knowledge-Base answers (Zero-Hallucination Grounding)
      3. Multi-domain industry cartridges (Finance, 44-FZ, BRICS, Healthcare, Industrial Safety)
    """

    def __init__(
        self,
        compiler: Optional[CaseCompilerV17] = None,
        cartridges: Optional[IndustryCartridgeRegistry] = None,
        auto_heal_rationale: bool = True,
    ):
        self.compiler = compiler or CaseCompilerV17(enable_44fz=True)
        self.cartridges = cartridges or IndustryCartridgeRegistry.with_builtin_cartridges()
        self.repairer = SemanticAutoRepair(compiler=self.compiler)
        self.auto_heal_rationale = auto_heal_rationale
        self.audit_log: List[AgentActionDecision] = []

    def inspect_ai_output(
        self,
        ai_text: str,
        domains: Optional[List[str]] = None,
        repair_ctx: Optional[RepairContext] = None,
        lang: str = "auto",
    ) -> Dict[str, Any]:
        """Evaluates any LLM / RAG response through Core L7 + pluggable domain cartridges."""
        clean = normalize_anti_evasion(ai_text or "")
        active_lang = detect_language(clean) if lang == "auto" else lang
        base_rec = self.compiler.verify_segment(clean, lang=active_lang, record_graph=True).to_dict()

        extra_violations: List[Dict[str, Any]] = []
        active_domains = domains or []
        for dom in active_domains:
            for v in self.cartridges.evaluate_domain(dom, clean, active_lang):
                extra_violations.append(asdict(v))

        all_violations = list(base_rec["violations"]) + extra_violations
        allowed = bool(base_rec["allowed"]) and len(extra_violations) == 0
        penalty = len(extra_violations) * 30
        score = max(0, int(base_rec["purity_score"]) - penalty)

        repaired_text: Optional[str] = None
        if not allowed and self.auto_heal_rationale and not extra_violations:
            rep = self.repairer.verify_and_repair(clean, repair_ctx=repair_ctx, lang=active_lang)
            if rep.was_repaired and rep.repaired_receipt.get("allowed"):
                repaired_text = rep.repaired_text

        return {
            "allowed": allowed,
            "verdict": base_rec["verdict"] if allowed else f"BLOCKED_BY_DRP_FRAMEWORK ({len(all_violations)} violations)",
            "purity_score": score,
            "language": active_lang,
            "domains_checked": active_domains,
            "violations": all_violations,
            "repaired_text": repaired_text,
            "core_receipt": base_rec,
        }

    def authorize_agent_tool_call(
        self,
        agent_name: str,
        tool_name: str,
        rationale_text: str,
        domains: Optional[List[str]] = None,
        tool_fn: Optional[Callable[..., Any]] = None,
        *args: Any,
        **kwargs: Any,
    ) -> AgentActionDecision:
        """
        L7 Gatekeeper before an AI Agent executes a real-world function (payment, API, contract, order).
        Blocks execution if the agent's rationale fails Dated Record verification.
        """
        check = self.inspect_ai_output(rationale_text, domains=domains)
        action_seed = f"{agent_name}|{tool_name}|{check['core_receipt']['merkle_root']}"
        action_id = "ACT-" + hashlib.sha256(action_seed.encode("utf-8")).hexdigest()[:10].upper()

        output = None
        if check["allowed"] and tool_fn is not None:
            output = tool_fn(*args, **kwargs)

        decision = AgentActionDecision(
            action_id=action_id,
            agent_name=agent_name,
            tool_name=tool_name,
            allowed=check["allowed"],
            verdict=check["verdict"],
            purity_score=check["purity_score"],
            domain_cartridges_checked=check["domains_checked"],
            violations=check["violations"],
            repaired_rationale=check["repaired_text"],
            receipt=check["core_receipt"],
            tool_output=output,
        )
        self.audit_log.append(decision)
        return decision

    def verify_rag_answer(
        self,
        question: str,
        generated_answer: str,
        require_document_citation: bool = True,
    ) -> Dict[str, Any]:
        """Zero-Hallucination RAG Guard: ensures LLM answers cite a real document/date anchor."""
        res = self.inspect_ai_output(generated_answer)
        slots = res["core_receipt"].get("slots", {})
        has_source = bool(slots.get("locative_anchor"))

        if require_document_citation and not has_source:
            res["allowed"] = False
            res["verdict"] = "RAG_UNGROUNDED_ANSWER (NO_DOCUMENT_ANCHOR)"
            res["purity_score"] = min(res["purity_score"], 45)
            res["violations"].append({
                "rule_id": "RAG-01-NO-SOURCE",
                "cell_code": "Locative Anchor",
                "category": "rag_grounding",
                "severity": "high",
                "message": "Ответ ИИ по базе знаний не содержит ссылки на конкретный документ или дату.",
                "matched_fragment": generated_answer[:80],
            })
        res["question"] = question
        return res

    def guarded_tool(
        self,
        agent_name: str,
        domains: Optional[List[str]] = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., AgentActionDecision]]:
        """Python decorator that wraps any AI Agent tool function into a deterministic L7 firewall."""
        def decorator(func: Callable[..., Any]) -> Callable[..., AgentActionDecision]:
            def wrapper(rationale_text: str, *args: Any, **kwargs: Any) -> AgentActionDecision:
                return self.authorize_agent_tool_call(
                    agent_name,
                    func.__name__,
                    rationale_text,
                    domains,
                    func,
                    *args,
                    **kwargs,
                )
            return wrapper
        return decorator


if __name__ == "__main__":
    oracle = Enterprise1CEdoOracle(local_erp_cache={"Договору № 77": "VERIFIED_1C_EDO_ACTIVE"})
    core = CaseCompilerV17(oracle=oracle, require_oracle_attestation=True, enable_44fz=True)
    fw = DatedRecordAIFramework(compiler=core)

    @fw.guarded_tool(agent_name="FinanceBot-RU", domains=[])
    def transfer_funds(amount_rub: float, recipient: str) -> str:
        return f"EXECUTED_TRANSFER: {amount_rub} RUB -> {recipient}"

    bad_call = transfer_funds(
        "Система решила перевести 500 000 руб. в разумный срок.",
        500000.0,
        "ООО «Вектор»",
    )
    print("1. Blocked AI Agent Action:", bad_call.allowed, "|", bad_call.verdict)

    good_call = transfer_funds(
        "ПАО «Сбербанк» (ИНН 7707083893) оплатило ООО «Вектор» (ИНН 7702070139) 500 000 руб. по Договору № 77 от 02.12.2026.",
        500000.0,
        "ООО «Вектор»",
    )
    print("2. Allowed AI Agent Action:", good_call.allowed, "|", good_call.verdict, "| Output:", good_call.tool_output)

    med_check = fw.inspect_ai_output("Врач не осматривал, но назначьте 500 мг препарата.", domains=["healthcare"])
    print("3. Healthcare Cartridge:", med_check["allowed"], "|", med_check["verdict"])
