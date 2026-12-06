# CenPo · Center of Power · Güc Mərkəzi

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

`build_rest.py` İqtisadiyyat qatlarını `data_raw/dsk/api/` cədvəllərindən (DSK açıq data API: DT_AB_080 əmək haqqı, DT_AB_076 işsizlik, DT_BA_362 əhalinin gəlirləri, DT_BG_025 pərakəndə ticarət, DT_BE_039–118 investisiyalar) `pipeline/dsk_econ.py` ilə qurur: DSK-nın hər bəndi vahidə və ya iqtisadi rayona adla uyğunlaşdırılır, uyğunlaşmayan bənd qalmır. Naxçıvan MR-in 8 vahidi DSK-da ayrıca yoxdur, onlar MR-in ümumi rəqəmini göstərir və bu, qatda və paneldə yazılır. Gəlir, ticarət və investisiya qatları adambaşınadır (CenPo hesablaması, "Təxmin": DSK-nın cəmi ÷ DSK-nın 01.01.2026 əhalisi); Qarabağ və Şərqi Zəngəzurun 12 vahidində adambaşına rəqəm hesablanmır, çünki əhali rəqəmi orada rayona aid edilən əhalidir. Panellərdə DSK-nın cəmləri "Rəsmi" kimi ayrıca sütundadır. Sənaye, müəssisə və şagird qatları DT_BC_019, DT_BC_018, DT_AC_127 cədvəllərindəndir. Kənd təsərrüfatı qatları (ümumi məhsul adambaşına, bitkiçiliyin payı) açıq data API-sində olmayan "Azərbaycanın kənd təsərrüfatı, 2025" məcmuəsinin cədvəl 2.2-sindən (PDF) `data_raw/dsk/api/AGRI_2025_T2.2_*.csv` fayllarına köçürülüb; sətirlərin cəmi, iqtisadi rayon cəmləri və ölkə rəqəmi ilə tutuşdurma yoxlanılıb.

## Beş dil: azərbaycan, ingilis, türk, çin, rus

Sayt beş dildədir. Xəritənin dili: `?lang=az|en|tr|zh|ru` (seçim yadda saxlanılır), sonra əvvəlki seçim, sonra Bakı saat qurşağı (az), sonra brauzerin dili, yoxsa ingilis. Dil seçimi üst paneldə bir düymədir: cari dil görünür, klikləyəndə digər dillər açılır; seçim səhifəni eyni görünüşlə (hash) yenidən yükləyir. Statik səhifələr `/az/`, `/en/`, `/tr/`, `/zh/`, `/ru/` altındadır, hər səhifədə eyni dil menyusu və beş dilin hreflang-ı var.

Yer adları: AZ və TR-də rəsmi Azərbaycan adı (Şəki rayonu), EN və ZH-də rəsmi ingilis transliterasiyası (Shaki District, Shaki 区; DSK-nın ingilis cədvəllərindən), ZH-də Bakı üçün 巴库, RU-da Azərbaycanın rəsmi rusdilli istifadəsi (Шекинский район, Ханкенди, Шуша; DSK-nın açıq API-si yalnız az və en verir, ona görə rus adları `build_pages.py`-dakı `RU_UNIT` və `RU_REGION` cədvəllərindədir). Ümumi sözlər (rayon, şəhər, iqtisadi rayon) tərcümə olunur; Xəzər dənizi kimi təbii obyektlər dilin öz adı ilə yazılır (Caspian Sea, Hazar Denizi, 里海, Каспийское море). Başqa ad işlədilmir.

```
python3 -I pipeline/build_i18n.py web     # build_rest.py və build_pages.py-dan sonra
```

- `pipeline/i18n_ui.py`: xəritə interfeysinin sətirləri (Azərbaycan mətni → en, tr, zh; rus dili eyni sətirlərlə `RU` cədvəlində). `build_i18n.py` onları `web/js/i18n/<lang>.js`-ə yazır və `web/js`-dəki hər `t("…")` sətrinin tərcüməsi olduğunu yoxlayır (`pipeline/i18n_keys.py`).
- Data mətnləri (yer adları, qatların və mənbələrin təsviri, qeydlər, relyef cədvəlləri, səhifə keçidləri): `web/data/i18n/<lang>.json`. Qat təsvirləri datadan eyni rəqəmlərlə qurulur; skript Azərbaycan mətnini də yenidən qurub `lenses.json` ilə tutuşdurur, fərq olsa dayanır. Mənbə təsvirləri əl ilə tərcümə olunub; Azərbaycan mətni dəyişsə, skript xəbərdarlıq edir.
- Xəritədə `web/js/i18n.js`: `t()`, dilin seçilməsi, datanın tərcüməsi (`localizeData`), `index.html`-in `data-i18n` sətirləri. Rəqəm formatı dilə görədir (`format.js`): 17 248 / 17,248 / 17.248, %5,2 (türk), 236万 (çin), 2,36 млн və км² (rus).

## Statik səhifələr, paylaşım şəkilləri və MCP

Xəritə JavaScript ilə çəkilir; axtarış sistemləri və AI botları (onların çoxu JavaScript işlətmir) üçün eyni data statik HTML kimi də yazılır:

```
python3 -I pipeline/build_pages.py web
npm i --prefix build @fontsource/montserrat@5.1.0 @fontsource/ibm-plex-sans@5.1.0 @fontsource/ibm-plex-mono@5.1.0   # brend şriftləri, bir dəfə
python3 -I pipeline/fonts.py web          # şriftlər saytın özündən: web/fonts/
node pipeline/og_cards.mjs web            # və ya yalnız bəzi dillər: node pipeline/og_cards.mjs web ru
node pipeline/posters.mjs web
python3 -I pipeline/maps_prep.py          # yüklənən xəritələrin geometriyası: build/maps/geo.json
node pipeline/maps.mjs web                # xəritələr: web/maps/<dil>/*.png|pdf|svg (lokal server :8765 şriftlər üçün)
python3 -I pipeline/maps_prep.py --post web   # PNG sıxılır, səhifələr üçün JPEG önizləmə
```

