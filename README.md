# CenPo

**Azərbaycana açıq qapı.** Azərbaycanın açıq data atlası: ölkənin relyefi, suları, iqtisadi rayonları və rəsmi statistikası bir altıbucaqlı xəritədə, hər rəqəm mənbəyi və tarixi ilə. Sayt: [cenpo.com](https://cenpo.com).

*The open door to Azerbaijan: an open data atlas of Azerbaijan. Code MIT; data under their sources' licenses.*

Status: **prototip**. Sərhədlər rəsmidir: Ekologiya və Təbii Sərvətlər Nazirliyinin Geodeziya və Kartoqrafiya Agentliyi, opendata.az (CC BY), 22.07.2025.

## Quruluş

| Qovluq | Nə var |
|---|---|
| `web/` | Statik sayt (Cloudflare Pages bu qovluğu yayımlayır, build yoxdur). `web/data/` emal olunmuş data, açıq JSON. |
| `pipeline/` | Datanı xam mənbələrdən quran Python skriptləri və testlər |
| `data/manifest.json` | Xam faylların siyahısı: mənbə, lisenziya, ölçü, sha256 |
| `data_raw/` | Xam fayllar (gitdə yalnız DSK cədvəlləri; qalanı `fetch_raw.py` ilə [cenpo-data](https://github.com/CENPO-CenterOfPower/cenpo-data) repo-sundan) |
| `docs/` | Yerləşdirmə (`deploy.md`) və DNS (`dns.md`) |

## Saytı lokal işə salmaq

```
cd web
python3 -m http.server 8765
# http://127.0.0.1:8765/
```

## Datanı yenidən qurmaq

```
pip install -r pipeline/requirements.txt
python3 pipeline/fetch_raw.py
python3 pipeline/build_population.py data_raw/dsk/2_4en.xls data_raw/dsk/dsk_units.json
python3 pipeline/ingest_official.py data_raw/etsn/azrbaycan_rayonlar.geojson data_raw --name-field Name_AZ --agency \
  --publisher "Azərbaycan Respublikasının Ekologiya və Təbii Sərvətlər Nazirliyi" \
  --title "Azərbaycanın rayonları (Geodeziya və Kartoqrafiya Agentliyi)" --date "22.07.2025" --license "CC BY (opendata.az)" \
  --url "https://opendata.az/@azerbaycan-respublikasinin-ekologiya-ve-tebii-servetler-nazirliyi/azerbaycanin-rayonlari"
python3 pipeline/build_world.py data_raw web/data --boundaries data_raw/official/units_official.geojson
python3 pipeline/build_rest.py web/data data_raw/dsk/dsk_units.json
```

Yoxlamalar: hər vahidin mərkəzi (GeoNames) öz konturunun içində; DSK-da 75 vahidin cəmi ölkə rəqəminə (10 262 400) bərabər.

`build_rest.py` İqtisadiyyat qatlarını `data_raw/dsk/api/` cədvəllərindən (DSK açıq data API: DT_AB_080 əmək haqqı, DT_AB_076 işsizlik, DT_BA_362 əhalinin gəlirləri, DT_BG_025 pərakəndə ticarət, DT_BE_039–118 investisiyalar) `pipeline/dsk_econ.py` ilə qurur: DSK-nın hər bəndi vahidə və ya iqtisadi rayona adla uyğunlaşdırılır, uyğunlaşmayan bənd qalmır. Naxçıvan MR-in 8 vahidi DSK-da ayrıca yoxdur, onlar MR-in ümumi rəqəmini göstərir və bu, qatda və paneldə yazılır. Gəlir, ticarət və investisiya qatları adambaşınadır (CenPo hesablaması, "Təxmin": DSK-nın cəmi ÷ DSK-nın 01.01.2026 əhalisi); Qarabağ və Şərqi Zəngəzurun 12 vahidində adambaşına rəqəm hesablanmır, çünki əhali rəqəmi orada rayona aid edilən əhalidir. Panellərdə DSK-nın cəmləri "Rəsmi" kimi ayrıca sütundadır.

## Rəsmi sərhədlər

```
python3 pipeline/ingest_official.py <fayl: .zip | .shp | .geojson> data_raw --publisher "<mənbə>" --date "<tarix>" --license "<şərtlər>"
# hesabat: data_raw/official/check_report.md
python3 pipeline/build_world.py data_raw web/data --boundaries data_raw/official/units_official.geojson
python3 pipeline/build_rest.py web/data data_raw/dsk/dsk_units.json
```

`ingest_official.py` istənilən koordinat sistemini və ad sahəsini tanıyır, obyektləri DSK-nın 75 vahidinə uyğunlaşdırır və yoxlayır: əhatə, yer, sahə (DSK ilə: PASS ≤ max(3%, 6 km²), FAIL > max(10%, 15 km²)), mərkəz, üst-üstə düşmə, boşluqlar, ölkə cəmi. FAIL olan fayl xəritəyə buraxılmır. `--agency`: fayl dövlətin xəritə qurumundandır, DSK ilə sahə fərqi iki rəsmi mənbə arasındakı fərq kimi WARN olur (Mənbələrdə göstərilir); əhatə, yer, mərkəz və topologiya xətaları yenə FAIL-dır. Rəsmi sərhədlə Ağdərə ayrıca çəkilir, sayt mətnləri və Mənbələr özü dəyişir.

Vəziyyət (04.12.2026): xəritə ETSN-in faylındandır (opendata.az, 22.07.2025): 75 / 75 vahid, Ağdərə daxil; 54-ü DSK sahəsinə 3% daxilində uyğundur, 6-sı 10%-dən çox fərqlənir (Lənkəran −23%, Gəncə +17%, Salyan +15%, Şamaxı −12%, Xızı +11%, Mingəçevir −11%); üst-üstə düşmə və boşluq yoxdur; ölkə cəmi −0,4%. Müqayisə üçün: Natural Earth 16 / 74 (3% daxilində), geoBoundaries ADM2 28 / 74, hər ikisində Ağdərə yoxdur.

Testlər (fixture-lər Natural Earth-dən qurulur, rəsmi data deyil):

```
python3 pipeline/tests/test_official.py data_raw --build
```

## Yerləşdirmə və saxlama

- Kod və emal olunmuş data: bu repo (GitHub). `main` branch-ı Cloudflare Pages-ə avtomatik yayımlanır.
- Xam data: ayrıca [cenpo-data](https://github.com/CENPO-CenterOfPower/cenpo-data) repo-su (19 fayl, 149 MB), manifest konkret commit-ə bağlıdır. Hər faylın sha256-ı `data/manifest.json`-dadır. Data böyüyəndə Cloudflare R2-yə (`data.cenpo.com`) keçmək olar: `fetch_raw.py --base` eyni quruluşlu istənilən güzgünü qəbul edir.
- Ətraflı: `docs/deploy.md`.

## Lisenziya

Kod: MIT (`LICENSE`). Data: mənbələrin lisenziyaları (`DATA-SOURCES.md`); CenPo-nun hesabladığı data CC BY 4.0. CenPo adı və loqosu lisenziyaya daxil deyil. Xəritə mühərriki [usaciv](https://github.com/karpathy/usaciv) əsasındadır (© 2026 Andrej Karpathy, MIT, `LICENSE-usaciv.txt`).
