"""Run: python3 -m unittest voice/test_takes.py"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import takes as tk  # noqa: E402

SCRIPT = tk.load_script((Path(__file__).resolve().parent / "narration.txt").read_text())


def read(text: str) -> tk.Reading:
    return tk.read([tk.Word(i * 0.4, i * 0.4 + 0.4, w) for i, w in enumerate(text.split())], SCRIPT)


def said(reading: tk.Reading, start: str) -> str | None:
    i = next(i for i, s in enumerate(SCRIPT.sentences) if s.text.startswith(start))
    take = reading.chosen[i]
    if take is None:
        return None
    return " ".join(reading.words[w].text for a, b in take.parts for w in range(reading.spoken[a].first, reading.spoken[b].last + 1))


class Tokens(unittest.TestCase):
    def same(self, a: str, b: str) -> None:
        self.assertEqual([t.text for t in tk.tokenize(a.split())], [t.text for t in tk.tokenize(b.split())])

    def test_number_spellings(self) -> None:
        self.same("56.7%", "fifty-six point seven percent")
        self.same("$3", "three dollars")
        self.same("-3.2 points", "minus 3.2 points")
        self.same("over 7,000 as of", "over seven thousand as-of")
        self.same("P95", "P ninety-five")
        self.same("40,004", "40004")
        self.same(".16", "0.16")

    def test_different_numbers_differ(self) -> None:
        self.assertNotEqual(tk.tokenize(["59.9"])[0].text, tk.tokenize(["59.5"])[0].text)


class Takes(unittest.TestCase):
    def test_clean_read_finds_every_line(self) -> None:
        reading = read(" ".join(SCRIPT.words))
        self.assertEqual(reading.weak(), [])
        self.assertTrue(all(len(o) == 1 for o in reading.options))

    def test_last_complete_take_wins(self) -> None:
        reading = read("It didn't. Five studies. Each one has a verbatim quote and date. Each one has a verbatim quote and a date. This is the graph path from the claim to each study.")
        self.assertEqual(said(reading, "Each one"), "Each one has a verbatim quote and a date.")

    def test_abandoned_last_take_is_not_used(self) -> None:
        reading = read("Both issues were approved by a maintainer. Both issues were This fix takes a repeat answerability check from about 75 seconds to 2.5.")
        self.assertEqual(said(reading, "Both issues"), "Both issues were approved by a maintainer.")

    def test_restart_inside_a_line(self) -> None:
        reading = read("FDA has sent more than 100 letters on promo more than 100 letters on promotional claims since September 2025.")
        self.assertEqual(said(reading, "FDA"), "FDA has sent more than 100 letters on promotional claims since September 2025.")

    def test_wrong_number_is_flagged(self) -> None:
        reading = read("My graph: 56.7 percent on the preregistered run. The reranker: 59.5. Difference minus 3.2 points.")
        i = next(i for i, s in enumerate(SCRIPT.sentences) if s.text == "The reranker: 59.9.")
        take = reading.chosen[i]
        assert take
        self.assertTrue(take.wrong_numbers)

    def test_take_with_right_number_beats_a_later_wrong_one(self) -> None:
        reading = read("The first run lost 40 requests before they reached the API. The first run lost 14 requests before they reached the API. The rerun answered all 300.")
        self.assertIn("lost 40", said(reading, "The first run") or "")

    def test_skipped_line_is_missing(self) -> None:
        reading = read("Over all three runs it's 56.7 against 60.9. Retrieval was already saturated.")
        self.assertIsNone(said(reading, "So, if anything"))


if __name__ == "__main__":
    unittest.main()
