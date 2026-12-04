# Data mənbələri və lisenziyalar

Hər fayl `data/manifest.json`-da sha256 ilə qeyd olunub. Xam fayllar ayrıca [CENPO-CenterOfPower/cenpo-data](https://github.com/CENPO-CenterOfPower/cenpo-data) repo-sunda dəyişdirilmədən saxlanılır (DSK API cədvəlləri API-nin JSON cavabının CSV formasıdır, rəqəmlər dəyişməyib), `pipeline/fetch_raw.py` onları endirib hash-i yoxlayır. Bu repo-da yalnız DSK cədvəlləri (kiçik, rəsmi) və emal olunmuş sayt datası (`web/data/`) saxlanılır.

| Mənbə | Nə üçün | Lisenziya | Versiya |
|---|---|---|---|
| Azərbaycan Respublikasının Dövlət Statistika Komitəsi, cədvəl 2.4 ([stat.gov.az](https://www.stat.gov.az/source/demoqraphy/ap/)) | Əhali, ərazi, sıxlıq (75 vahid, Bakının 12 rayonu) | DSK-nın istifadə şərtləri, mənbə göstərilməklə | 01.01.2026; 2019 siyahıyaalması |
| Həmin komitə, açıq data API: cədvəl [DT_AB_080](https://www.azstat.gov.az/AsisOpenDataApi/data?table_id=DT_AB_080&lang=az) (orta aylıq nominal əmək haqqı) və [DT_AB_076](https://www.azstat.gov.az/AsisOpenDataApi/data?table_id=DT_AB_076&lang=az) (işsizlik səviyyəsi), [opendata.az](https://opendata.az/) | Əmək haqqı və işsizlik qatları və panelləri: 67 şəhər və rayon öz rəqəmi ilə, Naxçıvan MR-in 8 vahidi ümumi rəqəmlə, 14 iqtisadi rayon | CC0 | 2015–2025 |
| Prezidentin 07.07.2021 tarixli Fərmanı ([taxes.gov.az](https://www.taxes.gov.az/az/post/1447)) | 14 iqtisadi rayon və tərkibi | Rəsmi sənəd | 2021 |
| Azərbaycan Respublikasının Ekologiya və Təbii Sərvətlər Nazirliyi, Geodeziya və Kartoqrafiya Agentliyi: [Azərbaycanın rayonları](https://opendata.az/@azerbaycan-respublikasinin-ekologiya-ve-tebii-servetler-nazirliyi/azerbaycanin-rayonlari) (opendata.az) | Şəhər və rayonların sərhədləri, ölkə konturu, sahil xətti | CC BY | 22.07.2025 |
| Həmin agentlik: [Azərbaycanın şəhərləri və inzibati ərazi vahidləri](https://opendata.az/@azerbaycan-respublikasinin-ekologiya-ve-tebii-servetler-nazirliyi/azerbaycanin-seherleri-ve-inzibati-erazi-vahidleri) (opendata.az) | 4 589 yaşayış məntəqəsi; hələlik Ağdərə rayonunun mərkəzi | CC BY | 22.07.2025 |
| [Natural Earth](https://www.naturalearthdata.com/) 1:10m | Qonşu ölkələr, göllər, çaylar, şəhər əraziləri | İctimai mülkiyyət | v5.1 |
| NASA Visible Earth, GEBCO_08 topoqrafiyası ([visibleearth.nasa.gov](https://visibleearth.nasa.gov/)) | Qurunun hündürlüyü, 1′ | İctimai mülkiyyət | 2008 |
| NOAA NCEI ETOPO1, Fatiando a Terra 10′ ([github](https://github.com/fatiando-data/earth-topography-10arcmin)) | Xəzərin dərinliyi, düzənliklər | İctimai mülkiyyət | release v1 |
| [GeoNames](https://www.geonames.org/) (npm `cities.json` 1.1.67) | Şəhər və rayon mərkəzlərinin koordinatları | CC BY 4.0 | 2025 |
| [geoBoundaries](https://www.geoboundaries.org/) AZE ADM2 (mənbəyi Wikipedia) | Yalnız sərhəd yoxlaması üçün, saytda istifadə olunmur | CC BY-SA 3.0 | 2023-12-12 |
| [usaciv](https://github.com/karpathy/usaciv) | Xəritə mühərriki | MIT | 2026 |
| Montserrat, IBM Plex (Google Fonts) | Şriftlər | SIL OFL 1.1 | |

CenPo-nun özünün hesabladığı data (altıbucaqlı şəbəkə, relyef sinifləri, rayon mərkəzlərinin xəritə koordinatları) CC BY 4.0 ilədir: istifadə edərkən "CenPo" mənbə kimi göstərilir.

Sərhədlər rəsmidir (yuxarıda, opendata.az). Fayl `pipeline/ingest_official.py` ilə yoxlanılıb: 75 / 75 vahid, üst-üstə düşmə və boşluq yoxdur. 6 vahiddə xəritədəki sahə DSK rəqəmindən 10%-dən çox fərqlənir; bu, iki rəsmi mənbə arasındakı fərqdir və saytın Mənbələr bölməsində göstərilir. Panellərdəki sahə rəqəmləri DSK-dandır.
