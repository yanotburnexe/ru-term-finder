import csv
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ru_term_finder import Analyzer, matches, read_glossary


class TermFinderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analyzer = Analyzer()

    def index(self, body):
        return read_glossary(io.StringIO("source,target\n" + body), self.analyzer)

    def test_inflected_forms_and_verb(self):
        glossary = self.index("повышенный спрос,high demand\nбонусная программа,rewards program")
        text = ("Цена выросла из-за повышенного спроса.\n"
                "Условия бонусной программы обновились.\nОни повысили спрос.")
        rows = list(matches(text, glossary, self.analyzer))
        self.assertEqual([(r[2], r[4]) for r in rows],
                         [("повышенного спроса", "high demand"), ("бонусной программы", "rewards program")])
        self.assertTrue(all(text[start:end] == form for start, end, form, _, _ in rows))

    def test_boundaries(self):
        glossary = self.index("повышенный спрос,demand")
        for text in ("повышенный, спрос", "повышенный\nспрос", "повышенный\u2028спрос",
                     "повышенный спрос42", "xповышенный спрос", "повышенный спрос\u0301"):
            with self.subTest(text=text):
                self.assertEqual(list(matches(text, glossary, self.analyzer)), [])

    def test_repeated_rows_and_alternative_translations(self):
        glossary = self.index('бонусная программа,"rewards, loyalty"\nбонусная программа,program\n'
                              'бонусная программа,program')
        self.assertEqual([r[4] for r in matches("Бонусная программа.", glossary, self.analyzer)],
                         ["rewards, loyalty", "program"])

    def test_invalid_glossary(self):
        for body in ("", "word\n", "слово,word", "бонусная программа,", '"бонусная\nпрограмма",program'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.index(body)

    def test_cli_preserves_crlf_and_unicode_offsets(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "terms.csv").write_text("source,target\nповышенный спрос,high demand", encoding="utf-8-sig")
            text = "🍎\r\nПОВЫШЕННОГО\u00a0СПРОСА\r\nповышенного спроса"
            (root / "sample.txt").write_bytes(text.encode("utf-8-sig"))
            result = subprocess.run([sys.executable, "-m", "ru_term_finder", str(root / "terms.csv"),
                                     str(root / "sample.txt")], check=True, capture_output=True,
                                    text=True, encoding="utf-8")
            rows = list(csv.DictReader(io.StringIO(result.stdout), delimiter="\t"))
            self.assertEqual([r["observed"] for r in rows], ["ПОВЫШЕННОГО\u00a0СПРОСА", "повышенного спроса"])
            for row in rows:
                self.assertEqual(row["observed"], text[int(row["start"]):int(row["end"])])


if __name__ == "__main__":
    unittest.main()
