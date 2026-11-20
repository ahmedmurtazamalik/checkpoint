#!/usr/bin/env python3
"""Build an additive, source-bound gameplay overlay for the existing catalog.

This is deliberately a phrase extractor, not a description generator. It reads
the original description and exact-QID Wikipedia introduction/gameplay caches;
it never reads authored discovery summaries, titles as feature evidence, plot,
reviews or reception. No source prose or existing tags are replaced.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import gzip
import hashlib
import html
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import re
import sys
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
RULESET_VERSION = "2026-11-20.1"
CACHE_DIRS = [ROOT / path for path in (
    ".cache/release-platforms/wikipedia",
    ".cache/console-expansion/wikipedia",
    ".cache/description-rewrite/wikipedia",
)]


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def key(text: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", " ", text.casefold().replace("&", " and ")).strip()
    normalized = re.sub(r"\brogue like\b", "roguelike", normalized)
    normalized = re.sub(r"\brogue lite\b", "roguelite", normalized)
    return {"permadeath": "perma death", "soulslike": "souls like", "non linear": "nonlinear",
            "real time strategy": "rts", "deck building": "deckbuilding", "science fiction": "sci fi",
            "single player": "singleplayer", "multi player": "multiplayer", "cooperative": "co op"}.get(normalized, normalized)


@dataclass(frozen=True)
class Rule:
    name: str
    pattern: str
    tags: tuple[str, ...]


# An occurrence must describe this game's play, not merely mention a word such
# as "fantasy", "racing" or "craft" in a story, title, review or comparison.
RULES = [
    Rule("metroidvania", r"\bmetroidvania(?:s)?\b", ("Metroidvania",)),
    Rule("soulslike", r"\bsouls[- ]?like\b", ("Souls-like",)),
    Rule("roguelike-deckbuilder", r"\brogue[- ]?like\s+deck[- ]?build(?:er|ing)\b", ("Roguelike Deckbuilder",)),
    Rule("roguelike", r"\brogue[- ]?like\b", ("Roguelike",)),
    Rule("roguelite", r"\brogue[- ]?lite\b", ("Roguelite",)),
    Rule("dungeon-crawler", r"\bdungeon[- ]crawl(?:er|ing)\b", ("Dungeon Crawler",)),
    Rule("action-rpg", r"\baction[- ]role[- ]playing\b|\baction\s+RPG\b", ("Action RPG",)),
    Rule("tactical-rpg", r"\btactical\s+(?:role[- ]playing|RPG)\b", ("Tactical RPG",)),
    Rule("strategy-rpg", r"\bstrategy\s+(?:role[- ]playing|RPG)\b", ("Strategy RPG",)),
    Rule("jrpg", r"\b(?:Japanese\s+role[- ]playing\s+(?:video\s+)?game|JRPG)\b", ("JRPG",)),
    Rule("crpg", r"\bCRPG\b", ("CRPG",)),
    Rule("turn-based-combat", r"\bturn[- ]based\s+(?:tactical\s+)?(?:combat|battles?|fighting)\b|\b(?:combat|battles?|battle\s+system)\s+(?:is|are|uses?)\s+(?:an?\s+)?turn[- ]based\b", ("Turn-Based Combat",)),
    Rule("turn-based-tactics", r"\bturn[- ]based\s+tactics\b", ("Turn-Based Tactics",)),
    Rule("turn-based-strategy", r"\bturn[- ]based\s+strategy\b", ("Turn-Based Strategy",)),
    Rule("real-time-strategy", r"\breal[- ]time\s+strategy\b", ("RTS",)),
    Rule("real-time-pause", r"\breal[- ]time\s+(?:combat\s+)?with\s+(?:a\s+)?pause\b|\bpausable\s+real[- ]time\s+combat\b", ("Real-Time with Pause",)),
    Rule("party-rpg", r"\bparty[- ]based\s+(?:role[- ]playing|RPG)\b", ("Party-Based RPG",)),
    Rule("grand-strategy", r"\bgrand\s+strategy\b", ("Grand Strategy",)),
    Rule("4x", r"\b4X\s+(?:strategy|game)\b", ("4X",)),
    Rule("tower-defense", r"\btower[- ]defen[cs]e\b", ("Tower Defense",)),
    Rule("deckbuilding", r"\bdeck[- ]build(?:ing|er)\b", ("Deckbuilding",)),
    Rule("card-game", r"\b(?:collectible\s+|trading\s+|digital\s+)?card[- ](?:video\s+)?game\b", ("Card Game",)),
    Rule("board-game", r"\b(?:digital\s+)?board[- ](?:video\s+)?game\b", ("Board Game",)),
    Rule("auto-battler", r"\bauto[- ]battler\b", ("Auto Battler",)),
    Rule("moba", r"\b(?:multiplayer\s+online\s+battle\s+arena|MOBA)\b", ("MOBA",)),
    Rule("mmorpg", r"\b(?:massively\s+multiplayer\s+online\s+role[- ]playing|MMORPG)\b", ("MMORPG",)),
    Rule("battle-royale", r"\bbattle\s+royale\s+(?:(?:video\s+)?game|mode|shooter)\b", ("Battle Royale",)),
    Rule("hero-shooter", r"\bhero[- ]shooter\b", ("Hero Shooter",)),
    Rule("fps", r"\bfirst[- ]person\s+shooter\b", ("FPS",)),
    Rule("third-person-shooter", r"\bthird[- ]person\s+shooter\b", ("Third-Person Shooter",)),
    Rule("top-down-shooter", r"\btop[- ]down\s+shooter\b", ("Top-Down Shooter",)),
    Rule("twin-stick", r"\btwin[- ]stick\s+shooter\b", ("Twin Stick Shooter",)),
    Rule("shoot-em-up", r"\bshoot\s*['’]?em[- ]?up\b|\b(?:vertically|horizontally)[- ]scrolling\s+shooter\b|\b(?:vertical|horizontal|fixed|multidirectional|scrolling)\s+shooter\b", ("Shoot Em Up",)),
    Rule("bullet-hell", r"\bbullet[- ]hell\b", ("Bullet Hell",)),
    Rule("looter-shooter", r"\blooter[- ]shooter\b", ("Looter Shooter",)),
    Rule("arena-shooter", r"\barena[- ]shooter\b", ("Arena Shooter",)),
    Rule("tactical-shooter", r"\btactical[- ]shooter\b", ("Tactical Shooter",)),
    Rule("beat-em-up", r"\bbeat\s*['’]?em[- ]?up\b", ("Beat em up",)),
    Rule("hack-slash", r"\bhack[- ]and[- ]slash\b|\bhack\s*(?:&|and)\s*slash\b", ("Hack and Slash",)),
    Rule("melee", r"\bmelee[- ]combat\b", ("Melee",)),
    Rule("swordplay", r"\bsword[- ]?(?:fighting|combat|play)\b", ("Swordplay",)),
    Rule("martial-arts", r"\bmartial[- ]arts\s+(?:fighting|combat|game)\b", ("Martial Arts",)),
    Rule("magic-combat", r"\b(?:players?|you)\s+(?:can\s+|must\s+)?cast\s+(?:magic\s+)?spells\b", ("Magic",)),
    Rule("2d-fighter", r"\b(?:2[- ]?D|two[- ]dimensional)\s+fighting\s+(?:video\s+)?game\b", ("2D Fighter",)),
    Rule("3d-fighter", r"\b(?:3[- ]?D|three[- ]dimensional)\s+fighting\s+(?:video\s+)?game\b", ("3D Fighter",)),
    Rule("stealth", r"\bstealth[- ](?:action\s+|based\s+)?(?:video\s+)?game\b|\bstealth\s+(?:mechanics|gameplay)\b", ("Stealth",)),
    Rule("2d-platformer", r"\b(?:2[- ]?D|two[- ]dimensional|side[- ]scrolling)\s+(?:action[- ]|puzzle[- ])?(?:platformer|platform(?:ing|\s+(?:video\s+)?game))\b", ("2D Platformer",)),
    Rule("3d-platformer", r"\b(?:3[- ]?D|three[- ]dimensional)\s+(?:action[- ]|puzzle[- ])?(?:platformer|platform(?:ing|\s+(?:video\s+)?game))\b", ("3D Platformer",)),
    Rule("puzzle-platformer", r"\bpuzzle[- ]platform(?:er|ing|\s+(?:video\s+)?game)\b", ("Puzzle Platformer",)),
    Rule("puzzle-solving", r"\bpuzzle[- ]solving\b|\b(?:players?|you)\s+(?:can\s+|must\s+)?solve\s+(?:various\s+|environmental\s+)?puzzles\b", ("Puzzle",)),
    Rule("precision-platformer", r"\bprecision\s+platform(?:er|ing)\b", ("Precision Platformer",)),
    Rule("platformer", r"\bplatformer\b|\bplatform\s+(?:video\s+)?game\b", ("Platformer",)),
    Rule("point-click", r"\bpoint(?:[- ]and[- ]|\s*&\s*)click[- ](?:adventure|game|puzzle|narrative|escape)\b", ("Point and Click",)),
    Rule("visual-novel", r"\bvisual[- ]novel\b", ("Visual Novel",)),
    Rule("interactive-fiction", r"\binteractive\s+fiction\b", ("Interactive Fiction",)),
    Rule("dating-sim", r"\bdating\s+sim(?:ulator|ulation)?\b", ("Dating Sim",)),
    Rule("walking-simulator", r"\bwalking\s+simulator\b", ("Walking Simulator",)),
    Rule("survival-horror", r"\bsurvival[- ]horror\b", ("Survival Horror",)),
    Rule("psychological-horror", r"\bpsychological[- ]horror\b", ("Psychological Horror",)),
    Rule("rhythm", r"\brhythm[- ](?:based\s+)?(?:video\s+)?game\b", ("Rhythm",)),
    Rule("racing-sim", r"\b(?:racing\s+sim(?:ulator|ulation)?|sim\s+racing)\b", ("Racing Sim",)),
    Rule("racing", r"\bracing\s+(?:video\s+)?game\b", ("Racing",)),
    Rule("combat-racing", r"\bcombat[- ]racing\b", ("Combat Racing",)),
    Rule("vehicular-combat", r"\bvehicular\s+combat\b", ("Vehicular Combat",)),
    Rule("flight-simulator", r"\bflight\s+sim(?:ulator|ulation)\b", ("Flight",)),
    Rule("space-sim", r"\bspace\s+(?:combat\s+)?sim(?:ulator|ulation)\b", ("Space Sim",)),
    Rule("city-builder", r"\bcity[- ]build(?:ing|er)\b", ("City Builder",)),
    Rule("colony-sim", r"\bcolony\s+sim(?:ulator|ulation)?\b", ("Colony Sim",)),
    Rule("farming-sim", r"\bfarming\s+sim(?:ulator|ulation)?\b", ("Farming Sim",)),
    Rule("life-sim", r"\blife\s+sim(?:ulator|ulation)?\b", ("Life Sim",)),
    Rule("immersive-sim", r"\bimmersive\s+sim(?:ulator|ulation)?\b", ("Immersive Sim",)),
    Rule("base-building", r"\bbase[- ]building\b|\b(?:players?|you)\s+(?:can\s+|must\s+)?build\s+(?:their\s+|your\s+)?bases\b", ("Base Building",)),
    Rule("resource-management", r"\bresource\s+management\b|\b(?:players?|you)\s+(?:must\s+|can\s+)?manage\s+(?:(?:their|your|limited)\s+)?resources\b", ("Resource Management",)),
    Rule("crafting", r"\bcrafting\s+(?:system|mechanics|gameplay)\b|\b(?:players?|you)\s+(?:can\s+|must\s+)?craft\s+(?:weapons|tools|equipment|items)\b", ("Crafting",)),
    Rule("procedural-generation", r"\bprocedurally[- ]generated\s+(?:levels|worlds?|dungeons?|maps?|environments?|terrain)\b|\bprocedural\s+(?:level\s+|world\s+)?generation\b", ("Procedural Generation",)),
    Rule("permadeath", r"\bperma[- ]?death\b|\bpermanent\s+(?:character\s+)?death\s+(?:mechanic|system)\b", ("Perma Death",)),
    Rule("open-world", r"\bopen[- ]world\s+(?:(?:action|adventure|role[- ]playing|racing|sandbox|survival)\s+)?(?:video\s+)?game\b|\b(?:features?|explore|exploring|set in)\s+(?:an?\s+)?open[- ]world\b", ("Open World",)),
    Rule("nonlinear", r"\bnon[- ]linear\s+(?:gameplay|progression|level\s+design|structure|exploration)\b", ("Nonlinear",)),
    Rule("exploration", r"\b(?:focus|emphasis)\s+on\s+(?:world\s+)?exploration\b|\bexploration[- ](?:based|focused)\b|\b(?:players?|you)\s+(?:can\s+|must\s+)?explore\s+(?:the\s+|a\s+|an\s+)?(?:world|island|city|environment|dungeon|planet|castle|landscape)\b", ("Exploration",)),
    Rule("collectathon", r"\bcollect[- ]?a[- ]?thon\b", ("Collectathon",)),
    Rule("parkour", r"\bparkour\s+(?:mechanics|gameplay|system|moves|platforming)\b|\bparkour[- ](?:based|focused)\b", ("Parkour",)),
    Rule("character-customization", r"\bcharacter\s+customi[sz]ation\b|\b(?:players?|you)\s+(?:can\s+)?customi[sz]e\s+(?:their\s+|your\s+)?characters?\b", ("Character Customization",)),
    Rule("multiple-endings", r"\bmultiple\s+endings\b|\b(?:two|three|four|five|six|seven|eight|nine|ten|several|different)\s+(?:possible\s+)?endings\b", ("Multiple Endings",)),
    Rule("branching-narrative", r"\bbranching\s+(?:narrative|storyline|story\s+paths?)\b", ("Choices Matter",)),
    Rule("bullet-time", r"\bbullet[- ]time\s+(?:mechanic|system|effect|mode)\b", ("Bullet Time",)),
    Rule("boss-rush", r"\bboss[- ]rush\s+(?:game|mode)\b", ("Boss Rush",)),
    Rule("time-attack", r"\btime[- ]attack\s+(?:game|mode|races?|challenges?)\b", ("Time Attack",)),
    Rule("pixel-art", r"\bpixel[- ]graphics\b|\b(?:pixel[- ]art|pixelated)\s+(?:graphics|visuals|style|aesthetic|animation|sprites|backgrounds|environments|characters|game|platformer)\b", ("Pixel Graphics",)),
    Rule("hand-drawn", r"\bhand[- ]drawn\s+(?:graphics|art|animation|visuals|backgrounds|characters|environments|sprites)\b", ("Hand-drawn",)),
    Rule("2d-graphics", r"\b(?:2[- ]?D|two[- ]dimensional)\s+(?:graphics|visuals|sprites)\b", ("2D",)),
    Rule("3d-graphics", r"\b(?:3[- ]?D|three[- ]dimensional)\s+(?:graphics|visuals|environments|world)\b", ("3D",)),
    Rule("isometric", r"\bisometric\s+(?:perspective|view|graphics|projection)\b", ("Isometric",)),
    Rule("first-person", r"\b(?:played|viewed|seen|controlled)\s+(?:primarily\s+|mainly\s+)?(?:from|in|through)\s+(?:an?\s+|the\s+)?first[- ]person\s+(?:perspective|viewpoint|view)\b|\bplayers?\s+(?:assume|adopt)\s+(?:an?\s+)?first[- ]person\s+(?:perspective|viewpoint|view)\b", ("First-Person",)),
    Rule("third-person", r"\b(?:played|viewed|seen|controlled)\s+(?:primarily\s+|mainly\s+)?(?:from|in|through)\s+(?:an?\s+|the\s+)?third[- ]person\s+(?:perspective|viewpoint|view)\b|\bplayers?\s+(?:assume|adopt)\s+(?:an?\s+)?third[- ]person\s+(?:perspective|viewpoint|view)\b", ("Third Person",)),
    Rule("dark-fantasy", r"\bdark[- ]fantasy\s+(?:setting|world|game|action|role[- ]playing)\b", ("Dark Fantasy",)),
    Rule("science-fiction", r"\b(?:sci[- ]fi|science[- ]fiction)\s+(?:setting|world|game|action|shooter|role[- ]playing)\b", ("Sci-fi",)),
    Rule("cyberpunk", r"\bcyberpunk\s+(?:setting|world|game|city|action|role[- ]playing)\b", ("Cyberpunk",)),
]
COMPILED_RULES = [(rule, re.compile(rule.pattern, re.I)) for rule in RULES]

# False negatives are preferable to promoting another game's feature, an
# absent mechanic, a review quote, a minigame or an announced feature to a tag.
REJECT = re.compile(
    r"\b(?:not|never|no|without|lacks?|unlike|compared|rather than|instead of|whereas|"
    r"similar|similarly|resembles?|resembling|reminiscent of|in contrast|as opposed to|"
    r"inspired|as with|in the same way as|in (?:the )?(?:vein|vain) of|mimicked|based on|"
    r"another game|a separate game|predecessors?|successors?|previous games?|"
    r"earlier games?|the sequel|fans of|for fans|influenced by|"
    r"mini[- ]?games?|bonus games?|side activities|will feature|planned to|same name|"
    r"version|adaptation|remake|port|DLC|downloadable|expansions?|add[- ]?ons?|standalone|"
    r"reviewers?|critics?|reviews?|awards?|praise|praised|responses|acclaim|criticism|"
    r"commended|lauded|ratings|reputation|precursor to|progenitor of|paved the way|"
    r"originally designed for|introduced in|first used in|borrowed from|borrows|known for|"
    r"homage to|pays homage|such as|than|development|developing|developed a|"
    r"called|titled|developer of|worked on|contributed to|wanted to|intended to|"
    r"spin[- ]off|follow[- ]up|continued with|transitioning to|stayed away|"
    r"well[- ]received|received (?:positive|negative|mixed|favorable|favourable)|"
    r"critical (?:reception|response)|commercial(?:ly)?|critically|"
    r"IGN|GameSpot|Eurogamer)\b|(?<![-\w])like\b", re.I)
OTHER_SCOPE = re.compile(r"\b(?:in|from|of)\s+(?:the\s+)?(?:original|previous|first|earlier)\s+(?:game|installment|instalment)\b", re.I)
SECTION_FORBIDDEN = re.compile(r"\b(?:plot|synopsis|story|setting|premise|development|design|editor|modding|mods|DLC|downloadable|expansions?|add[- ]?ons?|standalone|release|reception|reviews?|sales|awards?|legacy|soundtrack|music|references|external links)\b", re.I)
GAMEPLAY_HEADING = re.compile(r"\b(?:game\s*play|mechanics|combat|battle system|game modes?)\b", re.I)
GENERAL = {key(tag) for tag in ("Action", "Adventure", "RPG", "Strategy", "Simulation", "Casual", "Indie", "Singleplayer", "Multiplayer", "Co-op", "2D", "3D", "Great Soundtrack", "Early Access", "Free to Play")}
_CORPUS_HELPER = None
_PLATFORM_HELPER = None
STYLE_RULES = {"pixel-art", "hand-drawn", "2d-graphics", "3d-graphics", "isometric", "first-person", "third-person"}
STYLE_INCIDENTAL = re.compile(r"\b(?:levels?|stages?|segments?|sections?|sequences?|cutscenes?|trailers?|cinematics?|development|developers?|team|adapting|designed|optional|bonus)\b|\bswitch(?:es|ed|ing)?\s+(?:into|to|between)\b", re.I)
DIRECT_MECHANIC_RULES = {"turn-based-combat", "real-time-pause", "melee", "swordplay", "martial-arts", "magic-combat",
                        "puzzle-solving", "base-building", "resource-management", "crafting", "procedural-generation",
                        "permadeath", "open-world", "nonlinear", "exploration", "parkour", "character-customization",
                        "multiple-endings", "branching-narrative", "bullet-time", "boss-rush", "time-attack"}
GENRE_RULES = {rule.name for rule in RULES} - STYLE_RULES - DIRECT_MECHANIC_RULES
GENRE_INCIDENTAL = re.compile(r"\b(?:levels?|stages?|segments?|sections?|sequences?|elements?|market|conventions?|tropes?|optional|bonus|modes?)\b", re.I)
MODE_PLATFORM_QUALIFIER = re.compile(r"\b(?:version|Windows|macOS|Linux|PC|DOS|Wii|PlayStation|PS[1-5]|Xbox|Nintendo|Switch|Game Boy|GameCube|PSP|Vita|Dreamcast|Genesis|Mega Drive|Saturn|Sega|SNES|NES|GBA|DS|3DS|iOS|Android|consoles?)\b", re.I)
RISKY_NARRATIVE_GENRES = {"mmorpg", "moba", "board-game"}
DLC_SCOPE = re.compile(r"\b(?:DLC|downloadable|expansions?|add[- ]?ons?|standalone)\b", re.I)


def incidental_genre_comparison(rule_name: str, sentence: str, start: int, end: int) -> bool:
    """Presentation analogies do not classify the whole game's genre."""
    if rule_name == "flight-simulator" and re.search(r"\bakin\s+to\b", sentence[:start], re.I):
        return True
    if rule_name == "visual-novel" and re.match(
            r"[- ](?:style|styled)\s+(?:(?:short|voiced|animated|story|narrative|cinematic)\s+){0,3}"
            r"(?:dialogues?|cutscenes?|sequences?|interactions?|format|presentation)\b", sentence[end:], re.I):
        return True
    return False


