# Translation Plugins V8 — Arabic dialect support

GeminiPlugin, OpenRouterPlugin and OmniRoutePlugin now share 31 Arabic dialect/region choices, each with Arabic-script and Latin-script Arabizi variants (62 identifiers). Existing V7 API options and Tunisian aliases are preserved. No extra dependencies or constructor options are needed. All other plugins and the TranslatorPlugin base class are unchanged.

## Language identifiers

| Variety | Arabic script | Latin script | Regional aliases |
|---|---|---|---|
| Tunisian Arabic (Derja / الدارجة التونسية) — الدارجة التونسية | `aeb` | `aeb-Latn` | `ar-TN` |
| Moroccan Arabic (Darija) — الدارجة المغربية | `ary` | `ary-Latn` | `ar-MA` |
| Algerian Arabic (Darja) — الدارجة الجزائرية | `arq` | `arq-Latn` | `ar-DZ` |
| Libyan Arabic — اللهجة الليبية | `ayl` | `ayl-Latn` | `ar-LY` |
| Hassaniya Arabic — الحسانية | `mey` | `mey-Latn` | `ar-MR` |
| Egyptian Arabic (Masri) — اللهجة المصرية | `arz` | `arz-Latn` | `ar-EG` |
| Saidi Arabic (Upper Egyptian) — اللهجة الصعيدية | `aec` | `aec-Latn` | — |
| Sudanese Arabic — اللهجة السودانية | `apd` | `apd-Latn` | `ar-SD` |
| Chadian Arabic — العربية التشادية | `shu` | `shu-Latn` | `ar-TD` |
| Levantine Arabic (Shami) — اللهجة الشامية | `apc` | `apc-Latn` | — |
| Syrian Arabic — اللهجة السورية | `ar-SY` | `ar-Latn-SY` | — |
| Lebanese Arabic — اللهجة اللبنانية | `ar-LB` | `ar-Latn-LB` | — |
| Palestinian Arabic — اللهجة الفلسطينية | `ar-PS` | `ar-Latn-PS` | — |
| Jordanian Arabic — اللهجة الأردنية | `ar-JO` | `ar-Latn-JO` | — |
| Iraqi Arabic (Mesopotamian) — اللهجة العراقية | `acm` | `acm-Latn` | `ar-IQ` |
| North Mesopotamian Arabic — اللهجة العربية في شمال بلاد الرافدين | `ayp` | `ayp-Latn` | — |
| Gulf Arabic (Khaleeji) — اللهجة الخليجية | `afb` | `afb-Latn` | — |
| Saudi Arabic — اللهجة السعودية | `ar-SA` | `ar-Latn-SA` | — |
| Najdi Arabic — اللهجة النجدية | `ars` | `ars-Latn` | — |
| Hijazi Arabic — اللهجة الحجازية | `acw` | `acw-Latn` | — |
| Kuwaiti Arabic — اللهجة الكويتية | `ar-KW` | `ar-Latn-KW` | — |
| Bahraini Arabic — اللهجة البحرينية | `ar-BH` | `ar-Latn-BH` | — |
| Baharna Arabic — اللهجة البحرانية | `abv` | `abv-Latn` | — |
| Qatari Arabic — اللهجة القطرية | `ar-QA` | `ar-Latn-QA` | — |
| Emirati Arabic — اللهجة الإماراتية | `ar-AE` | `ar-Latn-AE` | — |
| Omani Arabic — اللهجة العمانية | `acx` | `acx-Latn` | `ar-OM` |
| Dhofari Arabic — اللهجة الظفارية | `adf` | `adf-Latn` | — |
| Yemeni Arabic — اللهجة اليمنية | `ar-YE` | `ar-Latn-YE` | — |
| Sanaani Arabic — اللهجة الصنعانية | `ayn` | `ayn-Latn` | — |
| Taizzi-Adeni Arabic — اللهجة التعزية العدنية | `acq` | `acq-Latn` | — |
| Hadrami Arabic — اللهجة الحضرمية | `ayh` | `ayh-Latn` | — |

## Usage

```python
plugin.translate("How are you?", "en", "ary")
plugin.translate("How are you?", "en", "arq-Latn")
plugin.translate("توحشتك برشا", "aeb", "arz")
plugin.translate("Hello", "en", "ar-Latn-LB")
print(plugin.getLanguages(plugin.model))
```

Country tags are convenient regional translation targets, not claims that a country has a single dialect. They are separate from more specific regional varieties (e.g. `ar-SA` vs `ars` or `acw`). Names, country aliases, case-insensitive and underscore tags, and common Arabic labels are accepted. `ar-LB-Latn` is accepted as an alias for `ar-Latn-LB`; `ar-MA-Latn` and `ar-Latn-MA` map to `ary-Latn`. Existing bare `Derja` and `Darija` continue to mean Tunisian for backward compatibility: use `Moroccan Darija` or `ary` for Moroccan. `ajp` is accepted as a legacy alias for `apc` (Levantine); use the specific country tags for Palestinian or Jordanian. Generic `ar` and `arb` are unchanged, and are not mapped to dialects.

The source prompt identifies the dialect and natural code-switching. The target prompt requests local vocabulary and grammar, and the requested writing system, rather than MSA or another dialect. Same-dialect, same-script aliases keep the existing no-op behavior; cross-dialect and cross-script translation calls the API.

The codes appear automatically in `getLanguages(model)` without overwriting the existing catalog. This is a prompt-supported catalog, not a list of provider-certified languages. Coverage and naturalness vary by model, especially for smaller dialects and Arabizi (which has no single spelling standard). No live inference was tested.

## Verification

`python -m unittest discover -v` — 36 tests, including 5 new tests exercising all 62 identifiers as sources and targets on all 3 mocked APIs. The V7 catalog test was updated for the expanded catalog; its other assertions remain intact. No pathlib imports or Path calls.

Language code references: https://iso639-3.sil.org/ ; https://www.unicode.org/cldr/charts/44/supplemental/language_matching.html ; https://sites.psu.edu/symbolcodes/languages/mideast/arabic/ .
