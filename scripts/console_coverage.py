#!/usr/bin/env python3
"""Audit reported release platforms without inferring verified exclusivity.

An absent PC/mobile claim is not proof that no such release exists. The positive
category therefore means only that every supplied platform claim is recognized
as console/handheld hardware, or as an accompanying release channel/peripheral.
Unknown labels fail closed and remain visible for review.
"""
from __future__ import annotations

from collections import Counter
import re
import unicodedata


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", value).casefold())


# Deliberately explicit: a label containing "Nintendo", "PlayStation", etc. is
# insufficient. Aliases normalize display labels, never game identities.
_CONSOLE_ALIASES = {
    "NES": ["Nintendo Entertainment System", "Family Computer", "Famicom"],
    "Famicom Disk System": [],
    "SNES": ["Super Nintendo Entertainment System", "Super NES", "Super Famicom"],
    "Nintendo 64": ["N64"], "GameCube": ["Nintendo GameCube"],
    "Wii": [], "Wii U": [], "Nintendo Switch": [], "Nintendo Switch 2": [],
    "Game Boy": [], "Game Boy Color": [], "Game Boy Advance": [],
    "Nintendo DS": ["Nintendo DSi"], "Nintendo 3DS": ["Nintendo 3DS family"],
    "New Nintendo 3DS": [], "Game & Watch series": ["Game & Watch"],
    "NES Classic Edition": [], "Super NES Classic Edition": [], "iQue Player": [],
    "PlayStation": ["Sony PlayStation", "PS1", "PlayStation (console)", "PlayStation (video game console)"],
    "PlayStation 2": ["PS2"], "PlayStation 3": ["PS3"],
    "PlayStation 4": ["PS4"], "PlayStation 5": ["PS5"],
    "PSP": ["PlayStation Portable"], "PS Vita": ["PlayStation Vita"],
    "Xbox": ["Xbox (console)", "Xbox (video game console)"], "Xbox 360": [], "Xbox One": [],
    "Xbox Series X|S": ["Xbox Series X and Series S", "Xbox Series X/S", "Xbox Series X", "Xbox Series S"],
    "Sega Genesis": ["Sega Genesis/Mega Drive", "Sega Mega Drive", "Mega Drive"],
    "Sega Master System": ["Master System"], "Sega Saturn": ["Saturn"],
    "Dreamcast": ["Sega Dreamcast"], "Sega CD": ["Sega CD/Mega CD", "Mega-CD"],
    "Sega 32X": ["32X"], "Game Gear": ["Sega Game Gear"], "SG-1000": [],
    "Atari 2600": [], "Atari 5200": [], "Atari 7800": [],
    "Atari Lynx": [], "Atari Jaguar": [], "Atari Jaguar CD": [],
    "TurboGrafx-16": ["PC Engine"], "PC Engine SuperGrafx": ["SuperGrafx"],
    "TurboGrafx-CD": ["PC Engine CD-ROM²", "PC Engine CD"],
    "3DO": ["3DO Interactive Multiplayer"], "Philips CD-i": ["CD-i"],
    "ColecoVision": [], "Intellivision": [], "Magnavox Odyssey": [],
    "Magnavox Odyssey 2": ["Odyssey²"], "Amiga CD32": [],
    "WonderSwan": [], "WonderSwan Color": [], "Neo Geo AES": [],
    "Neo Geo CD": [], "Neo Geo Pocket": [], "Neo Geo Pocket Color": [],
    "Super Cassette Vision": [], "Entex Adventure Vision": [],
    "Pelican VG Pocket": [], "Ouya": [], "Zeebo": [],
    # The Centre for Computing History identifies this as handheld console
    # hardware: https://www.computinghistory.org.uk/det/47352/Bitcorp-Gamate/
    "Gamate": ["Bit Corp Gamate", "Bitcorp Gamate", "Bit Corporation Gamate"],
}
CONSOLE_PLATFORMS = {
    _key(alias): canonical
    for canonical, aliases in _CONSOLE_ALIASES.items()
    for alias in [canonical, *aliases]
}

# These are known releases outside the console/handheld scope, including arcade
# games and historical home computers. Phone/game hybrids remain mobile here.
_NON_CONSOLE = """
Windows|Microsoft Windows|PC (Microsoft Windows)|PC|personal computer|IBM Personal Computer|IBM PC compatible|
macOS|Mac|OS X|Mac OS X|Classic Mac OS|Mac operating system|Linux|Unix|Berkeley Software Distribution|
DOS|MS-DOS|Windows 9x|Universal Windows Platform|OS/2|RISC OS|ChromeOS|DESQview|X Window System|
Commodore 64|Commodore 16|Commodore VIC-20|Commodore Plus/4|Commodore Amiga|Amiga|Amiga 1200|CDTV|
ZX Spectrum|Amstrad CPC|Atari ST|Atari 520 ST|Atari 8-bit family|MSX|MSX 2|MSX2|FM Towns|FM-7|
Apple II|Apple II series|Apple IIGS|Texas Instruments TI-99/4A|Acorn Archimedes|BBC Micro|Acorn Electron|
NEC PC-8800 series|NEC PC-9800 series|PC-6000 series|PC-6600 series|Sharp X1|Sharp X68000|Sharp MZ-700|
Sharp MZ-2000|TRS-80 Model I|SAM Coupé|Dragon 32/64|Toshiba Pasopia|Basic Master|Sony SMC-70|Thomson MO5|
OLPC XO-1|HP 2100|PC booter|Electronic Delay Storage Automatic Calculator|Donner Model 30|
Android|iOS|iPadOS|IPod touch|Windows Phone|Windows 10 Mobile|Windows Mobile|Pocket PC|mobile phone|mobile game|
N-Gage|BlackBerry 10|BlackBerry Tablet OS|BlackBerry OS|Bada|Symbian|Series 40|Series 30+|Tizen|
Kindle Fire HD|Fire OS|Amazon Fire|Nook Color|HarmonyOS NEXT|Palm OS|EPOC|Maemo|MeeGo|webOS|Sharp Zaurus|
Java virtual machine|Java Platform, Micro Edition|tvOS|Apple TV|Roku|
web browser|browser game|WebGL|Facebook|Google+|Google Chrome|GNOME Web|
arcade video game machine|Arcade|PlayChoice-10|Nintendo Super System|Namco System 11|Namco Galaga|
watch|calculator
"""
NON_CONSOLE_PLATFORMS = {_key(value): value.strip() for value in _NON_CONSOLE.split("|") if value.strip()}

