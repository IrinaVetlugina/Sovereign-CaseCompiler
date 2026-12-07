#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
office_templates_v18.py — Сравнение редакций договора и конструктор чистых документов (.docx)
"""
from __future__ import annotations

import difflib
from typing import List, Dict, Any
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH


def compare_two_versions(text_old: str, text_new: str) -> List[Dict[str, str]]:
    """Находит все скрытые изменения между нашей версией договора и редакцией контрагента."""
    old_lines = [line.strip() for line in (text_old or "").splitlines() if line.strip()]
    new_lines = [line.strip() for line in (text_new or "").splitlines() if line.strip()]

    matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
    changes: List[Dict[str, str]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        if tag == "replace":
            changes.append({
                "type": "ИЗМЕНЁН ПУНКТ",
                "old": " ".join(old_lines[i1:i2]),
                "new": " ".join(new_lines[j1:j2]),
            })
        elif tag == "delete":
            changes.append({
                "type": "УДАЛЁН ПУНКТ",
                "old": " ".join(old_lines[i1:i2]),
                "new": "— (удалено контрагентом) —",
            })
        elif tag == "insert":
            changes.append({
                "type": "ДОБАВЛЕН НОВЫЙ ПУНКТ",
                "old": "— (отсутствовало в нашей версии) —",
                "new": " ".join(new_lines[j1:j2]),
            })
    return changes


def build_clean_document_docx(
    filepath: str,
    doc_kind: str,
    doc_num: str,
    doc_date: str,
    our_company: str,
    our_inn: str,
    counterparty: str,
    cp_inn: str,
    subject: str,
    amount_rub: str,
    deadline_iso: str,
) -> str:
    """Создаёт юридически чистый договор или закрывающий акт в Word (.docx) без ловушек."""
    doc = docx.Document()
    title_map = {
        "supply": f"ДОГОВОР ПОСТАВКИ № {doc_num} от {doc_date}",
        "service": f"ДОГОВОР ОКАЗАНИЯ УСЛУГ № {doc_num} от {doc_date}",
        "act": f"АКТ СДАЧИ-ПРИЁМКИ № {doc_num} от {doc_date}",
    }
    h = doc.add_heading(title_map.get(doc_kind, f"ДОКУМЕНТ № {doc_num} от {doc_date}"), level=1)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER

    if doc_kind == "act":
        p1 = doc.add_paragraph(
            f"Настоящий Акт составлен в том, что {counterparty} (ИНН {cp_inn}) выполнил, "
            f"а Заказчик {our_company} (ИНН {our_inn}) принял следующие работы (товары): {subject}."
        )
        doc.add_paragraph(
            f"Стоимость принятых обязательств составляет {amount_rub} руб. по Договору № {doc_num} от {doc_date}. "
            f"Оплата производится Заказчиком {our_company} в срок до {deadline_iso}."
        )
    else:
        doc.add_paragraph(
            f"Заказчик {our_company} (ИНН {our_inn}) поручает, а Поставщик (Исполнитель) "
            f"{counterparty} (ИНН {cp_inn}) обязуется выполнить: {subject} (или эквивалент по характеристикам)."
        )
        doc.add_paragraph(
            f"1. Цена договора составляет {amount_rub} руб. по Договору № {doc_num} от {doc_date}.\n"
            f"2. Срок исполнения обязательств: строго до {deadline_iso}.\n"
            f"3. Приёмка осуществляется исключительно после подписания двустороннего Акта сдачи-приёмки "
            f"уполномоченным представителем Заказчика {our_company}."
        )

    doc.add_paragraph(
        f"\nРЕКВИЗИТЫ И ПОДПИСИ СТОРОН:\n"
        f"Заказчик: {our_company} (ИНН {our_inn}) _______________\n"
        f"Контрагент: {counterparty} (ИНН {cp_inn}) _______________"
    )
    doc.save(filepath)
    return filepath
