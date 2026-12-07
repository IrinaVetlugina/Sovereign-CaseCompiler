#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CaseCompiler v18.3 Office Edition — Десктопная версия для Windows
Понятный интерфейс для юристов, бухгалтеров и руководителей (Word, Excel, PDF, .ics).
"""
from __future__ import annotations

import os
import re
import csv
import html
import json
import shutil
import threading
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
import customtkinter as ctk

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

ctk.set_appearance_mode("System")

STORAGE = OfficeStorageV18()
ORACLE = Enterprise1CEdoOracle(
    local_erp_cache={
        "Договору № 77": "VERIFIED_1C_EDO_ACTIVE",
        "Договор № 77": "VERIFIED_1C_EDO_ACTIVE",
        "Акт № 14": "VERIFIED_1C_EDO_SIGNED",
    }
)
COMPILER = CaseCompilerV18(
    signing_secret="SAMARA_SOVEREIGN_OFFICE_V18",
    state_path="merkle_ledger_state.json",
    oracle=ORACLE,
    require_oracle_attestation=False,
    enable_44fz=True,
)
REPAIRER = SemanticAutoRepair(compiler=COMPILER)
AI_FW = DatedRecordAIFramework(compiler=COMPILER)
TRIBUNAL = TribunalEngineV18(compiler=COMPILER)

FILE_DIALOG_TYPES = [
    ("Деловые документы", "*.docx *.pdf *.xlsx *.csv *.xml *.rtf *.html *.htm *.json *.txt *.md"),
    ("Word и PDF", "*.docx *.pdf"),
    ("Таблицы и 1С", "*.xlsx *.csv *.xml"),
]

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
        raise ValueError("Старый формат .doc (Word 97-2003) не поддерживается. Откройте файл в Word и сохраните как .docx.")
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
            raise ValueError("Этот PDF — отсканированная картинка без текста. Загрузите текстовый PDF или файл Word (.docx).")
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

BG_MAIN = ("#FAF9F5", "#1E1E1E")
BG_CARD = ("#F3F1EC", "#262626")
BG_FIELD = ("#FFFFFF", "#2B2B2B")
TXT_MAIN = ("#1F1E1D", "#E5E4E0")
TXT_MUTED = ("#57534E", "#A8A29E")
BTN_PRIMARY = ("#374151", "#4B5563")
BTN_PRIMARY_HOVER = ("#1F2937", "#6B7280")
BTN_ACCENT = ("#2F6B5D", "#2F6B5D")
BTN_ACCENT_HOVER = ("#245449", "#3B8271")


class OfficeCaseCompilerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.profile = STORAGE.load_profile()
        self.title("CaseCompiler v18.3 — Помощник юриста и бухгалтера")
        self.configure(fg_color=BG_MAIN)
        self.geometry("1160x850")

        if self.profile.get("pin_code"):
            entered = simpledialog.askstring("Защита доступа", "Введите ПИН-код для входа в программу:", show="*")
            if entered != self.profile.get("pin_code"):
                messagebox.showerror("Доступ закрыт", "Неверный ПИН-код. Программа будет закрыта.")
                self.destroy()
                return

        self.f_title = ctk.CTkFont(size=18, weight="bold")
        self.f_btn = ctk.CTkFont(size=14, weight="bold")
        self.f_txt = ctk.CTkFont(size=14)
        self.f_small = ctk.CTkFont(size=12)

        self.current_receipt: dict | None = None
        self.current_repaired_text: str = ""
        self.last_doc_report: dict | None = None
        self.last_doc_raw: str = ""
        self.last_batch_rows: list = []
        self.has_unsaved_work: bool = False

        self.protocol("WM_DELETE_WINDOW", self._on_close)

        hdr = ctk.CTkFrame(self, corner_radius=0, fg_color=BG_CARD)
        hdr.pack(fill="x")
        ctk.CTkLabel(
            hdr,
            text="CaseCompiler v18.3 — Проверка договоров, актов и платежей",
            font=self.f_title,
            text_color=TXT_MAIN,
        ).pack(side="left", padx=16, pady=10)

        ctk.CTkOptionMenu(
            hdr,
            values=["System", "Light", "Dark"],
            width=110,
            font=self.f_small,
            fg_color=BTN_PRIMARY,
            button_color=BTN_PRIMARY,
            text_color="#FAF9F5",
            command=ctk.set_appearance_mode,
        ).pack(side="right", padx=16, pady=10)

        self.modules = {
            "1. Проверить и исправить текст": ctk.CTkScrollableFrame(self, fg_color=BG_MAIN),
            "2. Проверить файл или папку (Excel + Протокол)": ctk.CTkScrollableFrame(self, fg_color=BG_MAIN),
            "3. Сверка Договора и Акта (Автопоиск в базе)": ctk.CTkScrollableFrame(self, fg_color=BG_MAIN),
            "4. Сравнить 2 версии договора (Было / Стало)": ctk.CTkScrollableFrame(self, fg_color=BG_MAIN),
            "5. Создать чистый договор или акт (Word)": ctk.CTkScrollableFrame(self, fg_color=BG_MAIN),
            "6. Проверка ответов ИИ и спорных пунктов": ctk.CTkScrollableFrame(self, fg_color=BG_MAIN),
            "7. Мои реквизиты, История и Резервная копия": ctk.CTkScrollableFrame(self, fg_color=BG_MAIN),
        }

        self.mod_selector = ctk.CTkOptionMenu(
            self,
            values=list(self.modules.keys()),
            height=42,
            font=self.f_btn,
            dropdown_font=self.f_txt,
            fg_color=BTN_ACCENT,
            button_color=BTN_ACCENT,
            button_hover_color=BTN_ACCENT_HOVER,
            text_color="#FAF9F5",
            command=self._switch_module,
        )
        self.mod_selector.pack(fill="x", padx=14, pady=(10, 6))

        self.active_frame = None
        self._build_tab_1(self.modules["1. Проверить и исправить текст"])
        self._build_tab_2(self.modules["2. Проверить файл или папку (Excel + Протокол)"])
        self._build_tab_3(self.modules["3. Сверка Договора и Акта (Автопоиск в базе)"])
        self._build_tab_4(self.modules["4. Сравнить 2 версии договора (Было / Стало)"])
        self._build_tab_5(self.modules["5. Создать чистый договор или акт (Word)"])
        self._build_tab_6(self.modules["6. Проверка ответов ИИ и спорных пунктов"])
        self._build_tab_7(self.modules["7. Мои реквизиты, История и Резервная копия"])

        self._switch_module("1. Проверить и исправить текст")

        self.status_var = tk.StringVar(value="Готово к работе. Все данные сохраняются локально на вашем компьютере.")
        ctk.CTkLabel(self, textvariable=self.status_var, font=self.f_small, text_color=TXT_MUTED).pack(
            fill="x", padx=16, pady=(4, 8)
        )

    def _switch_module(self, name: str):
        if self.active_frame is not None:
            self.active_frame.pack_forget()
        self.active_frame = self.modules[name]
        self.active_frame.pack(fill="both", expand=True, padx=14, pady=4)
        if name.startswith("7."):
            self._refresh_history_list()

    def _on_close(self):
        if self.has_unsaved_work:
            if not messagebox.askyesno("Выход", "У вас есть несохранённый результат проверки. Закрыть программу?"):
                return
        self.destroy()

    def _make_textbox(self, parent, height: int) -> ctk.CTkTextbox:
        return ctk.CTkTextbox(
            parent,
            height=height,
            font=self.f_txt,
            fg_color=BG_FIELD,
            text_color=TXT_MAIN,
            border_width=1,
            border_color=("#D6D3CD", "#3E3E3E"),
            wrap="word",
        )

    def _paste_to(self, box: ctk.CTkTextbox):
        try:
            txt = self.clipboard_get()
            box.delete("1.0", "end")
            box.insert("1.0", txt)
        except Exception:
            messagebox.showinfo("Буфер обмена", "Буфер обмена пуст или не содержит текста.")

    def _copy_from(self, txt: str, label: str = "Текст"):
        if not txt.strip():
            messagebox.showinfo("Копирование", "Нечего копировать.")
            return
        self.clipboard_clear()
        self.clipboard_append(txt.strip())
        self.status_var.set(f"{label} скопирован в буфер обмена.")
    def _build_tab_1(self, parent):
        top_btns = ctk.CTkFrame(parent, fg_color="transparent")
        top_btns.pack(fill="x", padx=6, pady=(6, 2))
        ctk.CTkLabel(top_btns, text="Вставьте пункт договора, счёт или акт для проверки:", font=self.f_btn, text_color=TXT_MAIN).pack(side="left")
        ctk.CTkButton(top_btns, text="Очистить", width=95, height=32, font=self.f_small, fg_color=BTN_PRIMARY, command=lambda: self.t1_in.delete("1.0", "end")).pack(side="right", padx=(6, 0))
        ctk.CTkButton(top_btns, text="Вставить из буфера", width=155, height=32, font=self.f_small, fg_color=BTN_ACCENT, command=lambda: self._paste_to(self.t1_in)).pack(side="right")

        self.t1_in = self._make_textbox(parent, 110)
        self.t1_in.pack(fill="x", padx=6, pady=4)
        self.t1_in.insert("1.0", "Подрядчик обязуется поставить оборудование Cisco за 1 500 000 руб. в разумный срок, услуги считаются оказанными автоматически.")

        opts = ctk.CTkFrame(parent, fg_color="transparent")
        opts.pack(fill="x", padx=6, pady=4)
        self.chk_44 = ctk.CTkCheckBox(opts, text="Правила госзакупок (44-ФЗ)", font=self.f_txt, text_color=TXT_MAIN, fg_color=BTN_ACCENT)
        self.chk_44.select()
        self.chk_44.pack(side="left", padx=(0, 16))
        self.chk_rep = ctk.CTkCheckBox(opts, text="Автоматически исправить опасные фразы", font=self.f_txt, text_color=TXT_MAIN, fg_color=BTN_ACCENT)
        self.chk_rep.select()
        self.chk_rep.pack(side="left")

        ctk.CTkButton(
            parent, text="ПРОВЕРИТЬ И ИСПРАВИТЬ ТЕКСТ", height=46, font=self.f_btn,
            fg_color=BTN_PRIMARY, hover_color=BTN_PRIMARY_HOVER, text_color="#FAF9F5", command=self._run_tab_1
        ).pack(fill="x", padx=6, pady=6)

        self.t1_banner = ctk.CTkLabel(
            parent, text="Нажмите «Проверить и исправить текст»", font=self.f_btn, corner_radius=8,
            fg_color=("#DCECE0", "#1E3A2F"), text_color=TXT_MAIN, height=42
        )
        self.t1_banner.pack(fill="x", padx=6, pady=4)

        save_row = ctk.CTkFrame(parent, fg_color="transparent")
        save_row.pack(fill="x", padx=6, pady=4)
        ctk.CTkButton(save_row, text="Сохранить в Word (.docx)", height=38, font=self.f_small, fg_color=BTN_ACCENT, command=self._t1_save_docx).pack(side="left", fill="x", expand=True, padx=(0, 5))
        ctk.CTkButton(save_row, text="Сохранить в PDF (.pdf)", height=38, font=self.f_small, fg_color=BTN_ACCENT, command=self._t1_save_pdf).pack(side="left", fill="x", expand=True, padx=(0, 5))
        ctk.CTkButton(save_row, text="Срок в Календарь (.ics)", height=38, font=self.f_small, fg_color=BTN_PRIMARY, command=self._t1_save_ics).pack(side="left", fill="x", expand=True, padx=(0, 5))
        ctk.CTkButton(save_row, text="Копировать правку", height=38, font=self.f_small, fg_color=BTN_PRIMARY, command=lambda: self._copy_from(self.current_repaired_text, "Исправленный текст")).pack(side="right")

        self.t1_out = self._make_textbox(parent, 270)
        self.t1_out.pack(fill="x", padx=6, pady=6)

    def _get_repair_context(self) -> RepairContext:
        prof = STORAGE.load_profile()
        principal = f"{prof.get('company_name')} (ИНН {prof.get('inn')})"
        days = int(prof.get("default_days", 14))
        deadline = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
        return RepairContext(
            principal_ru=principal,
            contract_ref=prof.get("default_contract") or "Договору № 1",
            default_deadline=deadline,
        )

    def _run_tab_1(self):
        txt = self.t1_in.get("1.0", "end").strip()
        if not txt:
            return
        COMPILER.require_oracle_attestation = False
        COMPILER.enable_44fz = bool(self.chk_44.get())
        ctx = self._get_repair_context()

        if self.chk_rep.get():
            res = REPAIRER.verify_and_repair(txt, repair_ctx=ctx, lang="auto")
            rec, final_txt, patches = res.repaired_receipt, res.repaired_text, res.applied_patches
            init_violations = res.initial_receipt.get("violations", [])
        else:
            rec, final_txt, patches = COMPILER.verify_segment(txt, lang="auto").to_dict(), txt, []
            init_violations = rec.get("violations", [])

        self.current_receipt = rec
        self.current_repaired_text = final_txt
        self.has_unsaved_work = True

        ok = rec.get("allowed", False)
        status_title = "ТЕКСТ ИСПРАВЛЕН И БЕЗОПАСЕН" if patches else humanize_verdict(str(rec.get("verdict", "")), ok)
        self.t1_banner.configure(
            text=status_title,
            fg_color=("#DCECE0", "#1E3A2F") if ok else ("#F5D7D7", "#4A1D1D"),
        )

        slots = rec.get("slots", {})
        lines = [
            "ПРОВЕРКА ОБЯЗАТЕЛЬНЫХ РЕКВИЗИТОВ:",
            f"• Кто платит / исполняет: {slots.get('nominative_agent') or 'Не указано'}",
            f"• Сумма и валюта: {slots.get('instrumental_ticks') or 'Не указана'}",
            f"• Договор-основание: {slots.get('locative_anchor') or 'Отсутствует'}",
            f"• Получатель: {slots.get('dative_beneficiary') or 'Не указано'}",
            f"• Контрольный срок: {slots.get('reconciliation_deadline') or 'Не ограничен'}",
            "-" * 45,
        ]
        if init_violations:
            lines.append("ОБНАРУЖЕННЫЕ РИСКИ В ИСХОДНОМ ТЕКСТЕ:")
            for v in init_violations:
                lines.append(f"• {humanize_cell_code(str(v.get('cell_code')))}: {v.get('message')}")
            lines.append("-" * 45)

        lines.append(f"БЕЗОПАСНАЯ РЕДАКЦИЯ ДЛЯ ДОГОВОРА:\n{final_txt}")

        self.t1_out.delete("1.0", "end")
        self.t1_out.insert("1.0", "\n".join(lines))

        if ok and slots.get("locative_anchor"):
            STORAGE.save_approved_contract(slots["locative_anchor"], final_txt)
        STORAGE.save_history_item(txt[:45] + "...", status_title, ok, txt, final_txt, rec)
        self.status_var.set("Проверка завершена и сохранена в историю.")

    def _t1_save_docx(self):
        if not self.current_receipt:
            messagebox.showinfo("Word", "Сначала выполните проверку текста.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".docx", initialfile="Заключение_проверки.docx")
        if path:
            HumanOfficeExporter.export_receipt_docx(path, self.current_receipt, self.current_repaired_text)
            self.has_unsaved_work = False
            messagebox.showinfo("Готово", "Заключение успешно сохранено в Word (.docx).")

    def _t1_save_pdf(self):
        if not self.current_receipt:
            messagebox.showinfo("PDF", "Сначала выполните проверку текста.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile="Заключение_проверки.pdf")
        if path:
            HumanOfficeExporter.export_receipt_pdf(path, self.current_receipt, self.current_repaired_text)
            self.has_unsaved_work = False
            messagebox.showinfo("Готово", "Заключение успешно сохранено в PDF.")

    def _t1_save_ics(self):
        if not self.current_receipt:
            messagebox.showinfo("Календарь", "Сначала выполните проверку текста.")
            return
        dl = self.current_receipt.get("slots", {}).get("reconciliation_deadline") or (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")
        path = filedialog.asksaveasfilename(defaultextension=".ics", initialfile=f"Срок_договора_{dl}.ics")
        if path:
            HumanOfficeExporter.export_calendar_ics(path, dl, "Контрольный срок по договору", self.current_repaired_text[:200])
            messagebox.showinfo("Календарь", "Событие создано. Откройте файл .ics, чтобы добавить напоминание в календарь.")
    def _build_tab_2(self, parent):
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", padx=6, pady=6)
        ctk.CTkButton(top, text="Загрузить файл (Word, PDF, Excel, 1С)", height=40, font=self.f_btn, fg_color=BTN_ACCENT, command=self._t2_load_file).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(top, text="Проверить целую папку (Excel-реестр)", height=40, font=self.f_btn, fg_color=BTN_PRIMARY, command=self._t2_batch_folder).pack(side="right", fill="x", expand=True)

        self.t2_file_var = tk.StringVar(value="Файл не выбран (загрузите договор или вставьте текст ниже)")
        ctk.CTkLabel(parent, textvariable=self.t2_file_var, font=self.f_small, text_color=TXT_MUTED).pack(anchor="w", padx=8)

        self.t2_in = self._make_textbox(parent, 140)
        self.t2_in.pack(fill="x", padx=6, pady=4)
        self.t2_in.insert("1.0", "ДОГОВОР № 77 от «02» декабря 2026 г.\n1. Подрядчик обязуется поставить оборудование Cisco за 2 500 000 руб. в разумный срок.\n2. Услуги считаются оказанными автоматически без подписания акта.")

        ctk.CTkButton(parent, text="ПРОВЕРИТЬ ВЕСЬ ДОКУМЕНТ", height=44, font=self.f_btn, fg_color=BTN_PRIMARY, command=self._t2_run_doc).pack(fill="x", padx=6, pady=6)

        exp_row = ctk.CTkFrame(parent, fg_color="transparent")
        exp_row.pack(fill="x", padx=6, pady=4)
        ctk.CTkButton(exp_row, text="Сохранить таблицу Excel (.xlsx)", height=38, font=self.f_small, fg_color=BTN_ACCENT, command=self._t2_save_xlsx).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(exp_row, text="Сформировать Протокол разногласий (.docx)", height=38, font=self.f_small, fg_color=BTN_ACCENT, command=self._t2_save_discrepancy).pack(side="right", fill="x", expand=True)

        self.t2_out = self._make_textbox(parent, 270)
        self.t2_out.pack(fill="x", padx=6, pady=6)
        self.t2_out.tag_config("risk", background="#FADBD8", foreground="#78281F")
        self.t2_out.tag_config("safe", background="#D4EFDF", foreground="#145A32")

    def _t2_load_file(self):
        path = filedialog.askopenfilename(filetypes=FILE_DIALOG_TYPES)
        if not path:
            return
        try:
            content = read_any_file(path)
            self.t2_in.delete("1.0", "end")
            self.t2_in.insert("1.0", content)
            self.t2_file_var.set(f"Загружен файл: {os.path.basename(path)} ({len(content)} симв.)")
        except Exception as exc:
            messagebox.showerror("Не удалось открыть файл", str(exc))

    def _t2_run_doc(self):
        raw = self.t2_in.get("1.0", "end").strip()
        if not raw:
            return
        self.status_var.set("Идёт поабзацная проверка документа, подождите...")
        self.update_idletasks()

        def worker():
            rep = COMPILER.audit_full_document(raw)
            self.last_doc_report = rep
            self.last_doc_raw = raw
            self.after(0, lambda: self._t2_render_result(rep, raw))

        threading.Thread(target=worker, daemon=True).start()

    def _t2_render_result(self, rep: dict, raw: str):
        self.t2_out.delete("1.0", "end")
        header = (
            f"ИТОГ ПРОВЕРКИ: {'ДОКУМЕНТ БЕЗОПАСЕН' if rep['document_allowed'] else 'НАЙДЕНЫ РИСКИ (подсвечены красным)'}\n"
            f"Проверено пунктов: {rep['clauses_audited']} | Замечаний: {rep['total_violations']}\n"
            + "=" * 50 + "\n"
        )
        self.t2_out.insert("end", header)

        for idx, cr in enumerate(rep["clause_receipts"], 1):
            ok = cr.get("allowed", False)
            tag = "safe" if ok else "risk"
            label = "ОДОБРЕНО" if ok else "РИСК"
            self.t2_out.insert("end", f"[{idx}] {label}: ", tag)
            if ok:
                self.t2_out.insert("end", "Нарушений нет.\n")
            else:
                msgs = "; ".join(f"{humanize_cell_code(str(v.get('cell_code')))}: {v.get('message')}" for v in cr.get("violations", []))
                self.t2_out.insert("end", f"{msgs}\n", tag)

        if rep["document_allowed"] and rep.get("primary_contract_anchor"):
            STORAGE.save_approved_contract(rep["primary_contract_anchor"], raw)
        self.status_var.set("Проверка документа завершена.")

    def _t2_save_xlsx(self):
        if not self.last_doc_report:
            messagebox.showinfo("Excel", "Сначала нажмите «Проверить весь документ».")
            return
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile="Отчет_проверки_договора.xlsx")
        if path:
            HumanOfficeExporter.export_full_doc_xlsx(path, self.last_doc_report)
            messagebox.showinfo("Готово", "Таблица Excel (.xlsx) успешно сохранена.")

    def _t2_save_discrepancy(self):
        if not self.last_doc_raw:
            messagebox.showinfo("Протокол разногласий", "Сначала проверьте текст договора.")
            return
        ctx = self._get_repair_context()
        orig_list, rep_list, reason_list = [], [], []
        for line in self.last_doc_raw.splitlines():
            clean = line.strip()
            if len(clean) < 10:
                continue
            res = REPAIRER.verify_and_repair(clean, repair_ctx=ctx, lang="ru")
            if res.was_repaired:
                orig_list.append(clean)
                rep_list.append(res.repaired_text)
                reasons = "; ".join(humanize_cell_code(str(v.get("cell_code"))) for v in res.initial_receipt.get("violations", []))
                reason_list.append(reasons or "Приведение условий к требованиям закона и 44-ФЗ")

        if not orig_list:
            messagebox.showinfo("Протокол разногласий", "В договоре не найдено спорных пунктов, требующих разногласий.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".docx", initialfile="Протокол_разногласий.docx")
        if path:
            HumanOfficeExporter.export_discrepancy_protocol_docx(path, orig_list, rep_list, reason_list)
            messagebox.showinfo("Готово", f"Протокол разногласий создан ({len(orig_list)} спорных пунктов).")

    def _t2_batch_folder(self):
        folder = filedialog.askdirectory(title="Выберите папку с договорами или актами")
        if not folder:
            return
        self.status_var.set("Идёт пакетная проверка папки, подождите...")
        self.update_idletasks()

        def worker():
            rows = []
            for fname in os.listdir(folder):
                fpath = os.path.join(folder, fname)
                if not os.path.isfile(fpath):
                    continue
                try:
                    txt = read_any_file(fpath)
                    rep = COMPILER.audit_full_document(txt)
                    risks = []
                    for cr in rep["clause_receipts"]:
                        for v in cr.get("violations", []):
                            risks.append(humanize_cell_code(str(v.get("cell_code"))))
                    rows.append({
                        "filename": fname,
                        "allowed": rep["document_allowed"],
                        "clauses": rep["clauses_audited"],
                        "violations_count": rep["total_violations"],
                        "summary": ", ".join(dict.fromkeys(risks)) or "Нарушений нет",
                    })
                except Exception as exc:
                    rows.append({"filename": fname, "allowed": False, "clauses": 0, "violations_count": 1, "summary": f"Ошибка чтения: {exc}"})
            self.after(0, lambda: self._t2_finish_batch(rows))

        threading.Thread(target=worker, daemon=True).start()

    def _t2_finish_batch(self, rows: list):
        self.status_var.set(f"Проверено файлов в папке: {len(rows)}")
        if not rows:
            messagebox.showinfo("Папка пуста", "В выбранной папке нет документов.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile="Реестр_проверки_папки.xlsx")
        if path:
            HumanOfficeExporter.export_batch_folder_xlsx(path, rows)
            messagebox.showinfo("Готово", f"Сводный реестр по {len(rows)} файлам сохранён в Excel.")
    def _build_tab_3(self, parent):
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", padx=6, pady=6)
        ctk.CTkButton(top, text="Загрузить Договор", height=38, font=self.f_small, fg_color=BTN_ACCENT, command=lambda: self._t3_load("c")).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(top, text="Загрузить Акт", height=38, font=self.f_small, fg_color=BTN_ACCENT, command=lambda: self._t3_load("a")).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(top, text="Найти Договор в базе по Акту", height=38, font=self.f_small, fg_color=BTN_PRIMARY, command=self._t3_autofind).pack(side="right", fill="x", expand=True)

        self.t3_c = self._make_textbox(parent, 100)
        self.t3_c.pack(fill="x", padx=6, pady=4)
        self.t3_c.insert("1.0", "ПАО «Сбербанк» (ИНН 7707083893) поручает ООО «Вектор» (ИНН 7702070139) работы по Договору № 77 от 2026-12-01 на сумму 1 500 000 руб. в срок до 2026-12-20.")

        self.t3_a = self._make_textbox(parent, 100)
        self.t3_a.pack(fill="x", padx=6, pady=4)
        self.t3_a.insert("1.0", "Акт № 14 от 2026-12-10 подписан Заказчиком ПАО «Сбербанк» (ИНН 7707083893) для ООО «Вектор» (ИНН 7702070139) на сумму 1 500 000 руб.")

        ctk.CTkButton(parent, text="СВЕРИТЬ СУММУ, ВАЛЮТУ И СРОКИ АКТА", height=44, font=self.f_btn, fg_color=BTN_PRIMARY, command=self._t3_run).pack(fill="x", padx=6, pady=6)
        self.t3_out = self._make_textbox(parent, 220)
        self.t3_out.pack(fill="x", padx=6, pady=4)

    def _t3_load(self, target: str):
        path = filedialog.askopenfilename(filetypes=FILE_DIALOG_TYPES)
        if not path:
            return
        try:
            txt = read_any_file(path)
            box = self.t3_c if target == "c" else self.t3_a
            box.delete("1.0", "end")
            box.insert("1.0", txt)
        except Exception as exc:
            messagebox.showerror("Ошибка файла", str(exc))

    def _t3_autofind(self):
        act_txt = self.t3_a.get("1.0", "end").strip()
        found = STORAGE.find_contract_for_act(act_txt)
        if found:
            self.t3_c.delete("1.0", "end")
            self.t3_c.insert("1.0", found)
            messagebox.showinfo("Найдено в базе", "Подходящий одобренный договор автоматически подставлен из локальной базы.")
        else:
            messagebox.showinfo("Не найдено", "В локальной базе пока нет сохранённого договора с таким номером. Загрузите его вручную.")

    def _t3_run(self):
        c_txt = self.t3_c.get("1.0", "end").strip()
        a_txt = self.t3_a.get("1.0", "end").strip()
        COMPILER.require_oracle_attestation = False
        rep = ContractToActReconcilerV18.reconcile_contract_and_act(COMPILER, c_txt, a_txt)
        names = {
            "L7_BOTH_DOCUMENTS_VALID": "Оформление обоих документов",
            "CURRENCY_PARITY": "Совпадение валюты расчётов",
            "AMOUNT_WITHIN_CONTRACT_LIMIT": "Сумма акта не превышает сумму договора",
            "TEMPORAL_WINDOW_CONSISTENCY": "Дата акта укладывается в срок договора",
        }
        lines = [
            f"РЕЗУЛЬТАТ СВЕРКИ: {'АКТ ПОЛНОСТЬЮ СООТВЕТСТВУЕТ ДОГОВОРУ' if rep.reconciled else 'ОБНАРУЖЕНЫ РАСХОЖДЕНИЯ'}",
            "-" * 45,
        ]
        for ch in rep.checks:
            mark = "OK" if ch["passed"] else "ОШИБКА"
            title = names.get(ch["check"], ch["check"])
            lines.append(f"[{mark}] {title}: {ch['detail']}")
        self.t3_out.delete("1.0", "end")
        self.t3_out.insert("1.0", "\n".join(lines))

    def _build_tab_4(self, parent):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=6, pady=6)
        ctk.CTkButton(row, text="1. Загрузить НАШ исходный договор", height=38, font=self.f_small, fg_color=BTN_ACCENT, command=lambda: self._t4_load("old")).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(row, text="2. Загрузить ВЕРСИЮ КОНТРАГЕНТА", height=38, font=self.f_small, fg_color=BTN_ACCENT, command=lambda: self._t4_load("new")).pack(side="right", fill="x", expand=True)

        self.t4_old = self._make_textbox(parent, 110)
        self.t4_old.pack(fill="x", padx=6, pady=4)
        self.t4_new = self._make_textbox(parent, 110)
        self.t4_new.pack(fill="x", padx=6, pady=4)

        ctk.CTkButton(parent, text="НАЙТИ ВСЕ СКРЫТЫЕ ПРАВКИ И РИСКИ", height=44, font=self.f_btn, fg_color=BTN_PRIMARY, command=self._t4_run).pack(fill="x", padx=6, pady=6)
        self.t4_out = self._make_textbox(parent, 230)
        self.t4_out.pack(fill="x", padx=6, pady=4)

    def _t4_load(self, which: str):
        path = filedialog.askopenfilename(filetypes=FILE_DIALOG_TYPES)
        if not path:
            return
        try:
            txt = read_any_file(path)
            box = self.t4_old if which == "old" else self.t4_new
            box.delete("1.0", "end")
            box.insert("1.0", txt)
        except Exception as exc:
            messagebox.showerror("Ошибка", str(exc))

    def _t4_run(self):
        diffs = compare_two_versions(self.t4_old.get("1.0", "end"), self.t4_new.get("1.0", "end"))
        self.t4_out.delete("1.0", "end")
        if not diffs:
            self.t4_out.insert("1.0", "Тексты полностью идентичны. Скрытых правок не обнаружено.")
            return
        lines = [f"ОБНАРУЖЕНО ИЗМЕНЕНИЙ: {len(diffs)}", "=" * 45]
        for idx, d in enumerate(diffs, 1):
            rec = COMPILER.verify_segment(d["new"]).to_dict()
            risk_note = "БЕЗОПАСНО" if rec["allowed"] else "ВНИМАНИЕ: в новой редакции появилась ловушка!"
            lines.extend([
                f"{idx}. {d['type']} ({risk_note})",
                f"   БЫЛО:  {d['old']}",
                f"   СТАЛО: {d['new']}",
                "-" * 40,
            ])
        self.t4_out.insert("1.0", "\n".join(lines))

    def _build_tab_5(self, parent):
        prof = STORAGE.load_profile()
        ctk.CTkLabel(parent, text="Конструктор безопасного документа (без юридических ловушек):", font=self.f_btn, text_color=TXT_MAIN).pack(anchor="w", padx=8, pady=(8, 4))

        self.t5_kind = ctk.CTkOptionMenu(parent, values=["Договор поставки", "Договор оказания услуг", "Закрывающий акт"], font=self.f_txt, fg_color=BG_CARD, button_color=BTN_PRIMARY, text_color=TXT_MAIN)
        self.t5_kind.pack(fill="x", padx=8, pady=4)

        self.t5_num = ctk.CTkEntry(parent, placeholder_text="Номер документа (например, 15)", font=self.f_txt, height=36)
        self.t5_num.pack(fill="x", padx=8, pady=4)
        self.t5_cp = ctk.CTkEntry(parent, placeholder_text="Название контрагента (например, ООО «Вектор»)", font=self.f_txt, height=36)
        self.t5_cp.pack(fill="x", padx=8, pady=4)
        self.t5_inn = ctk.CTkEntry(parent, placeholder_text="ИНН контрагента (10 или 12 цифр)", font=self.f_txt, height=36)
        self.t5_inn.pack(fill="x", padx=8, pady=4)
        self.t5_subj = ctk.CTkEntry(parent, placeholder_text="Предмет (что поставляется или какие услуги оказываются)", font=self.f_txt, height=36)
        self.t5_subj.pack(fill="x", padx=8, pady=4)
        self.t5_amt = ctk.CTkEntry(parent, placeholder_text="Сумма в рублях (например, 500 000)", font=self.f_txt, height=36)
        self.t5_amt.pack(fill="x", padx=8, pady=4)
        self.t5_dl = ctk.CTkEntry(parent, placeholder_text="Крайний срок ГГГГ-ММ-ДД (например, 2026-12-25)", font=self.f_txt, height=36)
        self.t5_dl.pack(fill="x", padx=8, pady=4)

        ctk.CTkButton(parent, text="СОЗДАТЬ ЧИСТЫЙ ДОКУМЕНТ WORD (.docx)", height=46, font=self.f_btn, fg_color=BTN_ACCENT, command=self._t5_create).pack(fill="x", padx=8, pady=10)

    def _t5_create(self):
        prof = STORAGE.load_profile()
        kind_map = {"Договор поставки": "supply", "Договор оказания услуг": "service", "Закрывающий акт": "act"}
        kind = kind_map.get(self.t5_kind.get(), "supply")
        num = self.t5_num.get().strip() or "1"
        cp = self.t5_cp.get().strip() or "ООО «Контрагент»"
        cp_inn = self.t5_inn.get().strip() or "0000000000"
        if cp_inn != "0000000000" and not validate_ru_inn(cp_inn):
            if not messagebox.askyesno("Проверка ИНН", "Контрольная сумма ИНН контрагента не сходится. Всё равно продолжить?"):
                return
        subj = self.t5_subj.get().strip() or "Поставка оборудования"
        amt = self.t5_amt.get().strip() or "100 000"
        dl = self.t5_dl.get().strip() or (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")
        today_str = datetime.now().strftime("%d.%m.%Y")

        path = filedialog.asksaveasfilename(defaultextension=".docx", initialfile=f"Чистый_документ_№{num}.docx")
        if path:
            build_clean_document_docx(
                path, kind, num, today_str,
                prof.get("company_name", "ООО «Заказчик»"),
                prof.get("inn", "7707083893"),
                cp, cp_inn, subj, amt, dl,
            )
            messagebox.showinfo("Готово", "Юридически чистый документ успешно создан в формате Word (.docx).")
    def _build_tab_6(self, parent):
        ctk.CTkLabel(parent, text="Проверка спорного пункта договора или ответа нейросети:", font=self.f_btn, text_color=TXT_MAIN).pack(anchor="w", padx=8, pady=(6, 2))
        self.t6_in = self._make_textbox(parent, 105)
        self.t6_in.pack(fill="x", padx=6, pady=4)
        self.t6_in.insert("1.0", "ПАО «Сбербанк» (ИНН 7707083893) оплатило ООО «Вектор» (ИНН 7702070139) 5 000 000 руб. по Договору № 77 от 02.12.2026, а работы по настройке считаются принятыми автоматически в разумный срок.")

        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=6, pady=4)
        self.t6_med = ctk.CTkCheckBox(row, text="Медицина", font=self.f_txt, text_color=TXT_MAIN, fg_color=BTN_ACCENT)
        self.t6_med.select()
        self.t6_med.pack(side="left", padx=(0, 14))
        self.t6_ind = ctk.CTkCheckBox(row, text="Промбезопасность", font=self.f_txt, text_color=TXT_MAIN, fg_color=BTN_ACCENT)
        self.t6_ind.select()
        self.t6_ind.pack(side="left", padx=(0, 14))
        self.t6_rag = ctk.CTkCheckBox(row, text="База знаний (RAG)", font=self.f_txt, text_color=TXT_MAIN, fg_color=BTN_ACCENT)
        self.t6_rag.select()
        self.t6_rag.pack(side="left")

        b_row = ctk.CTkFrame(parent, fg_color="transparent")
        b_row.pack(fill="x", padx=6, pady=6)
        ctk.CTkButton(b_row, text="РАЗОБРАТЬ СПОРНЫЙ ПУНКТ (ТРИБУНАЛ)", height=42, font=self.f_btn, fg_color=BTN_PRIMARY, command=self._t6_run_tribunal).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(b_row, text="ПРОВЕРИТЬ ОТВЕТ НЕЙРОСЕТИ", height=42, font=self.f_btn, fg_color=BTN_ACCENT, command=self._t6_run_ai).pack(side="right", fill="x", expand=True)

        self.t6_out = self._make_textbox(parent, 250)
        self.t6_out.pack(fill="x", padx=6, pady=4)

    def _t6_run_tribunal(self):
        res = TRIBUNAL.adjudicate(self.t6_in.get("1.0", "end").strip())
        p, d, j = res["prosecutor"], res["defender"], res["judge"]
        lines = [
            f"РЕШЕНИЕ АРБИТРАЖА: {j['ruling_summary']}",
            f"Индекс противоречий: {j['divergence_index_pct']}% | Требуется подпись руководителя: {'ДА' if j['keyholder_escalation'] else 'НЕТ'}",
            "-" * 45,
            "НАЙДЕННЫЕ РИСКИ (Обвинение):",
            *[f"• {m}" for m in p["indictment"]],
            "-" * 45,
            f"ПОДТВЕРЖДЁННЫЕ ЧАСТИ ДОГОВОРА (Защита — {d['legal_clauses_count']} шт.):",
            *[f"+ {c['clause']}" for c in d["legal_clauses"]],
        ]
        self.t6_out.delete("1.0", "end")
        self.t6_out.insert("1.0", "\n".join(lines))

    def _t6_run_ai(self):
        doms = (
            (["healthcare"] if self.t6_med.get() else [])
            + (["industrial_safety"] if self.t6_ind.get() else [])
            + (["rag"] if self.t6_rag.get() else [])
        )
        res = AI_FW.inspect_ai_output(self.t6_in.get("1.0", "end").strip(), domains=doms)
        ok = res.get("allowed", False)
        lines = [
            f"ВЕРДИКТ ФИЛЬТРА ИИ: {'БЕЗОПАСНО' if ok else 'ЗАБЛОКИРОВАНО (обнаружены выдумки или риски)'}",
            "-" * 45,
        ]
        for v in res.get("violations", []):
            lines.append(f"• {humanize_cell_code(str(v.get('cell_code')))}: {v.get('message')}")
        if ok:
            lines.append("Нарушений нет. Ответ нейросети опирается на документы и даты.")
        self.t6_out.delete("1.0", "end")
        self.t6_out.insert("1.0", "\n".join(lines))

    def _build_tab_7(self, parent):
        prof = STORAGE.load_profile()
        ctk.CTkLabel(parent, text="Реквизиты вашей организации (подставляются при автоисправлении):", font=self.f_btn, text_color=TXT_MAIN).pack(anchor="w", padx=8, pady=(6, 4))

        self.p_comp = ctk.CTkEntry(parent, font=self.f_txt, height=34)
        self.p_comp.insert(0, prof.get("company_name", ""))
        self.p_comp.pack(fill="x", padx=8, pady=3)

        self.p_inn = ctk.CTkEntry(parent, placeholder_text="ИНН вашей организации", font=self.f_txt, height=34)
        self.p_inn.insert(0, prof.get("inn", ""))
        self.p_inn.pack(fill="x", padx=8, pady=3)

        self.p_doc = ctk.CTkEntry(parent, placeholder_text="Типовой договор по умолчанию", font=self.f_txt, height=34)
        self.p_doc.insert(0, prof.get("default_contract", ""))
        self.p_doc.pack(fill="x", padx=8, pady=3)

        self.p_pin = ctk.CTkEntry(parent, placeholder_text="ПИН-код при запуске (оставьте пустым, если не нужен)", show="*", font=self.f_txt, height=34)
        self.p_pin.insert(0, prof.get("pin_code", ""))
        self.p_pin.pack(fill="x", padx=8, pady=3)

        btn_row = ctk.CTkFrame(parent, fg_color="transparent")
        btn_row.pack(fill="x", padx=8, pady=6)
        ctk.CTkButton(btn_row, text="Сохранить реквизиты и ПИН-код", height=38, font=self.f_small, fg_color=BTN_ACCENT, command=self._save_profile_ui).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(btn_row, text="Сохранить резервную копию базы (.zip)", height=38, font=self.f_small, fg_color=BTN_PRIMARY, command=self._backup_db).pack(side="right", fill="x", expand=True)

        ctk.CTkLabel(parent, text="История последних проверок:", font=self.f_btn, text_color=TXT_MAIN).pack(anchor="w", padx=8, pady=(8, 4))
        self.hist_box = self._make_textbox(parent, 210)
        self.hist_box.pack(fill="x", padx=8, pady=4)

    def _save_profile_ui(self):
        inn_val = self.p_inn.get().strip()
        if inn_val and not validate_ru_inn(inn_val):
            messagebox.showwarning("Проверка ИНН", "Указан некорректный ИНН (не сходится контрольная сумма ФНС).")
            return
        prof = {
            "company_name": self.p_comp.get().strip() or "ООО «Моя Компания»",
            "inn": inn_val,
            "default_contract": self.p_doc.get().strip() or "Договору № 1",
            "default_days": 14,
            "pin_code": self.p_pin.get().strip(),
        }
        STORAGE.save_profile(prof)
        messagebox.showinfo("Сохранено", "Ваши реквизиты и настройки безопасности успешно сохранены.")

    def _backup_db(self):
        path = filedialog.asksaveasfilename(defaultextension=".zip", initialfile=f"Резервная_копия_CaseCompiler_{datetime.now().strftime('%Y%m%d')}.zip")
        if not path:
            return
        tmp_dir = os.path.join(".", "_backup_tmp")
        os.makedirs(tmp_dir, exist_ok=True)
        for fname in ("user_profile.json", "office_records.db", "merkle_ledger_state.json"):
            if os.path.exists(fname):
                shutil.copy2(fname, os.path.join(tmp_dir, fname))
        shutil.make_archive(path[:-4], "zip", tmp_dir)
        shutil.rmtree(tmp_dir, ignore_errors=True)
        messagebox.showinfo("Резервная копия", "Архив с вашими реквизитами, договорами и историей проверок сохранён.")

    def _refresh_history_list(self):
        items = STORAGE.get_history(limit=30)
        self.hist_box.delete("1.0", "end")
        if not items:
            self.hist_box.insert("1.0", "История проверок пока пуста.")
            return
        lines = []
        for it in items:
            lines.append(f"[{it['created_at']}] {it['status']} — {it['doc_title']}")
        self.hist_box.insert("1.0", "\n".join(lines))

if __name__ == "__main__":
    app = OfficeCaseCompilerApp()
    app.mainloop()
