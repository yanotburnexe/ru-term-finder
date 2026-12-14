"""Find Russian glossary phrases using contextual POS tags and dictionary lemmas."""

import argparse
import csv
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import re
import sys
import unicodedata


# One-to-one mapping keeps token offsets in the original text valid.
LOWER = str.maketrans("АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ", "абвгдеёжзийклмнопрстуфхцчшщъыьэюя")
WORD = re.compile(r"[а-яё]+(?:-[а-яё]+)*")
POS = {
    "NOUN": {"NOUN"}, "PROPN": {"NOUN"}, "VERB": {"VERB", "INFN", "PRTF", "PRTS", "GRND"},
    "ADJ": {"ADJF", "ADJS", "PRTF", "PRTS"}, "ADV": {"ADVB"}, "NUM": {"NUMR", "NUMB"},
    "ADP": {"PREP"}, "CCONJ": {"CONJ"}, "SCONJ": {"CONJ"}, "PART": {"PRCL"}, "PRON": {"NPRO"},
}
FAMILY = {"ADJF": "ADJ", "ADJS": "ADJ", "PRTF": "PARTICIPLE", "PRTS": "PARTICIPLE", "INFN": "VERB"}
FUNCTION_WORDS = {"ADP", "CCONJ", "SCONJ", "PART", "AUX", "PRON", "DET", "NUM", "PUNCT"}
MAX_WORDS = 8


def word_character(char):
    return char.isalnum() or char in "_\u200c\u200d" or unicodedata.category(char).startswith("M")


class Analyzer:
    def __init__(self):
        from natasha import NewsEmbedding, NewsMorphTagger, Segmenter
        from pymorphy3 import MorphAnalyzer

        self.segmenter = Segmenter()
        self.tagger = NewsMorphTagger(NewsEmbedding())
        self.dictionary = MorphAnalyzer()
        self.lexeme = lru_cache(maxsize=16384)(self._lexeme)

    def _lexeme(self, word, role):
        if not WORD.fullmatch(word):
            return None
        known = [p for p in self.dictionary.parse(word) if p.is_known]
        parsed = next((p for p in known if p.tag.POS in POS.get(role, ())), None)
        if parsed is None:
            return None
        if parsed.tag.POS in {"PRTF", "PRTS"}:
            parsed = next((p for p in known if p.tag.POS in {"ADJF", "ADJS"}), parsed)
        return parsed.normal_form, FAMILY.get(parsed.tag.POS, parsed.tag.POS)

    def phrases(self, text):
        """Yield signatures and character ranges for a single line."""
        from natasha import Doc

        if not text.strip():
            return
        doc = Doc(text.translate(LOWER))
        doc.segment(self.segmenter)
        doc.tag_morph(self.tagger)
        tokens = doc.tokens
        keys = []
        for token in tokens:
            left = text[token.start - 1:token.start] if token.start else ""
            right = text[token.stop:token.stop + 1]
            inside_word = (left and word_character(left)) or (right and word_character(right))
            keys.append(None if inside_word else self.lexeme(token.text, token.pos))

        for first, token in enumerate(tokens):
            if keys[first] is None or token.pos in FUNCTION_WORDS:
                continue
            for last in range(first + 1, min(len(tokens), first + MAX_WORDS)):
                gap = text[tokens[last - 1].stop:tokens[last].start]
                if keys[last] is None or not gap.isspace():
                    break
                yield tuple(keys[first:last + 1]), token.start, tokens[last].stop


def read_glossary(stream, analyzer):
    rows = csv.reader(stream, strict=True)
    if next(rows, []) != ["source", "target"]:
        raise ValueError("CSV должен начинаться с заголовка source,target")
    index = defaultdict(dict)
    for row in rows:
        if not row:
            continue
        if len(row) != 2 or not all(field.strip() for field in row):
            raise ValueError(f"CSV, строка {rows.line_num}: нужны исходный термин и перевод")
        source, target = (field.strip() for field in row)
        signature = None
        if len(source.splitlines()) == 1:
            signature = next((key for key, start, end in analyzer.phrases(source)
                              if start == 0 and end == len(source)), None)
        if signature is None:
            raise ValueError(f"CSV, строка {rows.line_num}: не удалось разобрать термин «{source}» "
                             "(нужна русская фраза из 2–8 слов)")
        index[signature][source, target] = None
    if not index:
        raise ValueError("В глоссарии нет терминов")
    return index


def matches(text, index, analyzer):
    offset = 0
    for line in text.splitlines(keepends=True):
        for key, start, end in analyzer.phrases(line.rstrip("\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029")):
            for source, target in index.get(key, ()):
                yield offset + start, offset + end, line[start:end], source, target
        offset += len(line)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Найти русские термины из CSV в текстовом файле.")
    parser.add_argument("glossary", type=Path, help="CSV с колонками source,target")
    parser.add_argument("text", type=Path, help="текст в UTF-8")
    args = parser.parse_args(argv)
    try:
        # Keep CRLF intact so the reported ranges address the supplied text.
        with args.text.open(encoding="utf-8-sig", newline="") as stream:
            text = stream.read()
        with args.glossary.open(encoding="utf-8-sig", newline="") as stream:
            analyzer = Analyzer()
            index = read_glossary(stream, analyzer)
        writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
        writer.writerow(("start", "end", "observed", "source", "target"))
        writer.writerows(matches(text, index, analyzer))
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