def own_genre_classification(game: dict, passage: dict, sentence: str, match_start: int) -> bool:
    """Risky genres require an own-product 'X is a ...' classification.

    A fictional MMORPG inside a story, a board-game prototype or a MOBA made
    in a level editor is not the published game's genre. Exact page identity
    establishes the subject of its opening introduction assertion; elsewhere
    require the actual product name or an explicit this-game subject.
    """
    prefix = sentence[:match_start]
    predicate = re.search(r"\bis\s+([^.;:!?]*)$", prefix, re.I)
    if not predicate:
        return False
    adjectives = predicate[1].strip()
    if not re.fullmatch(r"[\w -]{0,70}", adjectives):
        return False
    if re.search(r"\b(?:in|of|about|set|story|game|simulator|simulation|fictional|abandoned|build|control|ruins|world)\b", adjectives, re.I):
        return False
    if passage["section"] == "Introduction":
        return True
    subject = key(prefix[:predicate.start()].strip())
    expected = key(game.get("name", ""))
    return subject in {"it", "this game", "the game"} or bool(expected and subject == expected)


class SourceHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.suppressed = 0
        self.heading = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.suppressed += 1
        if tag in {"p", "div", "li", "br"}:
            self.parts.append("\n")
        if re.fullmatch(r"h[1-6]", tag):
            self.parts.append("\n[")
            self.heading = True

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.suppressed:
            self.suppressed -= 1
        if re.fullmatch(r"h[1-6]", tag) and self.heading:
            self.parts.append("]\n")
            self.heading = False
        if tag in {"p", "div", "li"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.suppressed:
            self.parts.append(data)


def plain(text: str) -> str:
    parser = SourceHTML()
    parser.feed(text)
    return html.unescape("".join(parser.parts)).replace("\xa0", " ")


def source_description_passages(text: str) -> Iterable[tuple[str, str]]:
    """Only the opening/gameplay text; bracketed plot/reception stays excluded."""
    text = plain(text)
    headings = list(re.finditer(r"^\s*\[([^]\n]+)\]\s*$", text, re.M))
    introduction = text[:headings[0].start()] if headings else text
    if introduction.strip():
        yield "Source description", introduction.strip()
    scope = False
    for index, match in enumerate(headings):
        heading = match[1].strip()
        if SECTION_FORBIDDEN.search(heading):
            scope = False
        elif GAMEPLAY_HEADING.search(heading):
            scope = True
        # Plain headings have no hierarchy, so unknown sections fail closed.
        else:
            scope = False
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        if scope and text[match.end():end].strip():
            yield heading, text[match.end():end].strip()


def revision_gameplay_sections(text: str, *, prose_transform) -> tuple[str, list[dict]]:
    """Parse only intro/gameplay, preserving nested gameplay heading scope.

    Avoid parsing long plot, reception and release sections that are never
    eligible evidence. The selected text and transformations match the shared
    source-corpus extractor, with a narrower gameplay-only scope.
    """
    headings = list(re.finditer(r"^(={2,6})\s*(.*?)\s*\1\s*$", text, re.M))
    intro = prose_transform(text[:headings[0].start()] if headings else text)
    sections, parents = [], []
    for index, match in enumerate(headings):
        level, heading = len(match[1]), match[2].strip()
        while parents and parents[-1][0] >= level:
            parents.pop()
        parent_scope = parents[-1][1] if parents else False
        scope = False if SECTION_FORBIDDEN.search(heading) else bool(GAMEPLAY_HEADING.search(heading) or parent_scope)
        parents.append((level, scope))
        if not scope:
            continue
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        prose = prose_transform(text[match.end():end])
        if prose:
            sections.append({"heading": heading, "kind": "gameplay", "text": prose})
    return intro, sections


def infobox_mode_passage(data: dict, game: dict) -> dict | None:
    """Read explicit labels from one exact-identity game's frozen infobox."""
    global _PLATFORM_HELPER
    raw = data.get("revisionWikitext") or ""
    if not raw or sha256(raw) != data.get("revisionWikitextSha256"):
        return None
    if _PLATFORM_HELPER is None:
        scripts_path = str(ROOT / "scripts")
        if scripts_path not in sys.path:
            sys.path.insert(0, scripts_path)
        spec = importlib.util.spec_from_file_location("gameplay_platform_helper", ROOT / "scripts/enrich-release-platforms.py")
        _PLATFORM_HELPER = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_PLATFORM_HELPER)
    helper = _PLATFORM_HELPER
    boxes = helper.infoboxes(helper.remove_refs(raw))
    if len(boxes) != 1:
        return None
    box = boxes[0]
    infobox_title = box.get("title") or box.get("name")
    if infobox_title:
        expected, actual = helper.title_identity_key(game["name"]), helper.title_identity_key(infobox_title)
        if not expected or not actual or expected != actual:
            return None
    field = box.get("modes") or box.get("mode") or ""
    if not field or re.search(r"\b(?:not|no|without|unsupported|unreleased|planned|cancelled|canceled|discontinued|formerly|removed|closed|shut down)\b", helper.remove_refs(field), re.I):
        return None
    text = helper.plain_wikitext(field)
    # A title's Wii-only multiplayer does not establish multiplayer for its
    # Steam/PC edition. Keep ambiguous per-platform mode fields unresolved.
    if MODE_PLATFORM_QUALIFIER.search(text) or DLC_SCOPE.search(text) or re.search(r"\bonly\b", text, re.I):
        return None
    labels = []
    for tag, pattern in (("Singleplayer", r"\bsingle[- ]player\b"),
                         ("Multiplayer", r"\bmulti[- ]?player\b"),
                         ("Co-op", r"\bco[- ]?op(?:erative)?\b")):
        match = re.search(pattern, text, re.I)
        if match:
            labels.append({"tag": tag, "start": match.start(), "end": match.end()})
    if not labels:
        return None
    return {"text": text, "section": "Infobox video game.modes", "sourceUrl": data["sourceUrl"],
            "sourceRevision": data.get("lastRevisionId"), "sourceSha256": sha256(raw),
            "fieldSha256": sha256(field), "explicitModeLabels": labels,
            "sourceLicense": "CC BY-SA 4.0", "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/"}


