"""Replay narrowly reviewed company-field display formatting.

This changes presentation only: bold console headings are not companies, and
a line break inside a single linked company label is a space, not a new credit.
An opt-in literal company link/hardware qualifier proof retains the named
company without mistaking its complete qualified credit for a console label.
The caller binds both the original field and the full transformation to a ledger.
"""
from __future__ import annotations

import re

import mwparserfromhell


def linked_company_hardware_credits(raw):
    """Read literal linked company labels followed by exact hardware aliases.

    This never derives a manufacturer from a console. Both the company link
    and its parenthetical qualifier must occur in the reviewed raw field.
    """
    from console_coverage import _CONSOLE_ALIASES
    aliases = {" ".join(label.split()).casefold(): canonical
               for canonical, labels in _CONSOLE_ALIASES.items()
               for label in [canonical, *labels]}
    aliases.update({"gc": "GameCube", "gcn": "GameCube", "gb": "Game Boy", "gbc": "Game Boy Color",
                    "gba": "Game Boy Advance", "nds": "Nintendo DS"})
    pattern = re.compile(r"(?P<link>\[\[(?P<target>[^\[\]|\n]+)(?:\|(?P<label>[^\[\]|\n]+))?\]\])[ \t]*"
                         r"(?:(?P<template>\{\{small\|)[ \t]*|(?P<small>(?:<br[ \t]*/?>[ \t]*)?<small>)[ \t]*)?"
                         r"\((?P<hardware>[^()\n]{1,80})\)(?(template)[ \t]*\}\})(?(small)[ \t]*</small>)")
    credits = []
    for match in pattern.finditer(raw):
        target = match['target'].strip()
        label = (match['label'] or match['target']).strip()
        hardware = match['hardware'].strip()
        platforms = [aliases.get(" ".join(part.split()).casefold()) for part in hardware.split(',')]
        if (not all(platforms) or len(set(platforms)) != len(platforms) or not target or not label
                or any(re.search(r"[<>{};]", value) for value in (target, label))
                or " ".join(target.split()).casefold() in aliases
                or " ".join(label.split()).casefold() in aliases):
            raise ValueError("Not a literal company link with an exact hardware qualifier")
        credits.append({"raw": match[0], "rawStart": match.start(), "rawEnd": match.end(),
                        "target": target, "label": label, "hardwareLabel": hardware,
                        "platforms": platforms})
    return credits


def parse_company_display(raw, ignored_headings, field_values, hardware_field, qualified_credits=None):
    if (not isinstance(raw, str) or not raw or not isinstance(ignored_headings, list)
            or not all(isinstance(value, str) and value for value in ignored_headings)
            or len(set(ignored_headings)) != len(ignored_headings)):
        raise ValueError("Invalid reviewed company presentation")
    # These display labels are local to explicit bold hardware subheadings.
    aliases = {"Genesis/Mega Drive": ["Sega Genesis"], "Jaguar": ["Atari Jaguar"],
               "Genesis and 32X": ["Sega Genesis", "Sega 32X"],
               "Super CD-ROM²": ["PC Engine Super CD-ROM²"]}
    headings = list(re.finditer(r"'''([^'\n]+)'''", raw))
    if [match[1] for match in headings] != ignored_headings:
        raise ValueError("Hardware headings are not the complete exact bold labels")
    for match in headings:
        label = match[1]
        platforms, others, error = hardware_field(label)
        if label in aliases:
            platforms, others, error = aliases[label], [], None
        if (not platforms or others or error or not re.match(
                r"\s*(?:<br\s*/?>|\{\{vgrelease\|)", raw[match.end():], re.I)):
            raise ValueError("Not an explicit standalone hardware credit heading")
        before = raw[:match.start()].rstrip()
        if before and not (before.endswith("}}") or re.search(r"<br\s*/?>$", before, re.I)):
            raise ValueError("Hardware label is embedded in a company value")
    transformed = raw
    if qualified_credits is not None:
        observed = linked_company_hardware_credits(raw)
        if not observed or qualified_credits != observed:
            raise ValueError("Linked company/hardware credits do not match the exact raw field")
        for credit in reversed(observed):
            link = credit['raw'][:credit['raw'].index(']]') + 2]
            transformed = transformed[:credit['rawStart']] + link + transformed[credit['rawEnd']:]
    transformed = re.sub(r"'''([^'\n]+)'''", "\n", transformed)
    code = mwparserfromhell.parse(transformed)
    joined = []
    for link in code.filter_wikilinks(recursive=True):
        if link.text is None or not re.search(r"<br\s*/?>", str(link.text), re.I):
            continue
        original = str(link.text)
        if (re.search(r"\[\[|\{\{|;|\n", original)
                or re.search(r"<(?!(?:br\s*/?>))", original, re.I)):
            raise ValueError("Ambiguous linked company label")
        label = re.sub(r"\s+", " ", re.sub(r"<br\s*/?>", " ", original, flags=re.I)).strip()
        if not label or not all(part.strip() for part in re.split(r"<br\s*/?>", original, flags=re.I)):
            raise ValueError("Empty linked company label")
        joined.append({"target": str(link.title), "originalLabel": original, "label": label})
        link.text = label
    values, error = field_values(str(code))
    if error or not values or (not headings and not joined and not qualified_credits):
        raise ValueError("Company display transform did not establish credits")
    return values, joined
