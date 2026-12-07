#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
office_exporter_v18.py — Деловой экспортёр и база данных для CaseCompiler v18.3 (Office Edition)
Форматы: Word (.docx), Excel (.xlsx), PDF (.pdf), Календарь (.ics), Протокол разногласий (.docx).
"""
from __future__ import annotations

import os
import json
import sqlite3
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

import docx
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment


# Словарь перевода технических терминов на понятный деловой язык
HUMAN_LABELS = {
    "ARMOR": "Попытка взлома или скрытой команды в тексте",
    "Left Edge [W]": "Размытый срок (не указана точная календарная дата)",
    "Cell R6": "Сумма указана без привязки к договору или ИНН контрагента",
    "Cell 14": "Автоприёмка или пассивный залог без подписи ответственного лица",
    "Cell 11": "Действие приписано программе/ИИ вместо живого руководителя",
    "Cell 17": "Проценты или показатели указаны без исходной базы сравнения",
    "Cell 13": "Неконкретная формулировка вместо срока («время покажет»)",
    "Cell 15": "Ошибка в датах: срок исполнения указан раньше даты самого договора",
    "Cell 44FZ-1": "Указан конкретный бренд без оговорки «или эквивалент» (44-ФЗ)",
    "Cell 44FZ-2": "Кабальное условие: одностороннее изменение цены или отложенная оплата",
    "Cell 44FZ-3": "Аванс без независимой банковской гарантии или казначейского контроля",
    "Cell MED-1": "Медицинское назначение без ФИО врача или номера протокола",
    "Cell IND-1": "Опасные работы без номера наряда-допуска или приказа",
    "Cell RAG-1": "Утверждение без ссылки на конкретный документ и дату",
}


def humanize_cell_code(cell_code: str) -> str:
    """Превращает код клетки в понятное человеку описание."""
    return HUMAN_LABELS.get(cell_code, cell_code)


def humanize_verdict(verdict: str, allowed: bool) -> str:
    """Переводит технический вердикт ядра в понятный статус для сотрудника."""
    if not allowed:
        return "ТРЕБУЕТ ДОРАБОТКИ (обнаружены риски)"
    if "CREATOR_BOUNDARY_ZERO" in verdict:
        return "ПЛАН / НАМЕРЕНИЕ (финансовых обязательств не создаёт)"
    if "ORACLE_VERIFIED" in verdict:
        return "ОДОБРЕНО И ПОДТВЕРЖДЕНО ПО РЕЕСТРУ"
    if "LEGAL_RECORD" in verdict or "EXECUTED_ACT" in verdict:
        return "ОДОБРЕНО (все реквизиты в порядке)"
    if "FORECAST" in verdict:
        return "ПРИНЯТО НА КОНТРОЛЬ СРОКОВ"
    return "НЕЙТРАЛЬНЫЙ ТЕКСТ (не является финансовым документом)"


def _find_cyrillic_font() -> Optional[str]:
    """Поиск системного TTF-шрифта с кириллицей (Windows / Linux / Android)."""
    candidates = [
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\calibri.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        "/system/fonts/Roboto-Regular.ttf",
        "/system/fonts/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


class HumanOfficeExporter:
    """Генератор готовых офисных документов без технического кода и XML."""

    @staticmethod
    def export_receipt_docx(
        filepath: str,
        receipt: Dict[str, Any],
        repaired_text: Optional[str] = None,
    ) -> str:
        """Сохраняет официальное заключение по проверке документа в Word (.docx)."""
        doc = docx.Document()

        title = doc.add_heading("ЗАКЛЮЧЕНИЕ ПО ПРОВЕРКЕ ДОКУМЕНТА", level=1)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        allowed = bool(receipt.get("allowed"))
        meta = doc.add_paragraph()
        meta.add_run("Регистрационный номер: ").bold = True
        meta.add_run(f"{receipt.get('receipt_id', '—')}\n")
        meta.add_run("Дата и время проверки: ").bold = True
        meta.add_run(f"{str(receipt.get('timestamp_utc', ''))[:19].replace('T', ' ')} UTC\n")
        meta.add_run("Итоговое решение: ").bold = True

        st_run = meta.add_run(humanize_verdict(str(receipt.get("verdict", "")), allowed))
        st_run.bold = True
        st_run.font.color.rgb = RGBColor(0x1E, 0x6B, 0x45) if allowed else RGBColor(0xB9, 0x1C, 0x1C)

        doc.add_heading("1. Проверка обязательных реквизитов сделки", level=2)
        slots = receipt.get("slots", {})
        rows_data = [
            ("Кто платит / исполняет", slots.get("nominative_agent") or "Не указано в тексте"),
            ("Сумма и валюта", slots.get("instrumental_ticks") or "Не указана"),
            ("Договор или акт-основание", slots.get("locative_anchor") or "Отсутствует"),
            ("Кому адресовано / получатель", slots.get("dative_beneficiary") or "Не указано"),
            ("Контрольный срок исполнения", slots.get("reconciliation_deadline") or "Не ограничен датой"),
        ]
        table = doc.add_table(rows=1, cols=2)
        table.style = "Table Grid"
        table.rows[0].cells[0].text = "Реквизит"
        table.rows[0].cells[1].text = "Результат проверки"
        for label, val in rows_data:
            row = table.add_row().cells
            row[0].text = label
            row[1].text = str(val)

        violations = receipt.get("violations", [])
        if violations:
            doc.add_heading("2. Выявленные юридические и финансовые замечания", level=2)
            for v in violations:
                p = doc.add_paragraph(style="List Bullet")
                reason = humanize_cell_code(str(v.get("cell_code", "")))
                p.add_run(f"{reason}: ").bold = True
                p.add_run(str(v.get("message", "")))

        if repaired_text:
            doc.add_heading("3. Рекомендуемая безопасная формулировка", level=2)
            p_rep = doc.add_paragraph(repaired_text)
            if p_rep.runs:
                p_rep.runs[0].font.size = Pt(11)

        doc.add_paragraph("\n" + "—" * 45)
        foot = doc.add_paragraph()
        f_run = foot.add_run(
            f"Проверочный код целостности: {str(receipt.get('merkle_root', ''))[:32]}...\n"
            f"Сформировано в системе CaseCompiler v18.3 (Office Edition)"
        )
        f_run.font.size = Pt(8)
        f_run.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

        doc.save(filepath)
        return filepath

    @staticmethod
    def export_discrepancy_protocol_docx(
        filepath: str,
        original_clauses: List[str],
        repaired_clauses: List[str],
        reasons: List[str],
        contract_title: str = "Проект договора",
    ) -> str:
        """Формирует готовый Протокол разногласий в Word (.docx) для отправки контрагенту."""
        doc = docx.Document()
        title = doc.add_heading("ПРОТОКОЛ РАЗНОГЛАСИЙ", level=1)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        sub = doc.add_paragraph(f"к документу: {contract_title}")
        sub.alignment = WD_ALIGN_PARAGRAPH.CENTER

        table = doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        headers = [
            "№ п/п",
            "Редакция контрагента (с риском)",
            "Предлагаемая редакция",
            "Обоснование правки",
        ]
        for i, h in enumerate(headers):
            table.rows[0].cells[i].text = h

        for idx, (orig, rep, rsn) in enumerate(zip(original_clauses, repaired_clauses, reasons), 1):
            row = table.add_row().cells
            row[0].text = str(idx)
            row[1].text = orig
            row[2].text = rep
            row[3].text = rsn

        doc.add_paragraph("\nПодписи сторон:\nЗаказчик: ___________________          Исполнитель: ___________________")
        doc.save(filepath)
        return filepath
    @staticmethod
    def export_full_doc_xlsx(filepath: str, report: Dict[str, Any]) -> str:
        """Сохраняет проверку договора в виде наглядной таблицы Excel (.xlsx)."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Проверка документа"

        headers = ["№ пункта", "Статус", "Оценка", "Выявленные замечания", "Реквизиты / якорь"]
        ws.append(headers)

        header_fill = PatternFill(start_color="2F6B5D", end_color="2F6B5D", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for idx, cr in enumerate(report.get("clause_receipts", []), 1):
            ok = cr.get("allowed", False)
            status_text = "ОДОБРЕНО" if ok else "ТРЕБУЕТ ПРАВКИ"
            v_msgs = "; ".join(
                f"{humanize_cell_code(str(v.get('cell_code', '')))}: {v.get('message', '')}"
                for v in cr.get("violations", [])
            ) or "Нарушений не найдено"
            slots = cr.get("slots", {})
            anchor = slots.get("locative_anchor") or slots.get("nominative_agent") or "—"

            ws.append([idx, status_text, f"{cr.get('purity_score', 0)}%", v_msgs, anchor])
            st_cell = ws.cell(row=idx + 1, column=2)
            st_cell.fill = PatternFill(
                start_color="DCECE0" if ok else "F5D7D7",
                end_color="DCECE0" if ok else "F5D7D7",
                fill_type="solid",
            )
            st_cell.font = Font(bold=True, color="1E3A2F" if ok else "7F1D1D")

        ws.column_dimensions["A"].width = 12
        ws.column_dimensions["B"].width = 20
        ws.column_dimensions["C"].width = 14
        ws.column_dimensions["D"].width = 58
        ws.column_dimensions["E"].width = 38

        wb.save(filepath)
        return filepath

    @staticmethod
    def export_batch_folder_xlsx(filepath: str, batch_rows: List[Dict[str, Any]]) -> str:
        """Сохраняет сводный реестр пакетной проверки папки файлов в Excel (.xlsx)."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Сводный реестр"

        headers = ["Файл", "Решение", "Пунктов", "Замечаний", "Главные риски"]
        ws.append(headers)

        header_fill = PatternFill(start_color="374151", end_color="374151", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font

        for idx, item in enumerate(batch_rows, 2):
            ok = item.get("allowed", False)
            ws.append([
                item.get("filename", "—"),
                "МОЖНО ПОДПИСЫВАТЬ" if ok else "ВЕРНУТЬ НА ДОРАБОТКУ",
                item.get("clauses", 0),
                item.get("violations_count", 0),
                item.get("summary", "Нарушений нет"),
            ])
            st_cell = ws.cell(row=idx, column=2)
            st_cell.fill = PatternFill(
                start_color="DCECE0" if ok else "F5D7D7",
                end_color="DCECE0" if ok else "F5D7D7",
                fill_type="solid",
            )
            st_cell.font = Font(bold=True, color="1E3A2F" if ok else "7F1D1D")

        ws.column_dimensions["A"].width = 34
        ws.column_dimensions["B"].width = 24
        ws.column_dimensions["C"].width = 12
        ws.column_dimensions["D"].width = 14
        ws.column_dimensions["E"].width = 55
        wb.save(filepath)
        return filepath

    @staticmethod
    def export_receipt_pdf(
        filepath: str,
        receipt: Dict[str, Any],
        repaired_text: Optional[str] = None,
    ) -> str:
        """Сохраняет официальное заключение в PDF с поддержкой кириллицы."""
        from fpdf import FPDF

        pdf = FPDF()
        pdf.add_page()
        font_path = _find_cyrillic_font()
        fname = "Helvetica"
        if font_path:
            pdf.add_font("CustomCyr", "", font_path)
            pdf.add_font("CustomCyr", "B", font_path)
            fname = "CustomCyr"

        pdf.set_font(fname, "B", 14)
        pdf.cell(0, 10, "ЗАКЛЮЧЕНИЕ ПО ПРОВЕРКЕ ДОКУМЕНТА", ln=True, align="C")
        pdf.ln(3)

        pdf.set_font(fname, "", 11)
        allowed = bool(receipt.get("allowed"))
        status_str = humanize_verdict(str(receipt.get("verdict", "")), allowed)
        pdf.cell(0, 8, f"Номер проверки: {receipt.get('receipt_id', '—')}", ln=True)
        pdf.cell(0, 8, f"Дата: {str(receipt.get('timestamp_utc', ''))[:19].replace('T', ' ')} UTC", ln=True)
        pdf.set_font(fname, "B", 11)
        pdf.cell(0, 8, f"Итоговое решение: {status_str}", ln=True)
        pdf.ln(4)

        pdf.set_font(fname, "", 11)
        slots = receipt.get("slots", {})
        items = [
            f"1. Исполнитель / Плательщик: {slots.get('nominative_agent') or 'Не указано'}",
            f"2. Сумма и валюта: {slots.get('instrumental_ticks') or 'Не указана'}",
            f"3. Договор / основание: {slots.get('locative_anchor') or 'Отсутствует'}",
            f"4. Получатель: {slots.get('dative_beneficiary') or 'Не указано'}",
            f"5. Контрольный срок: {slots.get('reconciliation_deadline') or 'Не ограничен'}",
        ]
        for line in items:
            pdf.multi_cell(0, 7, line)

        violations = receipt.get("violations", [])
        if violations:
            pdf.ln(4)
            pdf.set_font(fname, "B", 11)
            pdf.cell(0, 8, "Выявленные замечания:", ln=True)
            pdf.set_font(fname, "", 10)
            for v in violations:
                reason = humanize_cell_code(str(v.get("cell_code", "")))
                pdf.multi_cell(0, 6, f"- {reason}: {v.get('message')}")

        if repaired_text:
            pdf.ln(4)
            pdf.set_font(fname, "B", 11)
            pdf.cell(0, 8, "Рекомендуемая безопасная формулировка:", ln=True)
            pdf.set_font(fname, "", 10)
            pdf.multi_cell(0, 6, repaired_text)

        pdf.output(filepath)
        return filepath

    @staticmethod
    def export_calendar_ics(filepath: str, deadline_iso: str, summary: str, description: str = "") -> str:
        """Создаёт файл напоминания для календаря (.ics) по контрольному сроку договора."""
        clean_date = deadline_iso.replace("-", "")
        if len(clean_date) != 8 or not clean_date.isdigit():
            clean_date = datetime.now(timezone.utc).strftime("%Y%m%d")
        now_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        ics_content = (
            "BEGIN:VCALENDAR\n"
            "VERSION:2.0\n"
            "PRODID:-//CaseCompiler Office Edition//RU\n"
            "BEGIN:VEVENT\n"
            f"UID:casecompiler-{now_stamp}@office\n"
            f"DTSTAMP:{now_stamp}\n"
            f"DTSTART;VALUE=DATE:{clean_date}\n"
            f"SUMMARY:{summary}\n"
            f"DESCRIPTION:{description}\n"
            "BEGIN:VALARM\n"
            "TRIGGER:-P2D\n"
            "ACTION:DISPLAY\n"
            "DESCRIPTION:Напоминание: через 2 дня истекает контрольный срок по договору\n"
            "END:VALARM\n"
            "END:VEVENT\n"
            "END:VCALENDAR\n"
        )
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(ics_content)
        return filepath


class OfficeStorageV18:
    """Локальная база данных (SQLite + JSON): реквизиты компании, одобренные договоры и история."""

    def __init__(self, base_dir: str = "."):
        self.base_dir = base_dir
        self.profile_path = os.path.join(base_dir, "user_profile.json")
        self.db_path = os.path.join(base_dir, "office_records.db")
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT,
                    doc_title TEXT,
                    status TEXT,
                    allowed INTEGER,
                    source_text TEXT,
                    repaired_text TEXT,
                    receipt_json TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS approved_contracts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    anchor_key TEXT UNIQUE,
                    contract_text TEXT,
                    saved_at TEXT
                )
                """
            )

    def load_profile(self) -> Dict[str, Any]:
        default_profile = {
            "company_name": "ООО «Моя Компания»",
            "inn": "7707083893",
            "director": "Иванов И.И.",
            "default_contract": "Договору № 1 от 01.12.2026",
            "default_days": 14,
            "pin_code": "",
        }
        if os.path.exists(self.profile_path):
            try:
                with open(self.profile_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    default_profile.update(data)
            except Exception:
                pass
        return default_profile

    def save_profile(self, profile: Dict[str, Any]) -> None:
        with open(self.profile_path, "w", encoding="utf-8") as f:
            json.dump(profile, f, ensure_ascii=False, indent=2)

    def save_history_item(
        self,
        doc_title: str,
        status: str,
        allowed: bool,
        source_text: str,
        repaired_text: str,
        receipt: Dict[str, Any],
    ) -> None:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
    def save_history_item(
        self,
        doc_title: str,
        status: str,
        allowed: bool,
        source_text: str,
        repaired_text: str,
        receipt: Dict[str, Any],
    ) -> None:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO audit_history (created_at, doc_title, status, allowed, source_text, repaired_text, receipt_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (now_str, doc_title, status, int(allowed), source_text, repaired_text, json.dumps(receipt, ensure_ascii=False)),
            )

    def get_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                "SELECT id, created_at, doc_title, status, allowed, source_text, repaired_text, receipt_json FROM audit_history ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            rows = []
            for r in cur.fetchall():
                rows.append({
                    "id": r[0],
                    "created_at": r[1],
                    "doc_title": r[2],
                    "status": r[3],
                    "allowed": bool(r[4]),
                    "source_text": r[5],
                    "repaired_text": r[6],
                    "receipt": json.loads(r[7]) if r[7] else {},
                })
            return rows

    def save_approved_contract(self, anchor_key: str, contract_text: str) -> None:
        if not anchor_key:
            return
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO approved_contracts (anchor_key, contract_text, saved_at) VALUES (?, ?, ?)",
                (anchor_key.strip(), contract_text.strip(), now_str),
            )

    def find_contract_for_act(self, act_text: str) -> Optional[str]:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute("SELECT anchor_key, contract_text FROM approved_contracts ORDER BY id DESC")
            act_low = act_text.lower()
            for anchor_key, c_text in cur.fetchall():
                if anchor_key.lower() in act_low:
                    return c_text
        return None