def extract_evidence(game: dict, passages: Iterable[dict], existing_tags: list[str], allowed: set[str]) -> list[dict]:
    existing = {key(tag) for tag in existing_tags}
    # Genres are already consumed by the similarity model. Repeating the same
    # label as a tag does not constitute a gameplay enrichment.
    existing.update(key(str(tag)) for tag in game.get("genres", []))
    found: dict[str, dict] = {}
    title = game.get("name", "")
    title_pattern = re.compile(re.escape(title), re.I) if len(title) > 2 else None
    for passage in passages:
        if re.search(r"\b(?:mini[- ]?games?|bonus|reception|reviews?|development|design|editor|modding|mods|plot|story)\b", passage["section"], re.I) or DLC_SCOPE.search(passage["section"]):
            continue
        text = passage["text"]
        if passage.get("explicitModeLabels"):
            for label in passage["explicitModeLabels"]:
                tag = label["tag"]
                if key(tag) in existing or key(tag) in found or key(tag) not in allowed:
                    continue
                found[key(tag)] = {"tag": tag, "sourceUrl": passage["sourceUrl"], "section": passage["section"],
                                   "excerpt": text[label["start"]:label["end"]],
                                   "sourceSha256": passage["sourceSha256"], "sectionSha256": sha256(text),
                                   "fieldSha256": passage["fieldSha256"], "sourceRevision": passage["sourceRevision"],
                                   "sourceLicense": passage["sourceLicense"], "licenseUrl": passage["licenseUrl"],
                                   "matchStart": label["start"], "matchEnd": label["end"], "basis": "explicit-infobox-mode-label"}
            continue
        intro_identity_end = len(text)
        if passage["section"] == "Introduction":
            title_match = title_pattern.search(text) if title_pattern else None
            title_end = title_match.end() if title_match and title_match.start() < 80 else 0
            first_end = next((match.start() + 1 for match in re.finditer(r"[.!?](?:\s|$)", text)
                              if match.start() >= title_end), len(text))
            intro_identity_end = first_end
        for sentence_match in re.finditer(r"[^.!?\n]+(?:[.!?]+|$)", text):
            sentence = sentence_match[0]
            if passage["section"] == "Introduction" and sentence_match.start() >= intro_identity_end:
                continue
            if REJECT.search(sentence) or OTHER_SCOPE.search(sentence):
                continue
            preceding_break = text.rfind("\n\n", 0, sentence_match.start())
            paragraph_start = preceding_break + 2 if preceding_break >= 0 else 0
            paragraph_end = text.find("\n\n", sentence_match.end())
            if DLC_SCOPE.search(text[max(0, paragraph_start):paragraph_end if paragraph_end >= 0 else len(text)]):
                continue
            searchable = sentence
            # Titles and quoted named examples are not feature assertions.
            if title_pattern:
                searchable = title_pattern.sub(lambda m: " " * len(m[0]), searchable)
            searchable = re.sub(r'"[^"\n]*"|“[^”\n]*”', lambda m: " " * len(m[0]), searchable)
            for rule, pattern in COMPILED_RULES:
                if rule.name in STYLE_RULES and STYLE_INCIDENTAL.search(sentence):
                    continue
                if rule.name in GENRE_RULES and GENRE_INCIDENTAL.search(sentence):
                    continue
                # Later intro sentences often list sequels and spin-offs.
                # Genre/style identity needs the opening product assertion;
                # specific gameplay assertions remain eligible below it.
                if (rule.name in GENRE_RULES or rule.name in STYLE_RULES) and passage["section"] == "Introduction":
                    if sentence_match.start() >= intro_identity_end:
                        continue
                match = pattern.search(searchable)
                if not match:
                    continue
                if incidental_genre_comparison(rule.name, searchable, match.start(), match.end()):
                    continue
                if rule.name in RISKY_NARRATIVE_GENRES and not own_genre_classification(game, passage, sentence, match.start()):
                    continue
                if rule.name in RISKY_NARRATIVE_GENRES and re.match(r"(?:[- ](?:game\s+)?)?(?:tycoon|simulator|simulation|management|editor|maps?|mods?|setting|world|fiction|universe|style|styled|themed)\b", searchable[match.end():], re.I):
                    continue
                if re.match(r"[- ]like\b", searchable[match.end():], re.I):
                    continue
                start = sentence_match.start() + match.start()
                end = sentence_match.start() + match.end()
                for tag in rule.tags:
                    if key(tag) in existing or key(tag) in found or key(tag) not in allowed:
                        continue
                    found[key(tag)] = {
                        "tag": tag,
                        "sourceUrl": passage["sourceUrl"],
                        "section": passage["section"],
                        "excerpt": text[start:end],
                        "sourceSha256": passage["sourceSha256"],
                        "sectionSha256": sha256(text),
                        "matchStart": start,
                        "matchEnd": end,
                        "basis": f"affirmative-explicit-phrase:{rule.name}",
                        **({"sourceRevision": passage["sourceRevision"]} if passage.get("sourceRevision") is not None else {}),
                        **({"sourceLicense": passage["sourceLicense"], "licenseUrl": passage["licenseUrl"]}
                           if passage.get("sourceLicense") and passage.get("licenseUrl") else {}),
                    }
    return list(found.values())


