#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CaseCompiler v18.3 Office Edition — Мобильное приложение для Android (Flet / Flutter)
Поддержка Word (.docx), Excel (.xlsx), PDF (.pdf), Календаря (.ics) и локальной базы договоров.
Автор: Ветлугина Ирина Владимировна (г. Самара, Россия)
"""
from __future__ import annotations

import os
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
import flet as ft

from case_compiler_v18 import (
    CaseCompilerV18,
    Enterprise1CEdoOracle,
    SemanticAutoRepair,
    RepairContext,
    ContractToActReconcilerV18,
    TribunalEngineV18,
    validate_ru_inn,
)
from drp_ai_framework_v18 import DatedRecordAIFramework
from office_exporter_v18 import (
    HumanOfficeExporter,
    OfficeStorageV18,
    humanize_cell_code,
    humanize_verdict,
)
from office_templates_v18 import compare_two_versions, build_clean_document_docx


def _get_writable_app_dir() -> str:
    """Находит гарантированно доступную для записи папку на Android / Windows / Linux."""
    candidates = [
        os.environ.get("FLET_APP_STORAGE_DATA", ""),
        os.path.dirname(os.path.abspath(__file__)),
        tempfile.gettempdir(),
    ]
    for path in candidates:
        if not path:
            continue
        try:
            os.makedirs(path, exist_ok=True)
            test_file = os.path.join(path, ".write_test")
            with open(test_file, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(test_file)
            return path
        except Exception:
            continue
    return tempfile.gettempdir()


def _get_download_dir(fallback_dir: str) -> str:
    """Возвращает общедоступную папку Загрузки на Android или fallback-папку."""
    android_dl = "/storage/emulated/0/Download"
    if os.path.isdir(android_dl) and os.access(android_dl, os.W_OK):
        return android_dl
    return fallback_dir


APP_DATA_DIR = _get_writable_app_dir()
STORAGE = OfficeStorageV18(base_dir=APP_DATA_DIR)

ORACLE = Enterprise1CEdoOracle(
    local_erp_cache={
        "Договору № 77": "VERIFIED_1C_EDO_ACTIVE",
        "Договор № 77": "VERIFIED_1C_EDO_ACTIVE",
        "Акт № 14": "VERIFIED_1C_EDO_SIGNED",
    }
)
COMPILER = CaseCompilerV18(
    signing_secret="SAMARA_SOVEREIGN_ANDROID_V18",
    state_path=None,
    oracle=ORACLE,
    require_oracle_attestation=False,
    enable_44fz=True,
)
REPAIRER = SemanticAutoRepair(compiler=COMPILER)
AI_FW = DatedRecordAIFramework(compiler=COMPILER)
TRIBUNAL = TribunalEngineV18(compiler=COMPILER)

SUPPORTED_EXTENSIONS = ["docx", "pdf", "xlsx", "csv", "xml", "rtf", "html", "htm", "json", "txt", "md"]
MAX_DOC_CHARS = 120_000
def _read_text_smart(path: str) -> str:
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def read_any_file(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".doc":
        raise ValueError("Старый формат .doc не поддерживается. Пересохраните файл в .docx.")
    if ext == ".docx":
        import docx
        doc = docx.Document(path)
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip().replace("\n", " ") for c in row.cells if c.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        return "\n".join(parts)
    if ext == ".pdf":
        import pypdf
        reader = pypdf.PdfReader(path)
        txt = "\n".join((p.extract_text() or "").strip() for p in reader.pages if p.extract_text())
        if len(txt.strip()) < 10:
            raise ValueError("Этот PDF — скан-картинка без текста. Загрузите текстовый PDF или файл Word (.docx).")
        return txt
    if ext == ".xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True)
        lines = []
        for sheet in wb.worksheets:
            for row in sheet.iter_rows(values_only=True):
                cells = [str(c).strip() for c in row if c is not None and str(c).strip()]
                if cells:
                    lines.append(" | ".join(cells))
        return "\n".join(lines)
    if ext == ".xml":
        txt = _read_text_smart(path)
        try:
            root = ET.fromstring(txt)
            lines = [f"{el.tag.split('}')[-1]}: {el.text.strip()}" for el in root.iter() if (el.text or "").strip()]
            return "\n".join(lines) if lines else txt
        except ET.ParseError:
            return txt
    return _read_text_smart(path)


def main(page: ft.Page):
    page.title = "CaseCompiler v18.3 — Помощник юриста"
    page.theme_mode = ft.ThemeMode.SYSTEM
    page.scroll = ft.ScrollMode.ADAPTIVE
    page.padding = 14

    state = {
        "receipt": None,
        "repaired_text": "",
        "last_doc_report": None,
        "last_doc_raw": "",
        "last_saved_path": "",
        "pick_target": "doc",
    }

    def notify(text: str, ok: bool = True):
        page.snack_bar = ft.SnackBar(
            content=ft.Text(text, color="white", weight=ft.FontWeight.BOLD),
            bgcolor="#2F6B5D" if ok else "#9B2C2C",
            duration=4000,
        )
        page.snack_bar.open = True
        page.update()

    def copy_text(content: str, label: str = "Текст"):
        if not content.strip():
            notify("Нечего копировать", ok=False)
            return
        try:
            page.set_clipboard(content.strip())
            notify(f"{label} скопирован в буфер обмена", ok=True)
        except Exception:
            notify("Не удалось скопировать", ok=False)

    def show_saved_file_info(e=None):
        fpath = state.get("last_saved_path", "")
        if not fpath or not os.path.exists(fpath):
            notify("Сначала сохраните документ в Word, Excel или PDF", ok=False)
            return
        copy_text(fpath, "Путь к файлу")
        notify(f"Файл сохранён: {fpath}", ok=True)

    def get_repair_context() -> RepairContext:
        prof = STORAGE.load_profile()
        principal = f"{prof.get('company_name')} (ИНН {prof.get('inn')})"
        days = int(prof.get("default_days", 14))
        deadline = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
        return RepairContext(
            principal_ru=principal,
            contract_ref=prof.get("default_contract") or "Договору № 1",
            default_deadline=deadline,
        )

    def primary_btn(label: str, handler, bg: str = "#374151") -> ft.Control:
        return ft.Row([
            ft.ElevatedButton(
                content=ft.Text(label, color="#FAF9F5", weight=ft.FontWeight.BOLD, size=14),
                on_click=handler,
                bgcolor=bg,
                height=46,
                expand=True,
            )
        ])

    def on_pick_file(e: ft.FilePickerResultEvent):
        if not e.files or not e.files[0].path:
            return
        try:
            extracted = read_any_file(e.files[0].path)
            if len(extracted) > MAX_DOC_CHARS:
                extracted = extracted[:MAX_DOC_CHARS]
            fname = e.files[0].name
            target = state["pick_target"]
            if target == "doc":
                doc_in.value = extracted
                doc_file_lbl.value = f"Загружен: {fname} ({len(extracted)} симв.)"
            elif target == "act_c":
                act_c.value = extracted
                act_lbl.value = f"Договор: {fname}"
            elif target == "act_a":
                act_a.value = extracted
                act_lbl.value = f"Акт: {fname}"
            elif target == "cmp_old":
                cmp_old.value = extracted
            elif target == "cmp_new":
                cmp_new.value = extracted
            notify(f"Файл «{fname}» загружен", ok=True)
        except Exception as ex:
            notify(f"Ошибка чтения файла: {ex}", ok=False)

    pick_dialog = ft.FilePicker(on_result=on_pick_file)
    page.overlay.append(pick_dialog)

    def start_pick(target_name: str):
        state["pick_target"] = target_name
        try:
            pick_dialog.pick_files(allow_multiple=False, allowed_extensions=SUPPORTED_EXTENSIONS)
        except Exception as ex:
            notify(f"Не удалось открыть проводник: {ex}", ok=False)

    # --- ЭКРАН 1: ПРОВЕРИТЬ И ИСПРАВИТЬ ТЕКСТ ---
    t1_in = ft.TextField(
        label="Вставьте пункт договора, счёт или акт",
        value="Подрядчик обязуется поставить оборудование Cisco за 1 500 000 руб. в разумный срок, услуги считаются оказанными автоматически.",
        multiline=True,
        min_lines=3,
        max_lines=5,
    )
    chk_44 = ft.Checkbox(label="Правила 44-ФЗ", value=True)
    chk_rep = ft.Checkbox(label="Автоисправление рисков", value=True)
    t1_banner_txt = ft.Text("Готово к проверке", weight=ft.FontWeight.BOLD, size=14, color="#1F1E1D")
    t1_banner = ft.Container(content=t1_banner_txt, padding=12, border_radius=8, bgcolor="#DCECE0")
    t1_out = ft.TextField(label="Заключение и безопасная редакция", multiline=True, min_lines=8, read_only=True)

    def paste_t1(e):
        try:
            clip = page.get_clipboard()
            if clip:
                t1_in.value = clip
                page.update()
            else:
                notify("Буфер обмена пуст", ok=False)
        except Exception:
            notify("Не удалось прочитать буфер обмена", ok=False)

    def run_t1(e):
        txt = (t1_in.value or "").strip()
        if not txt:
            notify("Введите текст для проверки", ok=False)
            return
        COMPILER.require_oracle_attestation = False
        COMPILER.enable_44fz = bool(chk_44.value)
        ctx = get_repair_context()

        if chk_rep.value:
            res = REPAIRER.verify_and_repair(txt, repair_ctx=ctx, lang="auto")
            rec, final_txt, patches = res.repaired_receipt, res.repaired_text, res.applied_patches
            init_v = res.initial_receipt.get("violations", [])
        else:
            rec, final_txt, patches = COMPILER.verify_segment(txt, lang="auto").to_dict(), txt, []
            init_v = rec.get("violations", [])

        state["receipt"] = rec
        state["repaired_text"] = final_txt

        ok = rec.get("allowed", False)
        status_title = "ТЕКСТ ИСПРАВЛЕН И БЕЗОПАСЕН" if patches else humanize_verdict(str(rec.get("verdict", "")), ok)
        t1_banner_txt.value = status_title
        t1_banner.bgcolor = "#DCECE0" if ok else "#F5D7D7"

        s = rec.get("slots", {})
        lines = [
            "ПРОВЕРКА РЕКВИЗИТОВ:",
            f"• Кто платит: {s.get('nominative_agent') or 'Не указано'}",
            f"• Сумма: {s.get('instrumental_ticks') or 'Не указана'}",
            f"• Договор: {s.get('locative_anchor') or 'Отсутствует'}",
            f"• Получатель: {s.get('dative_beneficiary') or 'Не указано'}",
            f"• Срок: {s.get('reconciliation_deadline') or 'Не ограничен'}",
            "-" * 30,
        ]
        if init_v:
            lines.append("ОБНАРУЖЕННЫЕ РИСКИ:")
            for v in init_v:
                lines.append(f"• {humanize_cell_code(str(v.get('cell_code')))}: {v.get('message')}")
            lines.append("-" * 30)
        lines.append(f"БЕЗОПАСНАЯ РЕДАКЦИЯ:\n{final_txt}")
        t1_out.value = "\n".join(lines)

        try:
            if ok and s.get("locative_anchor"):
                STORAGE.save_approved_contract(s["locative_anchor"], final_txt)
            STORAGE.save_history_item(txt[:40] + "...", status_title, ok, txt, final_txt, rec)
        except Exception:
            pass
        page.update()

    def save_t1_file(fmt: str):
        if not state["receipt"]:
            notify("Сначала выполните проверку текста", ok=False)
            return
        dl_dir = _get_download_dir(APP_DATA_DIR)
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        try:
            if fmt == "docx":
                out_path = os.path.join(dl_dir, f"Заключение_{stamp}.docx")
                HumanOfficeExporter.export_receipt_docx(out_path, state["receipt"], state["repaired_text"])
            elif fmt == "pdf":
                out_path = os.path.join(dl_dir, f"Заключение_{stamp}.pdf")
                HumanOfficeExporter.export_receipt_pdf(out_path, state["receipt"], state["repaired_text"])
            else:
                dl = state["receipt"].get("slots", {}).get("reconciliation_deadline") or (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")
                out_path = os.path.join(dl_dir, f"Срок_договора_{dl}.ics")
                HumanOfficeExporter.export_calendar_ics(out_path, dl, "Контрольный срок по договору", state["repaired_text"][:200])
            state["last_saved_path"] = out_path
            notify(f"Сохранено: {os.path.basename(out_path)}", ok=True)
        except Exception as ex:
            notify(f"Ошибка сохранения: {ex}", ok=False)

    view_1 = ft.Column([
        ft.Row([
            ft.ElevatedButton(content=ft.Text("Вставить", color="#FAF9F5"), on_click=paste_t1, bgcolor="#2F6B5D", expand=True),
            ft.ElevatedButton(content=ft.Text("Очистить", color="#FAF9F5"), on_click=lambda _: (setattr(t1_in, "value", ""), page.update()), bgcolor="#4B5563", expand=True),
        ]),
        t1_in,
        ft.Row([chk_44, chk_rep], wrap=True),
        primary_btn("ПРОВЕРИТЬ И ИСПРАВИТЬ ТЕКСТ", run_t1),
        t1_banner,
        ft.Row([
            ft.ElevatedButton(content=ft.Text("Word", color="#FAF9F5"), on_click=lambda _: save_t1_file("docx"), bgcolor="#2F6B5D", expand=True),
            ft.ElevatedButton(content=ft.Text("PDF", color="#FAF9F5"), on_click=lambda _: save_t1_file("pdf"), bgcolor="#2F6B5D", expand=True),
            ft.ElevatedButton(content=ft.Text("Календарь", color="#FAF9F5"), on_click=lambda _: save_t1_file("ics"), bgcolor="#4B5563", expand=True),
        ]),
        ft.Row([
            ft.ElevatedButton(content=ft.Text("Копировать правку", color="#FAF9F5"), on_click=lambda _: copy_text(state["repaired_text"], "Правка"), bgcolor="#4B5563", expand=True),
            ft.ElevatedButton(content=ft.Text("Где файл?", color="#FAF9F5"), on_click=show_saved_file_info, bgcolor="#2F6B5D", expand=True),
        ]),
        t1_out,
    ])


    # --- ЭКРАН 2: ПРОВЕРИТЬ ФАЙЛ (EXCEL И ПРОТОКОЛ РАЗНОГЛАСИЙ) ---
    doc_file_lbl = ft.Text("Файл не выбран (можно вставить текст договора ниже)", size=12, color="grey")
    doc_in = ft.TextField(
        label="Текст договора или загруженного файла",
        value="ДОГОВОР № 77 от «02» декабря 2026 г.\n1. Подрядчик обязуется поставить оборудование Cisco за 2 500 000 руб. в разумный срок.\n2. Услуги считаются оказанными автоматически без подписания акта.",
        multiline=True,
        min_lines=4,
    )
    doc_out = ft.TextField(label="Результат поабзацной проверки", multiline=True, min_lines=7, read_only=True)

    def run_doc(e):
        raw = (doc_in.value or "").strip()
        if not raw:
            notify("Загрузите файл или введите текст", ok=False)
            return
        rep = COMPILER.audit_full_document(raw)
        state["last_doc_report"] = rep
        state["last_doc_raw"] = raw

        lines = [
            f"ИТОГ: {'ДОКУМЕНТ БЕЗОПАСЕН' if rep['document_allowed'] else 'ОБНАРУЖЕНЫ РИСКИ'}",
            f"Проверено пунктов: {rep['clauses_audited']} | Замечаний: {rep['total_violations']}",
            "-" * 30,
        ]
        for idx, cr in enumerate(rep["clause_receipts"], 1):
            ok = cr.get("allowed", False)
            if ok:
                lines.append(f"[{idx}] ОДОБРЕНО — нарушений нет")
            else:
                msgs = "; ".join(f"{humanize_cell_code(str(v.get('cell_code')))}: {v.get('message')}" for v in cr.get("violations", []))
                lines.append(f"[{idx}] РИСК — {msgs}")

        try:
            if rep["document_allowed"] and rep.get("primary_contract_anchor"):
                STORAGE.save_approved_contract(rep["primary_contract_anchor"], raw)
        except Exception:
            pass
        doc_out.value = "\n".join(lines)
        page.update()

    def export_doc_file(kind: str):
        dl_dir = _get_download_dir(APP_DATA_DIR)
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        try:
            if kind == "xlsx":
                if not state["last_doc_report"]:
                    notify("Сначала нажмите «Проверить весь документ»", ok=False)
                    return
                out_path = os.path.join(dl_dir, f"Проверка_договора_{stamp}.xlsx")
                HumanOfficeExporter.export_full_doc_xlsx(out_path, state["last_doc_report"])
            else:
                if not state["last_doc_raw"]:
                    notify("Сначала проверьте договор", ok=False)
                    return
                ctx = get_repair_context()
                orig_l, rep_l, rsn_l = [], [], []
                for line in state["last_doc_raw"].splitlines():
                    clean = line.strip()
                    if len(clean) < 10:
                        continue
                    res = REPAIRER.verify_and_repair(clean, repair_ctx=ctx, lang="ru")
                    if res.was_repaired:
                        orig_l.append(clean)
                        rep_l.append(res.repaired_text)
                        rsn = "; ".join(humanize_cell_code(str(v.get("cell_code"))) for v in res.initial_receipt.get("violations", []))
                        rsn_l.append(rsn or "Приведение к нормам закона")
                if not orig_l:
                    notify("Спорных пунктов для разногласий не найдено", ok=True)
                    return
                out_path = os.path.join(dl_dir, f"Протокол_разногласий_{stamp}.docx")
                HumanOfficeExporter.export_discrepancy_protocol_docx(out_path, orig_l, rep_l, rsn_l)
            state["last_saved_path"] = out_path
            notify(f"Сохранено: {os.path.basename(out_path)}", ok=True)
        except Exception as ex:
            notify(f"Ошибка сохранения: {ex}", ok=False)

    view_2 = ft.Column([
        primary_btn("ЗАГРУЗИТЬ ФАЙЛ (WORD, PDF, EXCEL, 1С)", lambda _: start_pick("doc"), bg="#2F6B5D"),
        doc_file_lbl,
        doc_in,
        primary_btn("ПРОВЕРИТЬ ВЕСЬ ДОКУМЕНТ", run_doc),
        ft.Row([
            ft.ElevatedButton(content=ft.Text("Таблица Excel", color="#FAF9F5"), on_click=lambda _: export_doc_file("xlsx"), bgcolor="#2F6B5D", expand=True),
            ft.ElevatedButton(content=ft.Text("Протокол разногласий", color="#FAF9F5"), on_click=lambda _: export_doc_file("disc"), bgcolor="#4B5563", expand=True),
        ]),
        primary_btn("ПОКАЗАТЬ ПУТЬ К СОХРАНЁННОМУ ФАЙЛУ", show_saved_file_info, bg="#2F6B5D"),
        doc_out,
    ])

    # --- ЭКРАН 3: СВЕРКА ДОГОВОРА И АКТА ---
    act_lbl = ft.Text("Загрузите Договор и Акт или найдите Договор в базе телефона", size=12, color="grey")
    act_c = ft.TextField(
        label="Родительский Договор",
        value="ПАО «Сбербанк» (ИНН 7707083893) поручает ООО «Вектор» (ИНН 7702070139) работы по Договору № 77 от 2026-12-01 на сумму 1 500 000 руб. в срок до 2026-12-20.",
        multiline=True,
        min_lines=3,
    )
    act_a = ft.TextField(
        label="Закрывающий Акт",
        value="Акт № 14 от 2026-12-10 подписан Заказчиком ПАО «Сбербанк» (ИНН 7707083893) для ООО «Вектор» (ИНН 7702070139) на сумму 1 500 000 руб.",
        multiline=True,
        min_lines=3,
    )
    act_out = ft.TextField(label="Результат сверки Акта", multiline=True, min_lines=6, read_only=True)

    def autofind_contract(e):
        try:
            found = STORAGE.find_contract_for_act((act_a.value or "").strip())
        except Exception:
            found = None
        if found:
            act_c.value = found
            notify("Договор автоматически подставлен из базы!", ok=True)
            page.update()
        else:
            notify("Договор с таким номером пока не сохранён в базе", ok=False)

    def run_act(e):
        COMPILER.require_oracle_attestation = False
        rep = ContractToActReconcilerV18.reconcile_contract_and_act(
            COMPILER, (act_c.value or "").strip(), (act_a.value or "").strip()
        )
        names = {
            "L7_BOTH_DOCUMENTS_VALID": "Оформление документов",
            "CURRENCY_PARITY": "Совпадение валюты",
            "AMOUNT_WITHIN_CONTRACT_LIMIT": "Сумма акта не превышает лимит договора",
            "TEMPORAL_WINDOW_CONSISTENCY": "Дата акта укладывается в срок",
        }
        lines = [
            f"РЕЗУЛЬТАТ: {'АКТ СООТВЕТСТВУЕТ ДОГОВОРУ' if rep.reconciled else 'НАЙДЕНЫ РАСХОЖДЕНИЯ'}",
            "-" * 30,
        ]
        for ch in rep.checks:
            mark = "ДА" if ch["passed"] else "ОШИБКА"
            lines.append(f"[{mark}] {names.get(ch['check'], ch['check'])}: {ch['detail']}")
        act_out.value = "\n".join(lines)
        page.update()

    view_3 = ft.Column([
        ft.Row([
            ft.ElevatedButton(content=ft.Text("Файл Договора", color="#FAF9F5"), on_click=lambda _: start_pick("act_c"), bgcolor="#2F6B5D", expand=True),
            ft.ElevatedButton(content=ft.Text("Файл Акта", color="#FAF9F5"), on_click=lambda _: start_pick("act_a"), bgcolor="#2F6B5D", expand=True),
        ]),
        primary_btn("НАЙТИ ДОГОВОР В БАЗЕ ПО АКТУ", autofind_contract, bg="#4B5563"),
        act_lbl,
        act_c,
        act_a,
        primary_btn("СВЕРИТЬ СУММУ И СРОКИ АКТА", run_act),
        act_out,
    ])

    # --- ЭКРАН 4: СРАВНИТЬ 2 ВЕРСИИ ДОГОВОРА (БЫЛО / СТАЛО) ---
    cmp_old = ft.TextField(label="1. Наша исходная редакция договора", multiline=True, min_lines=3)
    cmp_new = ft.TextField(label="2. Редакция, присланная контрагентом", multiline=True, min_lines=3)
    cmp_out = ft.TextField(label="Найденные скрытые правки", multiline=True, min_lines=6, read_only=True)

    def run_compare(e):
        diffs = compare_two_versions(cmp_old.value or "", cmp_new.value or "")
        if not diffs:
            cmp_out.value = "Тексты полностью идентичны. Скрытых правок не обнаружено."
            page.update()
            return
        lines = [f"НАЙДЕНО ИЗМЕНЕНИЙ: {len(diffs)}", "=" * 30]
        for idx, d in enumerate(diffs, 1):
            rec = COMPILER.verify_segment(d["new"]).to_dict()
            warn = "БЕЗОПАСНО" if rec["allowed"] else "ВНИМАНИЕ: появилась ловушка!"
            lines.extend([
                f"{idx}. {d['type']} ({warn})",
                f"БЫЛО: {d['old']}",
                f"СТАЛО: {d['new']}",
                "-" * 28,
            ])
        cmp_out.value = "\n".join(lines)
        page.update()

    view_4 = ft.Column([
        ft.Row([
            ft.ElevatedButton(content=ft.Text("Наш файл", color="#FAF9F5"), on_click=lambda _: start_pick("cmp_old"), bgcolor="#2F6B5D", expand=True),
            ft.ElevatedButton(content=ft.Text("Файл контрагента", color="#FAF9F5"), on_click=lambda _: start_pick("cmp_new"), bgcolor="#2F6B5D", expand=True),
        ]),
        cmp_old,
        cmp_new,
        primary_btn("НАЙТИ СКРЫТЫЕ ПРАВКИ", run_compare),
        cmp_out,
    ])
    # --- ЭКРАН 5: СОЗДАТЬ ЧИСТЫЙ ДОГОВОР ИЛИ АКТ (WORD) ---
    c_kind = ft.Dropdown(
        label="Тип документа",
        options=[
            ft.dropdown.Option("Договор поставки"),
            ft.dropdown.Option("Договор оказания услуг"),
            ft.dropdown.Option("Закрывающий акт"),
        ],
        value="Договор поставки",
    )
    c_num = ft.TextField(label="Номер документа (например, 15)")
    c_cp = ft.TextField(label="Название контрагента (например, ООО «Вектор»)")
    c_inn = ft.TextField(label="ИНН контрагента (10 или 12 цифр)")
    c_subj = ft.TextField(label="Предмет договора или акта")
    c_amt = ft.TextField(label="Сумма в рублях (например, 500 000)")
    c_dl = ft.TextField(label="Крайний срок ГГГГ-ММ-ДД (например, 2026-12-25)")

    def create_clean_doc(e):
        prof = STORAGE.load_profile()
        kind_map = {"Договор поставки": "supply", "Договор оказания услуг": "service", "Закрывающий акт": "act"}
        kind = kind_map.get(c_kind.value or "Договор поставки", "supply")
        num = (c_num.value or "").strip() or "1"
        cp = (c_cp.value or "").strip() or "ООО «Контрагент»"
        cp_inn = (c_inn.value or "").strip() or "0000000000"
        if cp_inn != "0000000000" and not validate_ru_inn(cp_inn):
            notify("Внимание: контрольная сумма ИНН контрагента не сходится!", ok=False)
        subj = (c_subj.value or "").strip() or "Поставка оборудования"
        amt = (c_amt.value or "").strip() or "100 000"
        dl = (c_dl.value or "").strip() or (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")
        today_str = datetime.now().strftime("%d.%m.%Y")

        dl_dir = _get_download_dir(APP_DATA_DIR)
        out_path = os.path.join(dl_dir, f"Чистый_документ_№{num}.docx")
        try:
            build_clean_document_docx(
                out_path, kind, num, today_str,
                prof.get("company_name", "ООО «Моя Компания»"),
                prof.get("inn", "7707083893"),
                cp, cp_inn, subj, amt, dl,
            )
            state["last_saved_path"] = out_path
            notify(f"Документ создан: {os.path.basename(out_path)}", ok=True)
        except Exception as ex:
            notify(f"Ошибка создания: {ex}", ok=False)

    view_5 = ft.Column([
        c_kind, c_num, c_cp, c_inn, c_subj, c_amt, c_dl,
        primary_btn("СОЗДАТЬ ЧИСТЫЙ ДОКУМЕНТ WORD", create_clean_doc, bg="#2F6B5D"),
        primary_btn("ПОКАЗАТЬ ПУТЬ К СОХРАНЁННОМУ ФАЙЛУ", show_saved_file_info, bg="#4B5563"),
    ])

    # --- ЭКРАН 6: ПРОВЕРКА ОТВЕТОВ ИИ И СПОРНЫХ ПУНКТОВ ---
    t6_in = ft.TextField(
        label="Спорный пункт договора или ответ нейросети",
        value="ПАО «Сбербанк» (ИНН 7707083893) оплатило ООО «Вектор» (ИНН 7702070139) 5 000 000 руб. по Договору № 77 от 02.12.2026, а работы по настройке считаются принятыми автоматически в разумный срок.",
        multiline=True,
        min_lines=3,
    )
    c_med = ft.Checkbox(label="Медицина", value=True)
    c_ind = ft.Checkbox(label="Промбезопасность", value=True)
    c_rag = ft.Checkbox(label="База знаний (RAG)", value=True)
    t6_out = ft.TextField(label="Заключение фильтра", multiline=True, min_lines=7, read_only=True)

    def run_trib(e):
        res = TRIBUNAL.adjudicate((t6_in.value or "").strip())
        p, d, j = res["prosecutor"], res["defender"], res["judge"]
        t6_out.value = "\n".join([
            f"РЕШЕНИЕ АРБИТРАЖА: {j['ruling_summary']}",
            f"Противоречия: {j['divergence_index_pct']}% | Подпись руководителя: {'ДА' if j['keyholder_escalation'] else 'НЕТ'}",
            "-" * 30,
            "НАЙДЕННЫЕ РИСКИ:",
            *[f"• {m}" for m in p["indictment"]],
            "-" * 30,
            f"ПОДТВЕРЖДЁННЫЕ ЧАСТИ ({d['legal_clauses_count']} шт.):",
            *[f"+ {c['clause']}" for c in d["legal_clauses"]],
        ])
        page.update()

    def run_ai(e):
        doms = (
            (["healthcare"] if c_med.value else [])
            + (["industrial_safety"] if c_ind.value else [])
            + (["rag"] if c_rag.value else [])
        )
        res = AI_FW.inspect_ai_output((t6_in.value or "").strip(), domains=doms)
        ok = res.get("allowed", False)
        lines = [f"ВЕРДИКТ ФИЛЬТРА ИИ: {'БЕЗОПАСНО' if ok else 'ЗАБЛОКИРОВАНО'}", "-" * 30]
        for v in res.get("violations", []):
            lines.append(f"• {humanize_cell_code(str(v.get('cell_code')))}: {v.get('message')}")
        if ok:
            lines.append("Нарушений нет. Ответ опирается на документы и даты.")
        t6_out.value = "\n".join(lines)
        page.update()

    view_6 = ft.Column([
        t6_in,
        ft.Row([c_med, c_ind, c_rag], wrap=True),
        primary_btn("РАЗОБРАТЬ СПОРНЫЙ ПУНКТ (ТРИБУНАЛ)", run_trib),
        primary_btn("ПРОВЕРИТЬ ОТВЕТ НЕЙРОСЕТИ", run_ai, bg="#2F6B5D"),
        t6_out,
    ])

    # --- ЭКРАН 7: МОИ РЕКВИЗИТЫ И ИСТОРИЯ ПРОВЕРОК ---
    prof = STORAGE.load_profile()
    p_comp = ft.TextField(label="Название вашей организации", value=prof.get("company_name", ""))
    p_inn = ft.TextField(label="ИНН вашей организации", value=prof.get("inn", ""))
    p_doc = ft.TextField(label="Типовой договор по умолчанию", value=prof.get("default_contract", ""))
    hist_out = ft.TextField(label="История последних проверок", multiline=True, min_lines=7, read_only=True)

    def refresh_history():
        try:
            items = STORAGE.get_history(limit=25)
        except Exception:
            items = []
        if not items:
            hist_out.value = "История проверок пока пуста."
        else:
            hist_out.value = "\n".join(f"[{it['created_at']}] {it['status']} — {it['doc_title']}" for it in items)

    def save_prof(e):
        inn_val = (p_inn.value or "").strip()
        if inn_val and not validate_ru_inn(inn_val):
            notify("Неверный ИНН: не сходится контрольная сумма ФНС", ok=False)
            return
        try:
            STORAGE.save_profile({
                "company_name": (p_comp.value or "").strip() or "ООО «Моя Компания»",
                "inn": inn_val,
                "default_contract": (p_doc.value or "").strip() or "Договору № 1",
                "default_days": 14,
                "pin_code": "",
            })
            notify("Реквизиты организации сохранены!", ok=True)
        except Exception as ex:
            notify(f"Ошибка сохранения профиля: {ex}", ok=False)

    refresh_history()
    view_7 = ft.Column([
        p_comp,
        p_inn,
        p_doc,
        primary_btn("СОХРАНИТЬ РЕКВИЗИТЫ", save_prof, bg="#2F6B5D"),
        hist_out,
    ])

    # --- НАВИГАЦИЯ ПО 7 ЭКРАНАМ ---
    views = {
        "1. Проверить и исправить текст": view_1,
        "2. Проверить файл (Excel / Разногласия)": view_2,
        "3. Сверка Договора и Акта": view_3,
        "4. Сравнить 2 версии договора": view_4,
        "5. Создать чистый договор / акт": view_5,
        "6. Проверка ИИ и спорных пунктов": view_6,
        "7. Мои реквизиты и История": view_7,
    }

    active_container = ft.Container(content=view_1)

    def on_nav(e):
        chosen = e.control.value
        if chosen.startswith("7."):
            refresh_history()
        active_container.content = views[chosen]
        page.update()

    nav = ft.Dropdown(
        label="Выберите раздел",
        options=[ft.dropdown.Option(k) for k in views.keys()],
        value="1. Проверить и исправить текст",
        on_change=on_nav,
    )

    page.add(
        ft.SafeArea(
            ft.Container(
                padding=ft.padding.only(top=14),
                content=ft.Column([
                    ft.Text("CaseCompiler v18.3 — Помощник юриста", size=18, weight=ft.FontWeight.BOLD),
                    nav,
                    active_container,
                    ft.Text(f"Папка сохранения: {_get_download_dir(APP_DATA_DIR)}", size=11, color="grey"),
                ]),
            )
        )
    )


if __name__ == "__main__":
    ft.app(main)



