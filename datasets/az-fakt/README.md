---
pretty_name: AZ-Fakt
license: cc-by-4.0
language: [az, en, ru]
size_categories: [1K<n<10K]
task_categories: [question-answering]
tags: [azerbaijan, official-statistics, toponyms, low-resource-language, benchmark]
configs:
- config_name: qa
  default: true
  data_files: qa.jsonl
- config_name: places
  data_files: places.csv
- config_name: units
  data_files: units.csv
---

# AZ-Fakt: Azərbaycan haqqında rəsmi faktlar / Official facts about Azerbaijan

**AZ** Azərbaycanın rəsmi yer adları və rəsmi statistikası: açıq dataset və süni intellekt modellərinin Azərbaycanı nə qədər tanıdığını yoxlayan sual dəsti. Heç nə uydurulmayıb və heç nə təxmin edilməyib: hər sətir rəsmi mənbədən gəlir, hər sual mənbəsi ilə verilir.

**EN** Official Azerbaijani place names and official statistics as an open dataset, plus a question set for checking how well language models know Azerbaijan. Nothing is invented or estimated: every row comes from an official source and every question carries its source.

Hugging Face: [CENPO/az-fakt](https://huggingface.co/datasets/CENPO/az-fakt) · Made by [CenPo / Center of Power](https://cenpo.com) · version 1.1.0 · prepared 08.12.2026

## Files

| File | What | Rows |
|---|---|---|
| `places.csv` | Official settlements: names in Azerbaijani, English, Russian; kind (city, settlement, village); district; coordinates | 4 589 |
| `units.csv` | Cities and districts: names, economic region, population (01.01.2026, 2019), area, average monthly wage (2025), unemployment (2025) | 75 |
| `qa.jsonl` | Questions, each with one checked answer, in Azerbaijani and English | 745 |
| `manifest.json` | sha256 and size of each file | |
| `run_eval.py` | Asks a model the questions (Anthropic, OpenAI-compatible, Google; no packages needed) | |
| `evaluate.py` | Scores a model's answers (accuracy, abstentions, wrong answers per question type) | |

Question types (counts): population 75, area 75, economic region 75, wage 67, unemployment 65, ranking 4, village count 84, English place name 150, Russian place name 150.

`qa.jsonl` fields: `id`, `type`, `question_az`, `question_en`, `answer`, `answer_en` (English form of the answer, only for economic regions and rankings), `answer_type` (`number` or `text`), `unit`, `as_of`, `source` (`name`, `url`), `license`, `tag` (always `official`).

## Sources and licences

| Data | Source | Licence |
|---|---|---|
| Settlements and their names, coordinates (22.07.2025) | Ministry of Ecology and Natural Resources, Geodesy and Cartography Agency, via [opendata.az](https://opendata.az/@azerbaycan-respublikasinin-ekologiya-ve-tebii-servetler-nazirliyi/azerbaycanin-seherleri-ve-inzibati-erazi-vahidleri) | CC BY |
| Population and area (01.01.2026) | State Statistical Committee (DSK), [table 2.4](https://www.stat.gov.az/source/demoqraphy/ap/) | DSK terms: credit the source |
| Wage and unemployment (2025) | DSK open data API, tables [DT_AB_080](https://www.azstat.gov.az/AsisOpenDataApi/data?table_id=DT_AB_080&lang=az) and [DT_AB_076](https://www.azstat.gov.az/AsisOpenDataApi/data?table_id=DT_AB_076&lang=az) | CC0 |
| Economic regions | Presidential Decree of 07.07.2021 | Official document |

The compilation is released under **CC BY 4.0**; each part keeps its own terms above. When you use it, credit "CenPo (cenpo.com), based on ETSN and DSK data". Source files with checksums: [cenpo-data](https://github.com/CENPO-CenterOfPower/cenpo-data); how each figure is used: [cenpo.com/en/data/](https://cenpo.com/en/data/).

## Known limits

- The 8 units of Nakhchivan carry one figure for the whole republic in DSK's wage and unemployment tables, so they have **no wage or unemployment rows** here.
- For the Karabakh and East Zangezur districts DSK gives the population assigned to the district; it is not a measured resident count.
- In the ETSN place list the `etsn_id` is missing for Baku city and repeated for two places; `object_id` is unique and is the key to use. English and Russian names are ETSN's own transliterations. Villages are the ETSN's "kənd" entries: counts are of the list on 22.07.2025, not a census.
- Rankings are asked only where the top value is unique. Figures are as published at the dates in `as_of`; a model trained on later data may be right with a different number.
- A benchmark loses meaning once it is in training data. Use `qa.jsonl` to evaluate, not to train, and say which version you used.

## Use

```bash
# 1. ask a model (closed book, temperature 0; key from an environment variable, never stored): try 20 questions first
export ANTHROPIC_API_KEY=...        # or OPENAI_API_KEY / GOOGLE_API_KEY
python3 run_eval.py --provider anthropic --model MODEL_NAME --lang az --limit 20
python3 run_eval.py --provider anthropic --model MODEL_NAME --lang az          # all 745; can be stopped and resumed
# 2. score it
python3 evaluate.py results/MODEL_NAME__az.jsonl
```

`evaluate.py` reports, per question type, accuracy (exact and within 1%), abstentions ("I don't know", reported separately because it is better than a confident wrong answer), wrong answers and missing answers. `run_eval.py --provider echo` and `--provider abstain` are offline tests of the pipeline. Any OpenAI-compatible service works with `--provider openai --base-url URL --key-env VARIABLE`.

## Citation

CenPo. *AZ-Fakt: official facts about Azerbaijan*, version 1.1.0, 2026. https://cenpo.com
