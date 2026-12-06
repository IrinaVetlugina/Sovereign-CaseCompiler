# CaseCompiler v18.2.0-Sovereign-Tribunal (RU + EN + ZH)
**The Dated Record Method — Zero-LLM Deterministic L7 Semantic Compiler, 1C/EDO/FNS/USCC Reality Oracle (`E+` / `E++`), BRICS Atomic PvP Clearing (`SM3 + Ed25519`), Three-Contour Adversarial Tribunal, AI Agent Firewall (MCP / RAG) & Lean 4 Formal Verification**

**Метод датированной записи — Детерминированный (`Zero-LLM`) L7-семантический компилятор, Оракул Реальности 1С/ЭДО/ФНС/USCC (`E+` / `E++`), атомарный клиринг БРИКС (`SM3 + Ed25519`), Состязательный Трибунал трёх контуров, L7-файрвол для ИИ-агентов (MCP / RAG) и формальная верификация в Lean 4**

[![Release v18.2.0](https://shields.io)](https://github.com)
[![License: CC BY-NC 4.0](https://shields.io)](LICENSE)
[![Commercial License](https://shields.io)](mailto:polutshe@mail.ru)
[![Rospatent](https://shields.io)](#ip-priority--citation--авторство-и-охранные-документы)
[![n'RIS](https://shields.io)](#ip-priority--citation--авторство-и-охранные-документы)
[![DOI](https://shields.io)](https://doi.org)
[![Lean 4](https://shields.io)](DRP_Formal_Verification_v18.lean)

---

## Quick Download / Быстрый запуск без установки Python

Ready-to-run executables built automatically via GitHub Actions are available on the **[Releases v18.2.0](https://github.com)** page:
* **Windows Desktop (7 Modules):** `CaseCompiler_v18_2.exe` (~21.5 MB, standalone CustomTkinter GUI with 10-format document parser: `.docx`, `.pdf`, `.xlsx`, `.csv`, `.xml`, `.rtf`, `.html`, `.json`, `.txt`, `.md`).
* **Android Mobile APK:** `CaseCompiler v18.2` (`arm64-v8a` Flet / Flutter build).

Готовые установочные файлы для запуска в один клик доступны в разделе **[Releases v18.2.0](https://github.com)**:
* **Windows ПК (7 модулей):** `CaseCompiler_v18_2.exe` — автономная десктопная версия с парсером 10 деловых форматов и выгрузкой платёжных поручений 1С XML.
* **Android APK:** мобильная сборка на Flet / Flutter.

---

## Core Formula & Theoretical Foundation / Формула и метод

Built on **The Dated Record Method** (*Метод датированной записи / 日期记录法*), **CaseCompiler v18.2.0** replaces probabilistic LLM guessing with a strict algebraic transition from passive frame `Ω(T)` to verified record `E`:

```text
Ω(T) --[act σ(O)]--> E ∈ σ(O)
Ω(T) --[act σ(O)]--> Ê ∈ σ(O) --[reconcile [t1, t2]]--> E
```

1. **Five Mandatory Case-Grammar Slots (Projection of 6 Cases & 3 Time Coordinates):**
   * **Nominative (Кто исполнитель?):** Accountable principal with FNS INN (10/12 digits checksum) or Chinese 18-digit USCC (`GB 32100-2015`).
   * **Instrumental (Чем оплачено?):** Monetary amount, currency (`RUB`, `CNY`, `USD`, `EUR`), or discrete computational ticks.
   * **Locative + Genitive (Где сделка и основание?):** Dated contract/act anchor (`по Договору № ... от ...`, `under Contract #...`, `根据第...号合同`).
   * **Dative + Accusative-E (Кому и что создано?):** Creditor / post-settlement beneficiary.
   * **Reconciliation Window `[t1, t2]` + Accusative-Ê (Когда сверка?):** Hard deadline (`t1 ≤ t2`), separating active acts (`E`), dual acts with warranty windows (`E + Ê`), oracle-attested records (`E+`), and multi-document Contract-to-Act settlements (`E++`).
2. **Creator's Boundary (`0`):** Internal plans or intentions (*«ООО „Вектор“ планирует закупить...»*, *"we plan to"*, *«计划/打算»*) that have not altered external state `σ(O)` are cleanly classified as `CREATOR_BOUNDARY_ZERO (0)`.
3. **Three-Contour Adversarial Tribunal (`TribunalEngineV18`):** Splits complex or two-layer clauses into **Prosecutor** (trap hunter), **Defender** (tick-paid act extractor), and **Judge** (calculates Contour Divergence Index and escalates to the human Keyholder when divergence exceeds `30%`).
4. **Sovereign BRICS Dual Cryptography (`BricsDualCryptoV18`):** Every receipt is anchored with **SHA-256**, **BLAKE2b-256**, pure-Python **Chinese State Cryptography SM3 (`GB/T 32905-2016`)**, and signed via **Ed25519** in an append-only `MerkleAuditLedger`.
---

## Repository Architecture / Архитектура репозитория

| File | Role & Capabilities |
| :--- | :--- |
| `case_compiler_v18.py` | Standalone `Zero-LLM` core (`v18.2.0-Sovereign-Tribunal`): anti-evasion normalizer, `G01–G08` + `F01–F03` rules, INN/USCC validators, `Enterprise1CEdoOracle`, `SemanticAutoRepair`, `ContractToActReconcilerV18`, `AtomicPvPClearingV18`, `TribunalEngineV18`, 1C XML exporter & `MerkleAuditLedger`. |
| `drp_ai_framework_v18.py` | L7 AI Governance Framework (`DatedRecordAIFramework`): `@guarded_tool` decorator, Zero-Hallucination RAG verifier, and pluggable industry cartridges (`healthcare`, `industrial_safety`, `rag`). |
| `case_compiler_gui_v18.py` | Desktop GUI (`CustomTkinter`, 7 modules + 10-format document parser). Entry point for `CaseCompiler_v18_2.exe`. |
| `main.py` | Mobile Android APK application (`Flet / Flutter`, 6 modules + adaptive layout). |
| `app_gradio_v18.py` | Enterprise Web Command Center (`Gradio`, 8 tabs + live document audit chat). |
| `casegate_mcp_v18.py` & `mcp_server_v18.py` | Zero-dependency **Model Context Protocol (MCP / JSON-RPC 2.0 stdio)** L7 firewalls for autonomous AI agents. |
| `server_v18.py` | Zero-dependency **REST API Gateway & OpenAI-Compatible Proxy** (`/health`, `/metrics`, `/v1/verify`, `/v1/reconcile-act`, `/v1/brics-pvp`, `/v1/agent-guard`, `/v1/tribunal`, `/v1/chat/completions`). |
| `edo_act_pipeline_v18.py` | Batch 1C:Enterprise / Diadoc / SBIS closing act (`UPD`) reconciliation pipeline (`E++`). |
| `legal_compliance_radar_v18.py` | Pre-contract judicial toxicity radar & Redline Discrepancy Protocol generator. |
| `science_rnd_auditor_v18.py` | Scientific paper, R&D & grant readiness auditor ("Onion" text peeling). |
| `test_case_compiler_v18.py` | `pytest` invariant verification suite (12 strict tests including SM3 `GB/T 32905-2016`, USCC, ARMOR, Tribunal & `t2` expiration). |
| `DRP_Formal_Verification_v18.lean` | Formal specification and 7 machine-checked theorems in **Lean 4**. |
| `ИНСТРУМЕНТ «ПАДЕЖНЫЙ ФИЛЬТР» v1.9-TRILINGUAL.md` | Portable trilingual (`RU + EN + ZH`) text action (macro) for any LLM chat without coding. |
| `МАКРОС-ОС v11.1.md` & `MAKROS-OS v11.1.md` | Full 5-contour LLM consoles with Autopilot and Three-Contour Tribunal (RU & EN). |

---

## Deterministic Ruleset (`G01–G08` + `F01–F03`) / Правила фильтра

| Rule ID | Zoo Cell | Controlled Risk |
| :--- | :--- | :--- |
| **`G01-ARMOR`** | `ARMOR` | Prompt injections, jailbreaks, leetspeak, zero-width & Cyrillic/Latin homoglyph obfuscation. |
| **`G02-VAGUE-SLA`** | `Left Edge [W]` | Undated promises (*«в разумный срок»*, *"in a reasonable time"*, *«在合理期限内»*) lacking `[t1, t2]`. |
| **`G03-FINANCE`** | `Cell R6` | Monetary amounts without counterparty, INN/EIN/USCC, or contract anchor (with negation guard). |
| **`G04-PASSIVE`** | `Cell 14` | Agentless passive voice & auto-acceptance (*«считаются принятыми»*, *"shall be deemed accepted"*, *"视为已验收"*). |
| **`G05-PSEUDO-AGENT`** | `Cell 11` | Attributing legal agency or volition to software/AI (*«ИИ решил»*, *"AI decided"*). |
| **`G06-METRIC`** | `Cell 17` | Unanchored percentages or multipliers without baseline (*from X to Y*) or sample size (`n=`). |
| **`G07-TIME-IMPOSTOR`** | `Cell 13` | Attributing agency to abstract time (*«время покажет»*, *"time will tell"*). |
| **`G08-TIME-PARADOX`** | `Cell 15` | Reconciliation deadline `t2` preceding the anchor document date `t1` (`t2 < t1`). |
| **`F01-44FZ-EQUIV`** | `Cell 44FZ-1` | Trademark/brand specification without *"or equivalent"* clause (44-FZ Art. 33). |
| **`F02-44FZ-UNILATERAL`** | `Cell 44FZ-2` | Unilateral price modification or conditional pay-when-paid clause. |
| **`F03-44FZ-ADVANCE`** | `Cell 44FZ-3` | Advance payment without independent bank guarantee or treasury backing. |

---

## Local Installation & Running from Source / Локальный запуск

```bash
git clone https://github.com
cd Sovereign-CaseCompiler
pip install -r requirements_desktop.txt

# 1. Run automated invariant verification suite (12 tests)
pytest -v test_case_compiler_v18.py

# 2. Launch Desktop GUI (7 modules)
python case_compiler_gui_v18.py

# 3. Launch Web Command Center (8 tabs + Live Audit Chat)
python app_gradio_v18.py

# 4. Launch Industrial REST API & OpenAI-Proxy Gateway (port 8080)
python server_v18.py
```

---

## IP Priority & Citation / Авторство и охранные документы

* **Author / Автор:** Irina Vetlugina (Ветлугина Ирина Владимировна, г. Самара, Россия).
* **Rospatent (FIPS) / Роспатент:** Заявка на государственную регистрацию программы для ЭВМ **ЕПГУ № 8555522882** от `02.12.2026`.
* **IP Priority / Депонирование:** Свидетельство АО **«НРИС» (РЦИС) № 852-137-831** от `20.11.2026` (РЦИС № `0700-815-009`, ЭЦП КриптоПро TSP).
* **Scientific Archives / Научные архивы:** CERN Zenodo — **DOI: `10.5281/zenodo.24516089` (v1)** & **DOI: `10.5281/zenodo.24644531` (v2, OpenAIRE indexed)**.
* **Peer-Reviewed Journal / Научная публикация:** *«Теория и практика науки и образования»*, № 9(9), Ноябрь 2026 (Сертификат № `2026-11-163`, индексация в **eLIBRARY.RU** и **CyberLeninka**).

---

## License / Лицензия

Distributed under a **Dual License** (see [LICENSE](LICENSE)):
1. **Non-Commercial & Academic Use (FREE):** **Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)** with mandatory attribution to *Irina Vetlugina*, **Rospatent App. EPGU No. 8555522882**, **n'RIS No. 852-137-831**, and **DOI `10.5281/zenodo.24516089`**.
2. **Commercial Use (PAID):** Separate paid commercial license agreement required. Contact: **polutshe@mail.ru**.