def wikidata_id(game: dict) -> str | None:
    qid = (game.get("externalIds") or {}).get("wikidata")
    if not qid and str(game.get("id", "")).startswith("wikidata-"):
        qid = game["id"].removeprefix("wikidata-")
    return qid if re.fullmatch(r"Q\d+", str(qid)) else None


def wikipedia_sources(game: dict, directories: list[Path]) -> tuple[list[dict], list[str]]:
    global _CORPUS_HELPER
    qid = wikidata_id(game)
    errors = []
    if not qid:
        return [], errors
    for directory in directories:
        path = directory / f"{qid}.json"
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text())
            if data.get("wikidataId") != qid:
                raise ValueError("identity-mismatch")
            url = data.get("sourceUrl", "")
            if not re.match(r"https://en\.wikipedia\.org/wiki/", url):
                raise ValueError("missing-wikipedia-source-url")
            if data.get("sourceText") and sha256(data["sourceText"]) == data.get("sourceTextSha256"):
                introduction = data.get("introductionText") or ""
                sections = data.get("sections") or []
                # The earlier full-catalog authoring cache stores verified API
                # introductions in sourceText without a separate intro field.
                if not introduction and not sections:
                    retained = list(source_description_passages(data["sourceText"]))
                    introduction = next((text for heading, text in retained if heading == "Source description"), "")
                    sections = [{"heading": heading, "kind": "gameplay", "text": text}
                                for heading, text in retained if heading != "Source description"]
                source_hash = data["sourceTextSha256"]
            elif data.get("revisionWikitext") and sha256(data["revisionWikitext"]) == data.get("revisionWikitextSha256"):
                if _CORPUS_HELPER is None:
                    spec = importlib.util.spec_from_file_location("gameplay_source_corpus", ROOT / "scripts/prepare-description-corpus.py")
                    _CORPUS_HELPER = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(_CORPUS_HELPER)
                module = _CORPUS_HELPER
                if module.mwparserfromhell is None:
                    raise ValueError("raw-wikitext-needs-mwparserfromhell-use-project-venv")
                introduction, sections = revision_gameplay_sections(data["revisionWikitext"], prose_transform=module.wikitext_prose)
                source_hash = data["revisionWikitextSha256"]
            else:
                raise ValueError("source-hash-mismatch")
            passages = [("Introduction", introduction)] + [
                (section.get("heading") or "Gameplay", section.get("text") or "")
                for section in sections if section.get("kind") == "gameplay"
            ]
            usable = [{"text": text, "section": heading, "sourceUrl": url,
                       "sourceRevision": data.get("lastRevisionId"), "sourceSha256": source_hash,
                       "sourceLicense": "CC BY-SA 4.0", "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/"}
                      for heading, text in passages if text.strip()]
            modes = infobox_mode_passage(data, game)
            if modes:
                usable.append(modes)
            if usable:
                return usable, errors
        except (ValueError, OSError, KeyError) as error:
            errors.append(f"{qid}:{path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}:{error}")
    return [], errors


