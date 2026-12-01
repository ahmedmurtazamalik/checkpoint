#!/usr/bin/env python3
"""Audit reported release platforms without inferring verified exclusivity.

An absent PC/mobile claim is not proof that no such release exists. The positive
category therefore means only that every supplied platform claim is recognized
as console/handheld hardware, or as an accompanying release channel/peripheral.
Unknown labels fail closed and remain visible for review.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import re
import unicodedata
from urllib.parse import urlparse


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", value).casefold())


# Deliberately explicit: a label containing "Nintendo", "PlayStation", etc. is
# insufficient. Aliases normalize display labels, never game identities.
_CONSOLE_ALIASES = {
    "NES": ["Nintendo Entertainment System", "Family Computer", "Famicom"],
    "Famicom Disk System": ["Family Computer Disk System"],
    "SNES": ["Super Nintendo Entertainment System", "Super Nintendo", "Super NES", "Super Famicom"],
    "Nintendo 64": ["N64"], "GameCube": ["Nintendo GameCube"],
    # Nintendo groups Lite and OLED as the original Switch software family:
    # https://www.nintendo.com/en-ca/gaming-systems/switch/compare/
    "Wii": [], "Wii U": [],
    "Nintendo Switch": ["Nintendo Switch Lite", "Nintendo Switch OLED", "Nintendo Switch - OLED Model"], "Nintendo Switch 2": [],
    "Game Boy": [], "Game Boy Color": [], "Game Boy Advance": [],
    "Nintendo DS": [],
    # DSiWare requires the enhanced DSi hardware, rather than an original DS:
    # https://www.nintendo.co.jp/corporate/release/2008/081002.html
    # https://www.nintendo.co.jp/corporate/release/2009/090225.html
    "Nintendo DSi": [],
    # Nintendo's own comparison/manual identifies 2DS as 3DS-family hardware
    # playing the same 3DS software in 2D; this is a family display alias:
    # https://www.nintendo.com/eu/media/downloads/systems_7/nintendo_3ds_24/3DS_Family_PDF_table_enGB.pdf
    "Nintendo 3DS": ["Nintendo 3DS family", "Nintendo 2DS", "Nintendo 3DS XL"],
    # Preserve the enhanced software family; New 3DS is not collapsed into
    # original 3DS merely because they share most software:
    # https://www.nintendo.co.jp/corporate/release/en/2014/140829.html
    # https://www.nintendo.com/en-gb/Hardware/Nintendo-3DS-Family/New-Nintendo-2DS-XL/New-Nintendo-2DS-XL-1218651.html
    "New Nintendo 3DS": ["New Nintendo 3DS XL", "New Nintendo 2DS XL"], "Game & Watch series": ["Game & Watch"],
    "NES Classic Edition": [], "Super NES Classic Edition": [], "iQue Player": [],
    # Sony identifies PS one as the same original PlayStation technology/functionality:
    # https://sony.mediaroom.com/2000-09-19-Sony-Computer-Entertainment-America-Continues-to-Drive-Category-Growth-With-Introduction-of-PS-One
    "PlayStation": ["Sony PlayStation", "PlayStation 1", "PS1", "PSone", "PS one", "PlayStation (console)", "PlayStation (video game console)"],
    # Sony identifies Classic as separate 2018 preloaded console hardware:
    # https://sonyinteractive.com/en/press-releases/2018/sony-interactive-entertainment-announces-playstationclassic-available-globally-from-december-3/
    "PlayStation Classic": [],
    "PlayStation 2": ["PS2"], "PlayStation 3": ["PS3"],
    "PlayStation 4": ["PS4"], "PlayStation 5": ["PS5"],
    "PSP": ["PlayStation Portable"], "PS Vita": ["PlayStation Vita"],
    "Xbox": ["Xbox (console)", "Xbox (video game console)"], "Xbox 360": [],
    # Manufacturer's same-game Xbox One family, separate from Xbox Series:
    # https://news.microsoft.com/source/2017/06/11/microsoft-premieres-xbox-one-x-worlds-powerful-console/
    # https://news.xbox.com/en-us/2019/04/16/introducing-the-newest-member-of-the-xbox-one-family-the-xbox-one-s-all-digital-edition/
    "Xbox One": ["Xbox One X", "Xbox One S", "Xbox One S All-Digital Edition"],
    "Xbox Series X|S": ["Xbox Series X and Series S", "Xbox Series X/S", "Xbox Series X", "Xbox Series S"],
    "Sega Genesis": ["Mega Drive/Genesis", "Sega Mega Drive/Genesis", "Sega Genesis/Mega Drive", "Sega Mega Drive", "Mega Drive"],
    "Sega Master System": ["Master System"], "Sega Saturn": ["Saturn"],
    "Dreamcast": ["Sega Dreamcast"], "Sega CD": ["Sega Mega-CD", "Sega CD/Mega CD", "Mega-CD"],
    "Sega 32X": ["32X"], "Game Gear": ["Sega Game Gear"], "SG-1000": [],
    "Atari 2600": [], "Atari 5200": [], "Atari 7800": [], "Atari VCS (2021)": [],
    "Atari Lynx": [], "Atari Jaguar": [], "Atari Jaguar CD": [],
    "TurboGrafx-16": ["PC Engine", "PC Engine/TurboGrafx-16"], "PC Engine SuperGrafx": ["SuperGrafx"],
    "TurboGrafx-CD": ["PC Engine CD-ROM²", "PC Engine CD"],
    # The physical collection identifies the 1991 enhanced CD hardware,
    # distinct from NEC computers and the earlier 1988 CD-ROM expansion:
    # https://consollection.de/model/pc-engine-super-cd-rom2
    "PC Engine Super CD-ROM²": ["PC Engine Super CD-ROM2", "TurboGrafx-16 Super CD-ROM²"],
    # Konami identifies these as regional versions of its preloaded miniature console.
    "PC Engine Mini": ["TurboGrafx-16 mini", "PC Engine CoreGrafx mini", "PC Engine Core Grafx mini"],
    # The Strong's 1992 manufacturer manual is catalogued as console hardware:
    # https://artsandculture.google.com/asset/igF5EZpvxiQ1Gw?hl=en
    "TurboDuo": [],
    # Museum-owned physical artifacts establish console identities, distinct
    # from NEC's similarly named computers and Casio's incompatible PV-2000:
    # https://www.computinghistory.org.uk/det/31248/NEC-PC-FX/
    # https://www.computinghistory.org.uk/det/67122/Casio-PV-1000/
    "PC-FX": ["NEC PC-FX"], "PV-1000": ["Casio PV-1000"],
    "3DO": ["3DO Interactive Multiplayer"], "Philips CD-i": ["CD-i"],
    "ColecoVision": [], "Intellivision": [], "Magnavox Odyssey": [],
    # Museum's own G7000 artifact identifies the European Odyssey 2 variant:
    # https://www.homecomputermuseum.nl/collectie/philips/philips-videopac-g7000/
    "Magnavox Odyssey 2": ["Odyssey²", "Philips Videopac G7000"], "Amiga CD32": [],
    # The HomeComputerMuseum's own collection identifies this 1983 console:
    # https://www.homecomputermuseum.nl/en/collectie/philips/philips-videopac-7400/
    "Philips Videopac+ G7400": ["Philips Videopac+", "Videopac+ G7400"],
    "WonderSwan": [], "WonderSwan Color": [], "Neo Geo AES": [],
    "Neo Geo CD": [], "Neo Geo Pocket": [], "Neo Geo Pocket Color": [],
    # SNK documents the preloaded home systems and the standalone Arcade Stick Pro.
    # https://game.snk-corp.co.jp/press/pdf/131003_01.pdf#page=2
    # https://www.snk-corp.co.jp/us/press/2018/111301/
    # https://www.snk-corp.co.jp/us/neogeoarcadestickpro/upgrade/
    "Neo Geo X": [], "Neo Geo Mini": [], "Neo Geo Arcade Stick Pro": [],
    # https://www.hypermegatech.com/neogeo-edition/
    "Super Pocket": [],
    "Super Cassette Vision": [], "Entex Adventure Vision": [],
    "Pelican VG Pocket": [], "Ouya": [], "Zeebo": [],
    # The manufacturer identifies physical Evercade game cartridges and its
    # Nexus handheld console, with ports playable on all Evercade systems:
    # https://www.youtube.com/watch?v=0peCyV62FYM
    "Evercade": [],
    # Manufacturer identifies the 2015 TV hardware as an Android TV console:
    # https://nvidianews.nvidia.com/_gallery/download_pdf/54f68abd7241c87b11046040/
    # Generic SHIELD, SHIELD Tablet and SHIELD Portable remain distinct.
    "Nvidia Shield TV": ["NVIDIA SHIELD TV", "Nvidia Shield (TV console)"],
    # Samsung's original manual establishes disc games and controller ports;
    # The Strong's own console artifact dates NUON hardware to 2000:
    # https://www.nuon-dome.com/files/n501manual.pdf
    # https://artsandculture.google.com/asset/egHSh9eaNRYHHw?hl=en
    "Nuon": ["NUON"],
    # Hasbro/Nex's joint publisher announcement confirms the December 2023
    # console launch, not a generic phone/Android platform:
    # https://newsroom.hasbro.com/node/34781
    "Nex Playground": [],
    # The Computer History Museum's own donated console artifact:
    # https://www.computerhistory.org/revolution/computer-games/16/210/873
    "Vectrex": [],
    # The Centre for Computing History identifies this as handheld console
    # hardware: https://www.computinghistory.org.uk/det/47352/Bitcorp-Gamate/
    "Gamate": ["Bit Corp Gamate", "Bitcorp Gamate", "Bit Corporation Gamate"],
    # The Centre for Computing History holds the retail handheld console.
    # https://www.computinghistory.org.uk/det/36022/Gizmondo/
    "Gizmondo": [],
    # The original Tiger manual identifies the Game.com cartridge and hardware.
    # https://www.hasbro.com/common/instruct/MKT.PDF#page=9
    "Tiger Game.com": ["Game.com"], "Tiger R-Zone": ["R-Zone"],
    # The Australian developer event documents its European handheld release.
    # https://www.tsumea.com/australasia/australia/news/090607/dissecta-presents-what-a-digiblast
    "digiBlast": ["Nikko digiBlast"],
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
macOS|Mac|OS X|Mac OS X|Classic Mac OS|Mac operating system|Linux|Unix|Berkeley Software Distribution|FreeBSD|OpenBSD|NetBSD|
DOS|MS-DOS|Windows 9x|Universal Windows Platform|OS/2|RISC OS|ChromeOS|DESQview|X Window System|
Commodore 64|Commodore 16|Commodore VIC-20|Commodore Plus/4|Commodore Amiga|Amiga|Amiga 1200|CDTV|AmigaOS 4|MorphOS|AROS|
ZX Spectrum|Amstrad CPC|Atari ST|Atari 520 ST|Atari 8-bit family|MSX|MSX 2|MSX2|FM Towns|FM-7|
Apple II|Apple II series|Apple IIGS|Texas Instruments TI-99/4A|Acorn Archimedes|BBC Micro|Acorn Electron|
NEC PC-8800 series|NEC PC-9800 series|PC-6000 series|PC-6600 series|Sharp X1|Sharp X68000|Sharp MZ-700|
Sharp MZ-2000|TRS-80 Model I|SAM Coupé|Dragon 32/64|Toshiba Pasopia|Basic Master|Sony SMC-70|Thomson MO5|
OLPC XO-1|HP 2100|PC booter|Electronic Delay Storage Automatic Calculator|Donner Model 30|
Android|iOS|iPadOS|IPod touch|Windows Phone|Windows 10 Mobile|Windows Mobile|Pocket PC|mobile phone|mobile game|
N-Gage|BlackBerry 10|BlackBerry Tablet OS|BlackBerry OS|Bada|Symbian|Series 40|Series 30+|Tizen|
Kindle Fire|Kindle Fire HD|Fire OS|Amazon Fire|Nook Color|HarmonyOS NEXT|Palm OS|EPOC|Maemo|MeeGo|webOS|Sharp Zaurus|
Java virtual machine|Java Platform, Micro Edition|tvOS|Apple TV|Roku|LG NetCast|
web browser|browser game|WebGL|Facebook|Google+|Google Chrome|GNOME Web|
Oculus Quest|Meta Quest 2|Meta Quest 3|Meta Quest 3S|Meta Quest Pro|Steam Deck|Steam Frame|Nvidia Shield Tablet|visionOS|
PICO Neo3|PICO Neo3 Link|PICO 4|PICO 4 Pro|PICO 4 Ultra|VIVE XR Elite|VIVE Focus Vision|Samsung Galaxy XR|XREAL AURA|
arcade video game machine|Arcade|PlayChoice-10|Nintendo Super System|Namco System 11|Namco Galaga|
Neo Geo MVS|Neo Geo MVSX|Unico MVS Mini Arcade|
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
    # Google's Stadia service streams games without establishing native hardware.
    # https://blog.google/products-and-platforms/products/stadia/message-on-stadia-streaming-strategy/
    "Stadia": "cloud-streaming",
    # Nintendo's Super Famicom satellite adapter and THQ's drawing tablet.
    # https://www.nintendo.co.jp/kessan/annual0303e.pdf#page=47
    # https://ir.paramount.com/static-files/e3c2dd6a-b8c0-4b32-b42d-55c8525de0e1#page=2
    "Satellaview": "peripheral", "uDraw": "peripheral",
    # Nintendo's Famicom timeline identifies Bandai's Datach as a peripheral.
    # https://www.nintendo.com/jp/famicom/history/index.html
    "Datach Joint ROM System": "peripheral",
}
AUXILIARY_PLATFORMS = {_key(value): value for value in _AUXILIARY}
AUXILIARY_PLATFORMS[_key("Google Stadia")] = "Stadia"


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


def _released_core_counterpart(review) -> bool:
    """Recognize a complete explicit review; do not infer remake equivalence.

    The metadata-review applier checks the guarded field evidence. These local
    checks also keep incomplete, nonplayable, or console-only relationships from
    silently changing counts when this module is used on other inputs.
    """
    if not isinstance(review, dict) or review.get("status") != "not-console-exclusive":
        return False
    releases = review.get("relatedReleases")
    if not isinstance(releases, list) or not releases or not review.get("reason"):
        return False
    for release in releases:
        if not isinstance(release, dict):
            return False
        if release.get("released") is not True or release.get("playableCoreGame") is not True:
            return False
        if not release.get("name") or not release.get("basis"):
            return False
        url = urlparse(str(release.get("sourceUrl") or ""))
        if url.scheme not in {"https", "http"} or not url.netloc:
            return False
        platforms = classify_platforms(release.get("platforms"))
        if not platforms["nonConsolePlatforms"] or platforms["unknownPlatforms"]:
            return False
    return True


def classify_game(game: dict) -> dict:
    """Keep exact-product platforms separate from reviewed core-game coverage."""
    result = classify_platforms(game.get("platforms"))
    result["hardwareStatus"] = result["status"]
    result["reviewedCoreReleaseExclusion"] = _released_core_counterpart(
        game.get("consoleExclusivityReview"))
    if result["reviewedCoreReleaseExclusion"] and result["status"] == "reported-console-only":
        result["status"] = "reviewed-non-console-exclusive"
    return result


def metadata_ready(game: dict) -> bool:
    """Require the compact quality declaration to bind this record and prose."""
    quality = game.get("metadataQuality")
    return (isinstance(quality, dict) and quality.get("status") == "ready"
            and bool(game.get("id")) and quality.get("recordId") == game["id"]
            and quality.get("sourceDescriptionSha256") == hashlib.sha256(
                (game.get("description") or "").encode("utf-8")).hexdigest())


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
        target["metadataReady"] = target.get("metadataReady", False) or metadata_ready(game)
        if _released_core_counterpart(game.get("consoleExclusivityReview")):
            target["consoleExclusivityReview"] = game["consoleExclusivityReview"]
        values = game.get("platforms") or []
        target["platforms"].extend([values] if isinstance(values, str) else values)
    counts, platform_counts, unknown_counts = Counter(), Counter(), Counter()
    ready, pending = 0, []
    for identity, game in grouped.items():
        if game["steam"]:
            continue
        result = classify_game(game)
        counts[result["status"]] += 1
        unknown_counts.update(result["unknownPlatforms"])
        if result["status"] == "reported-console-only":
            platform_counts.update(result["consolePlatforms"])
            if game["metadataReady"]:
                ready += 1
            else:
                pending.append(identity)
    return {
        "definition": "Non-Steam stable record IDs whose supplied platform claims are all recognized console/handheld hardware or accompanying release channels/peripherals, with at least one concrete console/handheld platform, excluding reviewed released non-console versions of the same playable core game. Source-reported console-only coverage after explicit counterpart reviews, not independently verified exclusivity or an exhaustive release history.",
        "nonSteamRecordCount": sum(counts.values()),
        "reportedConsoleOnlyCount": counts["reported-console-only"],
        "metadataReadyConsoleCount": ready,
        "pendingConsoleMetadataReviewCount": len(pending),
        "pendingConsoleMetadataReviewIds": sorted(pending),
        "reviewedNonConsoleExclusiveCount": counts["reviewed-non-console-exclusive"],
        "mixedPlatformCount": counts["mixed"],
        "nonConsoleCount": counts["non-console"],
        "unresolvedPlatformCount": counts["unknown"],
        "missingPlatformCount": counts["missing"],
        "consolePlatformCounts": dict(sorted(platform_counts.items())),
        "unknownPlatformCounts": dict(sorted(unknown_counts.items())),
        "duplicateStableIds": sorted(duplicate_ids),
        "missingIdentityRecordCount": missing_ids,
    }