# These identify distribution channels/accessories rather than release hardware.
# They do not establish console status on their own, but do not invalidate an
# accompanying concrete console release either.
_AUXILIARY = {
    "Virtual Console": "release-channel", "WiiWare": "release-channel",
    "DSiWare": "release-channel", "PlayStation Store": "release-channel",
    "Xbox Network": "release-channel", "Xbox Live Arcade": "release-channel",
    "Nintendo e-Reader": "peripheral", "Super Game Boy": "peripheral",
    "PlayStation VR": "peripheral", "PlayStation VR2": "peripheral",
}
AUXILIARY_PLATFORMS = {_key(value): value for value in _AUXILIARY}


def classify_platforms(platforms) -> dict:
    """Account for every claimed label; never guess a platform from a title."""
    if platforms is None:
        platforms = []
    elif isinstance(platforms, str):
        platforms = [platforms]
    console, non_console, auxiliary, unknown, reported = [], [], [], [], []
    for value in platforms:
        if isinstance(value, str):
            value = value.strip()
            if not value:
                continue
        else:
            value = repr(value)
        if value in reported:
            continue
        reported.append(value)
        key = _key(value)
        if key in CONSOLE_PLATFORMS:
            console.append(CONSOLE_PLATFORMS[key])
        elif key in NON_CONSOLE_PLATFORMS:
            non_console.append(value)
        elif key in AUXILIARY_PLATFORMS:
            auxiliary.append(AUXILIARY_PLATFORMS[key])
        else:
            unknown.append(value)
    if not reported:
        status = "missing"
    elif console and non_console:
        status = "mixed"
    elif unknown or (auxiliary and not console and not non_console):
        status = "unknown"
    elif console:
        status = "reported-console-only"
    else:
        status = "non-console"
    return {
        "status": status,
        "reportedPlatforms": reported,
        "consolePlatforms": list(dict.fromkeys(console)),
        "nonConsolePlatforms": non_console,
        "auxiliaryPlatforms": list(dict.fromkeys(auxiliary)),
        "unknownPlatforms": unknown,
    }


def coverage_summary(catalog: list[dict]) -> dict:
    """Count non-Steam stable record IDs, combining duplicate-ID evidence.

    The builder handles exact cross-source identities upstream. This audit never
    merges separate IDs based on a title, a franchise, or a remake relationship.
    Missing identities cannot contribute to the milestone count.
    """
    grouped, duplicate_ids, missing_ids = {}, set(), 0
    for game in catalog:
        identity = game.get("id")
        if not identity:
            missing_ids += 1
            continue
        if identity in grouped:
            duplicate_ids.add(identity)
        target = grouped.setdefault(identity, {"steam": False, "platforms": []})
        target["steam"] = target["steam"] or bool(game.get("steamId")) or str(identity).startswith("steam-")
        values = game.get("platforms") or []
        target["platforms"].extend([values] if isinstance(values, str) else values)
    counts, platform_counts, unknown_counts = Counter(), Counter(), Counter()
    for game in grouped.values():
        if game["steam"]:
            continue
        result = classify_platforms(game["platforms"])
        counts[result["status"]] += 1
        unknown_counts.update(result["unknownPlatforms"])
        if result["status"] == "reported-console-only":
            platform_counts.update(result["consolePlatforms"])
    return {
        "definition": "Non-Steam stable record IDs whose supplied platform claims are all recognized console/handheld hardware or accompanying release channels/peripherals, with at least one concrete console/handheld platform. Source-reported console-only coverage, not independently verified exclusivity or an exhaustive release history.",
        "nonSteamRecordCount": sum(counts.values()),
        "reportedConsoleOnlyCount": counts["reported-console-only"],
        "mixedPlatformCount": counts["mixed"],
        "nonConsoleCount": counts["non-console"],
        "unresolvedPlatformCount": counts["unknown"],
        "missingPlatformCount": counts["missing"],
        "consolePlatformCounts": dict(sorted(platform_counts.items())),
        "unknownPlatformCounts": dict(sorted(unknown_counts.items())),
        "duplicateStableIds": sorted(duplicate_ids),
        "missingIdentityRecordCount": missing_ids,
    }