def original_description_sources(game: dict) -> list[dict]:
    text = game.get("description") or ""
    if not text.strip():
        return []
    steam_id = game.get("steamId")
    if steam_id:
        url = f"https://store.steampowered.com/app/{steam_id}/"
        revision = None
    else:
        # Existing hand-authored annotations are not original source prose.
        if "description" in (game.get("editorialMetadata") or {}).get("fields", []):
            return []
        description_source = game.get("descriptionSource") or {}
        source = game.get("source") or {}
        url = description_source.get("url") or source.get("url")
        revision = description_source.get("revisionId") or source.get("revision")
        if not isinstance(url, str) or not url.startswith("https://"):
            return []
    license_metadata = ({"sourceLicense": "CC BY-SA 4.0", "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/"}
                        if url.startswith("https://en.wikipedia.org/") else {})
    return [{"text": passage, "section": "Introduction" if section == "Source description" and url.startswith("https://en.wikipedia.org/") else section, "sourceUrl": url,
             "sourceRevision": revision, "sourceSha256": sha256(text), **license_metadata}
            for section, passage in source_description_passages(text)]


def cached_steam_sources(game: dict) -> list[dict]:
    steam_id = game.get("steamId")
    if not steam_id:
        return []
    cache_path = ROOT / ".cache/description-rewrite/steam-details" / f"{steam_id}.json"
    if not cache_path.exists():
        return []
    try:
        cached = json.loads(cache_path.read_text())
    except (OSError, ValueError):
        return []
    url = cached.get("sourceUrl", "")
    if cached.get("steamId") != steam_id or not re.match(rf"https://store\.steampowered\.com/(?:api/appdetails|app/{int(steam_id)}(?:/|$))", url):
        return []
    passages, seen = [], set()
    for field in ("short_description", "about_the_game", "detailed_description"):
        text = (cached.get("fields") or {}).get(field) or ""
        if not text or text in seen:
            continue
        seen.add(text)
        passages.extend({"text": passage, "section": f"Official Steam {field}: {section}",
                         "sourceUrl": url, "sourceSha256": sha256(text)}
                        for section, passage in source_description_passages(text))
    return passages