- `build_pages.py` `web/data/*.json`-dan yazır: hər şəhər və rayon (75) və iqtisadi rayon (13; Bakı şəhər səhifəsindədir) üçün beş dildə səhifə (`/az/seki/`, `/en/shaki/`, `/tr/seki/`, `/zh/shaki/`, `/ru/shaki/`), indekslər, 9 sıralama, faktlar (`/az/bilirdinizmi/`, `/en/facts/`, `/tr/biliyor-muydunuz/`, `/zh/facts/`, `/ru/facts/`), açıq data səhifəsi, `web/data/cenpo-units.csv` və `cenpo-regions.csv`, `sitemap.xml` (beş dilin hreflang-ı ilə, 530 səhifə), `robots.txt` (Content-Signal: search, ai-input, ai-train açıqdır), `llms.txt`. Rəqəmlər xəritədəki ilə eynidir, "Rəsmi" və "Təxmin" etiketləri saxlanılır; hər səhifədə schema.org JSON-LD var.
- `fonts.py` brend şriftlərini (Montserrat, IBM Plex Sans, IBM Plex Mono; OFL) `web/fonts/`-a köçürür və `fonts.css` yazır: xəritə və səhifələr şrifti Google-dan yox, cenpo.com-un özündən alır. Google Fonts stilinin gözlənilməsi ilk görüntünü saxlayırdı: Google-un ləng və ya bağlı olduğu şəbəkədə səhifə ~30 saniyə boş qalırdı. Yalnız çin səhifələri Noto Sans SC-ni Google-dan, gözləmədən yükləyir.
- `og_cards.mjs` hər səhifə və fakt üçün 1200×630 paylaşım şəkli çəkir (`web/og/<lang>/`, Playwright); çin mətni sistemin Noto Sans CJK SC şrifti ilə, rus mətni brend şriftlərinin kiril dəsti ilə.
- Yüklənən xəritələr (`/az/xeriteler/`, `/en/maps/`, `/tr/haritalar/`, `/zh/maps/`, `/ru/maps/`): inzibati xəritə (75 şəhər və rayon), iqtisadi rayonlar, Qarabağ və Şərqi Zəngəzur, Naxçıvan, Bakının 12 rayonu; hər biri beş dildə PNG (2400 px), PDF (A4, vektor) və SVG, CC BY 4.0. Sərhədlər rəsmidir (`data_raw/official/`, ETSN), qonşu ölkələr, çaylar və göllər Natural Earth-dəndir. `maps_prep.py` geometriyanı Albers proyeksiyasına salır və şəhər və rayonları bir örtük kimi sadələşdirir (qonşu sərhədlər üst-üstə düşür); `maps.mjs` xəritəni Chromium-da brend şriftləri ilə çəkir, adlar ölçülərək yerləşdirilir: sığarsa ərazinin içində, sığmazsa nöqtə ilə, yoxsa qısa xətlə, heç vaxt başqa adın üstündə deyil. Mətnlər və fayl adları `maps_spec.json`-dadır. Google Şəkillər üçün hər səhifədə ImageObject (lisenziya, istinad) var.
- Zəlzələlər (`/az/zelzeleler/`, `/en/earthquakes/`, `/tr/depremler/`, `/zh/earthquakes/`, `/ru/earthquakes/`): canlı xəritə və siyahı. Səhifə EMSC-CSEM kataloqunu (CC BY 4.0, istinad məcburidir) birbaşa ziyarətçinin brauzerindən oxuyur (CORS açıqdır). EMSC-nin serveri Cloudflare serverlərindən gələn sorğulara 502 verir, ona görə ehtiyat `functions/api/quakes.js`-dir: o, EMSC-ni yoxlayır, alınmasa USGS-dən (ictimai mülkiyyət, kiçik zəlzələləri az göstərir) oxuyur; cavab kənar keşdə 3 dəqiqə (30 gün) ilə 6 saat (10 il) saxlanır. `web/assets/quakes.js` nöqtələri rəsmi sərhədli xəritədə çəkir və episentrin hansı şəhər və ya rayona düşdüyünü xəritənin öz yollarına görə təyin edir. Rəsmi qeydiyyat Respublika Seysmoloji Xidmət Mərkəzindədir (seismology.az), səhifə buna və FHN-in qaydalarına keçid verir. Açıq API: `/api/quakes?range=30d|1y|10y`. Geometriya `maps_prep.py`-dən (`dq` sahələri).
- `functions/mcp.js`: `https://cenpo.com/mcp`, AI agentlər üçün MCP serveri (Cloudflare Pages Function, Streamable HTTP, açarsız, yalnız oxuma). Alətlər: `search_places`, `get_place`, `rank`, `list_indicators`. Qoşmaq: `claude mcp add --transport http cenpo https://cenpo.com/mcp`.
- Xəritədə `#unit=AZ-SAK` rayonu açır; panellərdən statik səhifəyə keçid var.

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

## Mənbə nəzarəti

`python3 -I pipeline/check_sources.py` investisiya rəqəmlərinin (`pipeline/invest.json`) və data mənbələrinin (`sources.json`) quruluşunu və köhnəlməsini yoxlayır; `--online` hər mənbə ünvanının cavabını da yoxlayır. Xəta olsa çıxış kodu 1-dir.
