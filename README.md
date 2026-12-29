# Diplomatarium Wettingense

Maschinelle Umschrift und Website zum Urkundenbuch des Klosters Wettingen, um 1490 von Petrus Numagen
geschrieben (Aarau, Staatsarchiv Aargau, AA/3116): <https://thodel.github.io/wettingen/>

| Pfad | Inhalt |
|---|---|
| `data/pages.jsonl` | je Seite: Bezeichnung, IIIF-Adresse, Zeilen (`k` Art, `t` Text, `g` Lage in 1/10000 der Bildbreite) |
| `prompts/lesung.md` | Leseregeln |
| `scripts/build_site.py` | baut `site/data/` aus `data/` (nur Standardbibliothek) |
| `scripts/pipeline/` | Bilder holen, Zeilen suchen (kraken), lesen (Claude Opus 5.6), zusammenführen |

Arten der Zeilen: `h` Überschrift, `s` Beginn eines Stücks ohne Überschrift, `t` Text, `m` Randnotiz,
`f` Blattzahl, `p` Stempel oder moderne Notiz, `z` Beschreibung eines Wappens oder Zeichens.

Lokal: `python3 scripts/build_site.py && python3 -m http.server -d site`

Jede Seite wurde einmal gelesen. **Nichts ist von Hand geprüft.**

## Bilder

Die Bilder liegen nicht in diesem Repository. Die Website lädt sie über IIIF von
[e-codices](https://www.e-codices.unifr.ch/de/list/one/saa/AA3116) (DOI 10.5076/e-codices-saa-AA3116).

## Lizenz

Umschrift, Daten und Texte: CC BY-SA 4.0 (`LICENSE`). Für die Bilder gelten die Bedingungen von e-codices.