def read_catalog(path: Path) -> list[dict]:
    data = path.read_bytes()
    parsed = json.loads(gzip.decompress(data) if path.suffix == ".gz" else data)
    return parsed if isinstance(parsed, list) else parsed["games"]


def build_overlay(games: list[dict], cache_directories: list[Path], previous: dict | None = None, steam_identities: dict | None = None, *, allow_partial: bool = False) -> dict:
    # Use only established shared vocabulary, including recognized scorer tags.
    shared = {key(tag) for game in games if game.get("steamId") for tag in game.get("tags", [])}
    scorer = (ROOT / "dist/similarity.js").read_text()
    for phrases in re.findall(r"phraseSet\('([^']*)'\)", scorer):
        shared.update(key(tag) for tag in phrases.split("|"))
    old = {entry["id"]: entry for entry in (previous or {}).get("entries", [])}
    entries, unresolved = [], []
    counts, tag_counts, errors = Counter(), Counter(), []
    by_source = {name: Counter() for name in ("steam", "nonSteam")}
    for game in games:
        source_kind = "steam" if game.get("steamId") else "nonSteam"
        stats = by_source[source_kind]
        counts["auditedRecords"] += 1
        stats["auditedRecords"] += 1
        fingerprint = sha256(game.get("description") or "")
        prior = game.get("gameplayEnrichment") or old.get(game["id"]) or {}
        original_tags = (prior.get("originalTags") if prior.get("sourceDescriptionSha256") == fingerprint else None)
        original_tags = list(original_tags if isinstance(original_tags, list) else game.get("tags", []))
        informative = {key(tag) for tag in original_tags + game.get("genres", [])} - GENERAL
        weak = len(informative) < 4
        if weak:
            counts["fewerThanFourSpecificTagsBefore"] += 1
            stats["fewerThanFourSpecificTagsBefore"] += 1
        identity = (steam_identities or {}).get(game["id"], {})
        if not identity:
            frozen = old.get(game["id"], {})
            attestation = frozen.get("identityEvidence") or {}
            if (attestation.get("kind") == "exact-steam-app-id" and
                    attestation.get("property") == "P1733" and
                    attestation.get("steamId") == game.get("steamId") and
                    attestation.get("wikidata") == frozen.get("wikidata")):
                identity = {"wikidata": frozen.get("wikidata")}
        new_qid = identity.get("wikidata")
        wiki_game = game
        mapped_identity = None
        if not wikidata_id(game) and game.get("steamId") and re.fullmatch(r"Q\d+", str(new_qid)):
            wiki_game = {**game, "externalIds": {**(game.get("externalIds") or {}), "wikidata": new_qid}}
            mapped_identity = {"kind": "exact-steam-app-id", "steamId": game["steamId"], "wikidata": new_qid,
                               "url": f"https://www.wikidata.org/wiki/{new_qid}", "property": "P1733"}
        wiki, failed = wikipedia_sources(wiki_game, cache_directories)
        published = old.get(game["id"], {})
        previous_wikipedia = any(item.get("sourceUrl", "").startswith("https://en.wikipedia.org/")
                                 for item in published.get("evidence", []))
        if not allow_partial and previous_wikipedia and published.get("sourceDescriptionSha256") == fingerprint and not wiki:
            raise ValueError(f"Cannot refresh {game['id']}: the published Wikipedia evidence cache is unavailable. Preserve the existing overlay, restore its source cache, and use the project .venv with mwparserfromhell. --allow-partial explicitly permits an incomplete research overlay.")
        errors.extend(failed)
        official = cached_steam_sources(game)
        sources = wiki + original_description_sources(game) + official
        if official:
            counts["recordsWithCachedOfficialSteamDescriptions"] += 1
            stats["recordsWithCachedOfficialSteamDescriptions"] += 1
        if wiki:
            counts["recordsWithWikipediaGameplayOrIntroduction"] += 1
            stats["recordsWithWikipediaGameplayOrIntroduction"] += 1
        if sources:
            counts["recordsWithUsableSourceText"] += 1
            stats["recordsWithUsableSourceText"] += 1
        evidence = extract_evidence(game, sources, original_tags, shared)
        if evidence:
            tags = [item["tag"] for item in evidence]
            entry = {"id": game["id"], "name": game["name"], "year": game.get("year"),
                     "originalTags": original_tags, "sourceDescriptionSha256": fingerprint,
                     "addTags": tags, "evidence": evidence}
            if mapped_identity and wiki and any(item["sourceUrl"] == wiki[0]["sourceUrl"] for item in evidence):
                entry.update({"wikidata": new_qid, "identityEvidence": mapped_identity})
            entries.append(entry)
            counts["improvedRecords"] += 1
            stats["improvedRecords"] += 1
            counts["addedTags"] += len(tags)
            stats["addedTags"] += len(tags)
            tag_counts.update(tags)
            specific_added = {key(tag) for tag in tags} - GENERAL
            if specific_added:
                counts["recordsWithAdditionalSpecificTags"] += 1
                stats["recordsWithAdditionalSpecificTags"] += 1
                counts["addedSpecificTags"] += len(specific_added)
                stats["addedSpecificTags"] += len(specific_added)
            if weak and specific_added:
                counts["weakRecordsImproved"] += 1
                stats["weakRecordsImproved"] += 1
            counts["addedModeTags"] += sum(key(tag) in {"singleplayer", "multiplayer", "co op"} for tag in tags)
            stats["addedModeTags"] += sum(key(tag) in {"singleplayer", "multiplayer", "co op"} for tag in tags)
        if weak and len(informative | ({key(item["tag"]) for item in evidence} - GENERAL)) < 4:
            reason = "source-gap" if not wiki and len(plain(game.get("description") or "").split()) < 30 else "insufficient-explicit-gameplay-phrases"
            unresolved.append({"id": game["id"], "name": game["name"], "reason": reason,
                               "specificTagsBefore": len(informative), "tagsAdded": len(evidence),
                               "hasWikipediaSource": bool(wiki)})
            stats["stillFewerThanFourSpecificTags"] += 1
    return {
        "version": 1,
        "definition": "Additive gameplay/style tags grounded in affirmative explicit phrases from original catalog descriptions or exact-Wikidata-ID Wikipedia introduction/gameplay evidence. No authored discovery summaries, title/franchise inference, plot, reception, comparisons or negated mechanics are used. Existing source prose and tags are preserved.",
        "rulesetVersion": RULESET_VERSION,
        "checkedAt": "2026-11-20",
        "audit": {**dict(counts), "bySource": {name: dict(stats) for name, stats in by_source.items()},
                  "addedTagCounts": dict(sorted(tag_counts.items())),
                  "weakDefinition": "Fewer than four distinct existing specific tags/genres, excluding broad action/adventure/RPG/strategy/simulation, modes and dimensional labels. This heuristic audits source gaps; it is not a claim that every title requires four tags.",
                  "unresolvedRecords": len(unresolved), "sourceErrors": sorted(set(errors))},
        "entries": entries,
        "unresolved": unresolved,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "dist/data/games.json.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "scripts/gameplay-enrichment.json")
    parser.add_argument("--cache", type=Path, action="append", help="Additional exact-QID Wikipedia cache, preferred before existing caches")
    parser.add_argument("--steam-identities", type=Path, default=ROOT / ".cache/release-platforms/steam-identities.json")
    parser.add_argument("--allow-partial", action="store_true", help="Explicitly permit dropping prior Wikipedia evidence when research caches are unavailable")
    args = parser.parse_args()
    previous = json.loads(args.output.read_text()) if args.output.exists() else None
    identities = json.loads(args.steam_identities.read_text()).get("entries", {}) if args.steam_identities.exists() else {}
    if importlib.util.find_spec("mwparserfromhell") is None and any(directory.exists() and any(directory.glob("Q*.json"))
                                                                 for directory in (args.cache or []) + [CACHE_DIRS[0]]):
        parser.error("Raw Wikipedia revisions require mwparserfromhell. Run .venv/bin/python scripts/enrich-gameplay-metadata.py; the existing overlay has been preserved.")
    try:
        overlay = build_overlay(read_catalog(args.catalog), (args.cache or []) + CACHE_DIRS, previous, identities, allow_partial=args.allow_partial)
    except ValueError as error:
        parser.error(str(error))
    if not args.allow_partial and any("raw-wikitext-needs-mwparserfromhell" in error for error in overlay["audit"]["sourceErrors"]):
        parser.error("A raw source cache needs mwparserfromhell; use the project .venv. The existing overlay has been preserved.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    staged = args.output.with_name(f".{args.output.name}.part")
    staged.write_text(json.dumps(overlay, ensure_ascii=False, indent=2) + "\n")
    staged.replace(args.output)
    print(json.dumps({"output": str(args.output), **overlay["audit"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
