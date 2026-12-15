"""Rule- and dictionary-based extraction of HR profile entities.

The extraction layer deliberately works offline and does not infer sensitive
attributes. Confidence is a heuristic strength indicator, not a probability.
"""

from __future__ import annotations

import re
from pathlib import Path

from core.models import Entity

RESOURCE_DIR = Path(__file__).resolve().parents[2] / "resources"


def _read_words(filename: str) -> list[str]:
    try:
        return [line.strip() for line in (RESOURCE_DIR / filename).read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.lstrip().startswith("#")]
    except OSError:
        return []


def _boundary_pattern(term: str) -> re.Pattern[str]:
    escaped = re.escape(term)
    left = r"(?<![\wА-Яа-яЁё])" if term[:1].isalnum() else ""
    right = r"(?![\wА-Яа-яЁё])" if term[-1:].isalnum() else ""
    return re.compile(left + escaped + right, re.IGNORECASE)


def extract_entities(text: str) -> list[Entity]:
    """Extract HR entities as ``Entity`` instances with source offsets."""
    if not text or not text.strip():
        return []

    found: list[Entity] = []
    seen: set[tuple[str, str, int]] = set()

    def add(entity_type: str, value: str, start: int, end: int,
            confidence: float, source_text: str | None = None) -> None:
        clean = re.sub(r"\s+", " ", value).strip(" \t\r\n,;:.–—-")
        if not clean or len(clean) > 180:
            return
        key = (entity_type, clean.casefold(), start)
        if key in seen:
            return
        seen.add(key)
        source = text[start:end] if source_text is None else source_text
        found.append(Entity(
            type=entity_type,
            value=clean,
            source_text=source.strip(),
            confidence=max(0.0, min(1.0, confidence)),
            start=start,
            end=end,
        ))

    # Email, telephone and messenger contacts.
    for match in re.finditer(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", text, re.I):
        add("CONTACT", match.group(), match.start(), match.end(), 0.99)
    phone_pattern = re.compile(
        r"(?<!\w)(?:\+7|7|8)?[\s(.-]*\d{3}[\s).-]*\d{3}[\s.-]*\d{2}[\s.-]*\d{2}(?!\w)"
    )
    for match in phone_pattern.finditer(text):
        digits = re.sub(r"\D", "", match.group())
        if len(digits) >= 10:
            add("CONTACT", match.group(), match.start(), match.end(), 0.96)
    for match in re.finditer(r"(?<!\w)(?:telegram|телеграм(?:м)?|tg)\s*[:@]?\s*@?([A-Za-z][A-Za-z0-9_]{3,})", text, re.I):
        add("CONTACT", "@" + match.group(1), match.start(1), match.end(1), 0.91)

    # FIO: three capitalized words, plus two words after an explicit FIO label.
    fio_patterns = [
        re.compile(r"\b[А-ЯЁ][а-яё]{1,}(?:-[А-ЯЁ][а-яё]{1,})?\s+[А-ЯЁ][а-яё]{1,}\s+[А-ЯЁ][а-яё]{1,}\b"),
        re.compile(r"(?:ФИО|фамилия\s+имя)\s*[:\-]\s*([А-ЯЁ][а-яё-]+\s+[А-ЯЁ][а-яё-]+(?:\s+[А-ЯЁ][а-яё-]+)?)", re.I),
    ]
    for index, pattern in enumerate(fio_patterns):
        for match in pattern.finditer(text):
            start, end = match.span(1) if index else match.span()
            add("PER", text[start:end], start, end, 0.92 if index else 0.82)

    # Desired position from labeled fields.
    position_label = re.compile(
        r"(?:желаемая?\s+(?:должность|позиция)|должность|позиция|целевая\s+роль|ищу\s+работу)\s*[:—-]\s*([^\n;]{2,100})",
        re.I,
    )
    for match in position_label.finditer(text):
        start, end = match.span(1)
        value = re.split(r"\s{2,}|\s+(?:зарплата|ожидания|город|формат работы)\s*:", text[start:end], maxsplit=1, flags=re.I)[0]
        add("POSITION", value, start, start + len(value), 0.94)

    # Common role names help where a resume has no explicit field label.
    positions = [
        "Android-разработчик", "Backend-разработчик", "Frontend-разработчик",
        "Python-разработчик", "Java-разработчик", "Kotlin-разработчик",
        "разработчик программного обеспечения", "программист", "тестировщик",
        "QA-инженер", "инженер по тестированию", "аналитик данных",
        "системный аналитик", "бизнес-аналитик", "дизайнер интерфейсов",
        "UX/UI-дизайнер", "менеджер проектов", "руководитель проекта",
        "HR-менеджер", "специалист по подбору персонала", "рекрутер",
        "маркетолог", "бухгалтер", "юрист", "специалист технической поддержки",
        "DevOps-инженер", "Data Scientist", "Data Engineer",
    ]
    occupied_positions = {(entity.start, entity.end) for entity in found if entity.type == "POSITION"}
    for position in positions:
        for match in _boundary_pattern(position).finditer(text):
            if any(start <= match.start() < end for start, end in occupied_positions):
                continue
            add("POSITION", match.group(), match.start(), match.end(), 0.78)

    # Education level and qualification names.
    education_terms = [
        "высшее образование", "среднее профессиональное образование", "среднее специальное образование",
        "неоконченное высшее образование", "бакалавриат", "бакалавр", "магистратура", "магистр",
        "специалитет", "аспирантура", "кандидат наук", "доктор наук",
    ]
    for term in education_terms:
        for match in _boundary_pattern(term).finditer(text):
            add("EDUCATION", match.group(), match.start(), match.end(), 0.84)

    # Skills from an editable local dictionary.
    skills = sorted(_read_words("skills_ru.txt"), key=len, reverse=True)
    for skill in skills:
        for match in _boundary_pattern(skill).finditer(text):
            add("SKILL", match.group(), match.start(), match.end(), 0.88)

    # Legal entities and company names explicitly introduced in a work-history context.
    organization_patterns = [
        re.compile(r"\b(?:ООО|АО|ПАО|ЗАО|ИП|LLC|Inc\.)\s*[«\"]?([А-ЯЁA-Z0-9][^\n,;»\"]{1,70})", re.I),
        re.compile(r"(?:организация|компания|работодатель)\s*[:—-]\s*([^\n;]{2,80})", re.I),
    ]
    for pattern in organization_patterns:
        for match in pattern.finditer(text):
            start, end = match.span(1)
            value = re.split(r"\s+(?:должность|период|срок работы)\s*:", text[start:end], maxsplit=1, flags=re.I)[0]
            add("ORG", value, start, start + len(value), 0.79)

    # Known city names, matched only as complete words/phrases.
    cities = sorted(_read_words("cities_ru.txt"), key=len, reverse=True)
    for city in cities:
        for match in _boundary_pattern(city).finditer(text):
            add("LOC", match.group(), match.start(), match.end(), 0.86)

    # Date values and employment periods. A period keeps the full source range.
    date_atom = r"(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}\s?г?\.?|(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\s+\d{4})"
    period_pattern = re.compile(rf"(?<!\d)({date_atom})\s*(?:г\.?\s*)?[-–—]\s*((?:по\s+)?{date_atom}|настоящее\s+время|по\s+настоящее\s+время)", re.I)
    covered_date_spans: list[tuple[int, int]] = []
    contact_spans = [
        (entity.start, entity.end) for entity in found
        if entity.type == "CONTACT" and entity.start >= 0 and entity.end >= 0
    ]
    for match in period_pattern.finditer(text):
        if any(match.start() < end and start < match.end() for start, end in contact_spans):
            continue
        add("EXPERIENCE", match.group(), match.start(), match.end(), 0.90)
        covered_date_spans.append(match.span())
    for match in re.finditer(date_atom, text, re.I):
        if any(start <= match.start() < end for start, end in covered_date_spans):
            continue
        if any(match.start() < end and start < match.end() for start, end in contact_spans):
            continue
        add("DATE", match.group(), match.start(), match.end(), 0.80)

    # Fallback for position names in labeled "Опыт работы" blocks: keep the
    # text line as experience context, without assuming facts not in the file.
    for match in re.finditer(r"(?im)^\s*(?:должность|роль)\s*[:—-]\s*([^\n]{2,100})", text):
        start, end = match.span(1)
        add("POSITION", match.group(1), start, end, 0.88)

    found.sort(key=lambda entity: (entity.start if entity.start >= 0 else len(text), entity.type, entity.value.casefold()))
    return found
