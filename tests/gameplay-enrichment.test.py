#!/usr/bin/env python3
"""Source-boundary and false-positive regressions for gameplay enrichment."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("gameplay_enrichment", ROOT / "scripts/enrich-gameplay-metadata.py")
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class GameplayEvidenceTests(unittest.TestCase):
    def evidence(self, text, *, name="Example", tags=None, section="Gameplay"):
        passage = {"text": text, "sourceUrl": "https://example.test/game", "section": section,
                   "sourceSha256": MODULE.sha256(text), "sourceRevision": 123}
        allowed = {MODULE.key(tag) for rule in MODULE.RULES for tag in rule.tags}
        return MODULE.extract_evidence({"name": name, "genres": []}, [passage], tags or [], allowed)

    def tags(self, text, **kwargs):
        return {item["tag"] for item in self.evidence(text, **kwargs)}

    def test_explicit_play_and_graphics_have_short_attributed_evidence(self):
        text = "This is a 3D platform game with hand-drawn backgrounds. The player engages in turn-based battles."
        evidence = self.evidence(text)
        self.assertEqual({item["tag"] for item in evidence}, {"3D Platformer", "Platformer", "Hand-drawn", "Turn-Based Combat"})
        for item in evidence:
            self.assertLessEqual(len(item["excerpt"].split()), 20)
            self.assertIn(item["excerpt"], text)
            self.assertEqual(item["sourceRevision"], 123)
            self.assertEqual(item["sectionSha256"], MODULE.sha256(text))
            self.assertEqual(item["excerpt"], text[item["matchStart"]:item["matchEnd"]])

    def test_comparisons_negation_other_games_and_minigames_fail_closed(self):
        rejected = [
            "Unlike a dungeon crawler, the game has turn-based battles.",
            "It does not feature permadeath.",
            "The predecessor was a visual novel.",
            "Inspired by Metroidvania games, it tells a linear story.",
            "For fans of open-world games and roguelikes.",
            "A bonus game is a deckbuilding card game.",
            "Reviewers praised its pixel art.",
            "The game has no procedural generation.",
            "Like a first-person shooter, it offers a crosshair.",
            "It is based on the MMORPG Other Game.",
            "It uses visual novel-like voiced sequences.",
            "A racing game of the same name was released later.",
            "The Game Boy version is a side-scrolling platformer adaptation.",
            "The controller was originally designed for the Donkey Konga rhythm game.",
            "The game received praise towards its characters and turn-based combat.",
            "It is described as a precursor to modern bullet hell games.",
            "Blizzard began development of a point-and-click adventure game called Warcraft Adventures.",
            "The team stayed away from creating a war game or a first-person shooter.",
            "The series continued with a massively multiplayer online role-playing game.",
            "A spin-off roguelike-puzzle game was released later.",
            "The plot features a fictional racing game.",
        ]
        for text in rejected[:-1]:
            with self.subTest(text=text):
                self.assertEqual(self.tags(text), set())
        self.assertEqual(self.tags(rejected[-1], section="Plot"), set())

    def test_titles_and_named_quotes_are_not_evidence(self):
        self.assertEqual(self.tags('Dark Fantasy is the name. It includes a game called "Dungeon Crawler".', name="Dark Fantasy"), set())
        self.assertEqual(self.tags("Roguelike Deckbuilder launched in 2001.", name="Roguelike Deckbuilder"), set())

    def test_flight_analogies_and_visual_novel_presentation_are_not_genre_claims(self):
        self.assertNotIn("Flight", self.tags("Movement is akin to that of a combat flight simulator, though restricted to the ground."))
        self.assertNotIn("Visual Novel", self.tags("In between missions, short interactions and visual novel style dialogues may play out between the player and Vocaloids."))
        self.assertNotIn("Visual Novel", self.tags('Using visual novel-styled cutscenes and gameplay, it tells the tale of Marisa\'s newly developed, magically charged game "Spell Bubble" and the ongoing mysteries regarding the upcoming tournament surrounding it.'))
        self.assertNotIn("Visual Novel", self.tags("Interactions retain the visual novel style format."))
        self.assertIn("Flight", self.tags("Example is a combat flight simulator."))
        self.assertIn("Flight", self.tags("Example is a flight simulator with ground targets."))
        self.assertIn("Visual Novel", self.tags("Example is a visual novel."))
        self.assertIn("Visual Novel", self.tags("Example is a visual novel with animated cutscenes and voiced dialogues."))

    def test_hyphenated_genres_are_not_comparison_words(self):
        self.assertIn("Souls-like", self.tags("It is a souls-like action RPG."))
        self.assertIn("Roguelike", self.tags("It is a rogue-like dungeon crawler."))
        self.assertIn("Turn-Based Combat", self.tags("Battles are turn-based."))
        self.assertNotIn("Turn-Based Combat", self.tags("The Active Time Battle system uses timed character gauges."))

    def test_incidental_dimensions_and_story_actions_do_not_add_style(self):
        self.assertEqual(self.tags("The 3D printer is hidden in a dungeon. They craft a plan to find it."), set())

    def test_existing_tags_and_genres_are_not_counted_as_improvements(self):
        self.assertEqual(self.tags("It is a visual novel with pixel-art graphics.", tags=["Visual Novel", "Pixel Graphics"]), set())
        self.assertEqual(self.tags("A rogue-like rogue-lite point-and-click game.", tags=["Roguelike", "Roguelite", "Point & Click"]), set())

    def test_incidental_art_history_and_optional_camera_do_not_add_style(self):
        self.assertEqual(self.tags("From cave paintings to pixel art of the 2000s, explore typography."), set())
        self.assertEqual(self.tags("The final level is seen through a first-person perspective."), set())
        self.assertEqual(self.tags("The team adapted earlier ideas into 3D environments."), set())
        self.assertEqual(self.tags("He can scan a crime scene with Detective Vision, displayed in first-person perspective."), set())

    def test_later_intro_other_products_and_genre_market_are_not_game_identity(self):
        text = "Example is an action game.\n\nA Japan-exclusive MMORPG, Other Online, was released in 2015."
        self.assertNotIn("MMORPG", self.tags(text, section="Introduction"))
        self.assertNotIn("FPS", self.tags("This challenged the first-person shooter market."))
        self.assertNotIn("Survival Horror", self.tags("Certain levels contain survival horror elements."))
        self.assertNotIn("MMORPG", self.tags("Example is an action game. A Japan-exclusive MMORPG appeared later.", section="Introduction"))
        self.assertIn("2D Platformer", self.tags("Super Mario Bros. is a side-scrolling platform game.", name="Super Mario Bros.", section="Introduction"))

    def test_mmorpg_moba_and_board_games_require_own_product_classification(self):
        rejected = ["Shorter than an MMORPG, it tells a compact story.",
                    "Her only method of escape is inside the MMORPG Asaph Online.",
                    "Example is a game set in the digital ruins of an abandoned MMORPG.",
                    "Build and control any aspect of an MMORPG.",
                    "Example is an MMORPG tycoon game.",
                    "The team built a board game using pieces from Risk.",
                    "The editor allows players to create MOBA maps."]
        for text in rejected:
            with self.subTest(text=text):
                self.assertFalse(self.tags(text) & {"MMORPG", "MOBA", "Board Game"})
        self.assertIn("MMORPG", self.tags("Example is a free-to-play MMORPG."))
        self.assertIn("MOBA", self.tags("The game is a MOBA."))
        self.assertIn("Board Game", self.tags("It is a digital board game."))
        self.assertEqual(self.tags("Example is a MOBA.", section="Editor"), set())

    def test_expansion_headings_sentences_and_paragraphs_do_not_describe_base_game(self):
        self.assertEqual(self.tags("The Mooncrash expansion is a roguelike experience.", section="Expansions"), set())
        self.assertEqual(self.tags("An expansion adds procedural generation."), set())
        self.assertEqual(self.tags("The expansion was released later. It features procedural generation."), set())
        self.assertEqual(self.tags("DLC was released later. It features procedural generation."), set())
        self.assertEqual(self.tags("Example is an adventure. Mooncrash features procedural generation.", section="Introduction"), set())

    def test_html_sections_exclude_plot_and_reviews(self):
        text = '<p>A role-playing game.</p><h2>Plot</h2><p>The hero visits a dungeon crawler arcade.</p><h2>Gameplay</h2><p>It uses turn-based combat.</p><h2>Reception</h2><p>Critics call it a visual novel.</p>'
        passages = list(MODULE.source_description_passages(text))
        self.assertEqual([heading for heading, text in passages], ["Source description", "Gameplay"])
        self.assertIn("turn-based combat", passages[1][1])

    def test_raw_revision_parses_only_introduction_and_nested_gameplay(self):
        text = 'Introduction.\n== Gameplay ==\nCombat.\n=== Weapons ===\nMore combat.\n== Plot ==\nA very long story.\n== Reception ==\nReview quotes.'
        parsed = []
        def transform(part):
            parsed.append(part)
            return part.strip()
        intro, sections = MODULE.revision_gameplay_sections(text, prose_transform=transform)
        self.assertEqual(intro, 'Introduction.')
        self.assertEqual([section['heading'] for section in sections], ['Gameplay', 'Weapons'])
        self.assertFalse(any('long story' in part or 'Review quotes' in part for part in parsed))

    def test_wikipedia_identity_and_hash_must_match(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "Q123.json"
            data = {"wikidataId": "Q123", "sourceUrl": "https://en.wikipedia.org/wiki/Example", "sourceText": "An example.", "introductionText": "An example.", "sourceTextSha256": "incorrect"}
            path.write_text(json.dumps(data))
            passages, errors = MODULE.wikipedia_sources({"id": "wikidata-Q123"}, [Path(directory)])
            self.assertFalse(passages)
            self.assertIn("source-hash-mismatch", errors[0])
            data["sourceTextSha256"] = MODULE.sha256(data["sourceText"])
            data["wikidataId"] = "Q124"
            path.write_text(json.dumps(data))
            self.assertFalse(MODULE.wikipedia_sources({"id": "wikidata-Q123"}, [Path(directory)])[0])

    def test_infobox_modes_are_explicit_and_bound_to_one_game(self):
        raw = '{{Infobox video game|title=Example|modes={{ubl|[[Single-player video game|Single-player]]|Multiplayer|Co-operative}}}}'
        source = {"revisionWikitext": raw, "revisionWikitextSha256": MODULE.sha256(raw),
                  "sourceUrl": "https://en.wikipedia.org/wiki/Example", "lastRevisionId": 123}
        passage = MODULE.infobox_mode_passage(source, {"name": "Example"})
        self.assertEqual({label["tag"] for label in passage["explicitModeLabels"]}, {"Singleplayer", "Multiplayer", "Co-op"})
        self.assertEqual(passage["sourceLicense"], "CC BY-SA 4.0")
        self.assertFalse(MODULE.infobox_mode_passage(source, {"name": "Different Game"}))
        symbols = '{{Infobox video game|title=###|modes=Multiplayer}}'
        self.assertFalse(MODULE.infobox_mode_passage({**source, "revisionWikitext": symbols, "revisionWikitextSha256": MODULE.sha256(symbols)}, {"name": "$$$"}))
        two = raw + '{{Infobox video game|title=Other|modes=Multiplayer}}'
        self.assertFalse(MODULE.infobox_mode_passage({**source, "revisionWikitext": two, "revisionWikitextSha256": MODULE.sha256(two)}, {"name": "Example"}))
        conditional = '{{Infobox video game|title=Example|modes=Single-player, multiplayer (Wii only)}}'
        self.assertFalse(MODULE.infobox_mode_passage({**source, "revisionWikitext": conditional, "revisionWikitextSha256": MODULE.sha256(conditional)}, {"name": "Example", "steamId": 1}))
        dlc = '{{Infobox video game|title=Example|modes=Single-player, multiplayer{{efn|Only available in an update for an expansion.}}}}'
        self.assertFalse(MODULE.infobox_mode_passage({**source, "revisionWikitext": dlc, "revisionWikitextSha256": MODULE.sha256(dlc)}, {"name": "Example", "steamId": 1}))

    def test_rebuild_uses_preserved_original_tags_and_ignores_authored_summary(self):
        original = {"id": "steam-1", "steamId": 1, "name": "Example", "year": 2001,
                    "description": "This is a visual novel.", "tags": [], "genres": [],
                    "discoveryDescription": "A roguelike with permadeath and turn-based combat."}
        # One additional row supplies the shared vocabulary, never source facts.
        vocab = {"id": "steam-2", "steamId": 2, "name": "Vocabulary", "description": "", "tags": ["Visual Novel"], "genres": []}
        first = MODULE.build_overlay([original, vocab], [])
        self.assertEqual(first["entries"][0]["addTags"], ["Visual Novel"])
        enriched = {**original, "tags": ["Visual Novel"], "gameplayEnrichment": first["entries"][0]}
        second = MODULE.build_overlay([enriched, vocab], [], first)
        self.assertEqual(second["entries"], first["entries"])

    def test_refresh_cannot_silently_drop_published_wikipedia_evidence(self):
        game = {"id": "wikidata-Q123", "name": "Example", "description": "An example.", "tags": [], "genres": []}
        previous = {"entries": [{"id": game["id"], "sourceDescriptionSha256": MODULE.sha256(game["description"]),
                                 "originalTags": [], "evidence": [{"sourceUrl": "https://en.wikipedia.org/wiki/Example"}]}]}
        with self.assertRaisesRegex(ValueError, "published Wikipedia evidence cache is unavailable"):
            MODULE.build_overlay([game], [], previous)
        self.assertEqual(MODULE.build_overlay([game], [], previous, allow_partial=True)["entries"], [])

    def test_mode_fixes_do_not_count_as_specific_gameplay_improvements(self):
        game = {"id": "wikidata-Q123", "name": "Example", "description": "An example.", "tags": [], "genres": []}
        vocabulary = {"id": "steam-1", "steamId": 1, "name": "Mode vocabulary", "description": "",
                      "tags": ["Singleplayer", "Multiplayer"], "genres": []}
        raw = '{{Infobox video game|title=Example|modes=Single-player, Multiplayer}}'
        cached = {"wikidataId": "Q123", "sourceUrl": "https://en.wikipedia.org/wiki/Example", "lastRevisionId": 123,
                  "sourceText": "An example.", "sourceTextSha256": MODULE.sha256("An example."),
                  "revisionWikitext": raw, "revisionWikitextSha256": MODULE.sha256(raw)}
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "Q123.json").write_text(json.dumps(cached))
            overlay = MODULE.build_overlay([game, vocabulary], [Path(directory)])
        self.assertEqual(overlay["entries"][0]["addTags"], ["Singleplayer", "Multiplayer"])
        self.assertEqual(overlay["audit"]["addedModeTags"], 2)
        self.assertEqual(overlay["audit"].get("weakRecordsImproved", 0), 0)
        self.assertTrue(any(row["id"] == "wikidata-Q123" for row in overlay["unresolved"]))


if __name__ == "__main__":
    unittest.main()
