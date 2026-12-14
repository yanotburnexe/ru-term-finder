# ru-term-finder

Your glossary lists **повышенный спрос** (*high demand*). The text you're translating says **из-за повышенного спроса** (*because of high demand*). This tool finds the phrase even though both words have changed their endings. It shows you the wording from the text alongside the translation from your glossary.

[Инструкция на русском](README.ru.md)

## Try the example

You'll need Python 3.10 or later. On macOS or Linux, run these commands in a terminal. The first install downloads the language tools. After that, you can work offline.

```sh
git clone https://github.com/yanotburnexe/ru-term-finder.git
cd ru-term-finder
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/ru-term-finder examples/glossary.csv examples/sample.txt
```

The sample has three sentences. You should see two matches.

| start | end | observed | source | target |
| ---: | ---: | --- | --- | --- |
| 25 | 43 | повышенного спроса | повышенный спрос | high demand |
| 65 | 83 | бонусной программы | бонусная программа | rewards program |

The third sentence says the festivals **повысили спрос** (*increased demand*). Here *increased* is a verb, so the glossary entry for *high demand* stays out of the results.

## Use your own glossary

Save your glossary as a UTF-8 CSV with the header `source,target`. Put one Russian phrase of 2 to 8 words and its translation on each row. The translation can be in any language. [Example CSV](examples/glossary.csv)

Save your Russian text as a UTF-8 text file. Use the command below to write the matches to a tab-separated file you can open in a spreadsheet.

```sh
.venv/bin/ru-term-finder glossary.csv document.txt > matches.tsv
```

Each row gives you the phrase as it appears in the text, the glossary entry and its translation. The first two columns are character positions, counting from zero. The end position is the first character after the match. If nothing matches, the file contains only the header.

Punctuation and line breaks interrupt a phrase. The tool can also miss unfamiliar words or suggest the wrong meaning for a word with several senses. Check the surrounding sentence before using a suggestion.
