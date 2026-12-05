# Yerləşdirmə: GitHub → Cloudflare Pages, xam data → cenpo-data repo-su

Qərar (04.12.2026): sayt Cloudflare Pages-də, DNS Cloudflare-də (domen GoDaddy-də qeydiyyatda qalır), kod və emal olunmuş data açıq GitHub repo-sunda, xam data ayrıca `cenpo-data` repo-sunda (bölmə 4). Cloudflare: WESA-nın mövcud hesabı (Kanan.atakisiyev@wesa.az); CenPo orada ayrıca Pages layihəsi və ayrıca zona kimidir. CenPo sonra ayrıca hesaba keçərsə, zona və layihə bu repo-dan yenidən qurulur.

## 1. GitHub

- Təşkilat `CENPO-CenterOfPower` (Free plan), repo `cenpo`, **public**: https://github.com/CENPO-CenterOfPower/cenpo
- `main` = canlı sayt; hər dəyişiklik ayrıca branch və pull request ilə.
- Data repo `cenpo-data` (**public**): xam fayllar, bölmə 4.
- Quraşdırılmış GitHub tətbiqləri: Claude (`cenpo` və `cenpo-data`, kod və data yükləmək üçün), Cloudflare Workers and Pages (yalnız `cenpo`, deploy üçün).

## 2. Cloudflare Pages

- Layihə `cenpo` → https://cenpo.pages.dev. Production branch `main`; Framework preset **None**; Build command boş; Build output directory **`web`**. `main`-ə hər push avtomatik yayımlanır.
- Custom domains: `cenpo.com` və `www.cenpo.com`, hər ikisi **Active**, SSL Cloudflare-dən (04.12.2026). Köhnə A qeydi (Hetzner, CENPO LLC saytı) əvəz olunub. Bu iki qeydi DNS-də əl ilə dəyişmək olmaz, Custom domains bölməsindən idarə olunur.
- `web/_headers`: təhlükəsizlik başlıqları və `/data/*` üçün açıq CORS (başqa saytlar JSON-u birbaşa oxuya bilsin).
- `functions/mcp.js` (repo kökündə): Pages Functions, yalnız `/mcp` marşrutu. Statik fayllar Function-dan keçmir; Free planda gündə 100 000 sorğu limiti yalnız `/mcp`-yə aiddir.
- Statik səhifələr (`web/az/`, `web/en/`, `web/tr/`, `web/zh/`, `web/ru/`), paylaşım şəkilləri (`web/og/`), `sitemap.xml`, `robots.txt`, `llms.txt` `pipeline/build_pages.py`, `pipeline/og_cards.mjs` və `pipeline/posters.mjs` ilə, xəritənin tərcümələri (`web/js/i18n/`, `web/data/i18n/`) `pipeline/build_i18n.py` ilə yaradılır və commit olunur; build əmri yenə boşdur.

## 3. DNS

- Zona `cenpo.com`, Free plan, **Active** (04.12.2026). Nameserverlər: `byron.ns.cloudflare.com`, `teresa.ns.cloudflare.com` (GoDaddy-də 04.12.2026-da dəyişdirilib).
- Qeydlərin tam siyahısı və poçt qaydaları: `docs/dns.md`.

## 4. Xam data: ayrıca repo `cenpo-data`

Qərar (04.12.2026, Kanan): R2 WESA hesabında aktiv deyil, aktiv etmək isə hesabdakı WESA kartını R2 abunəsinə bağlayır. GitHub release-i bu iş sessiyasından yaratmaq mümkün olmadı. Ona görə xam fayllar ayrıca public repo-dadır.

- Repo: https://github.com/CENPO-CenterOfPower/cenpo-data. Fayllar `data_raw/` ilə eyni yolla, dəyişdirilmədən saxlanılır (`.gitattributes`: `* -text`). `SHA256SUMS` və mənbə cədvəli oradadır.
- `data/manifest.json`-da `base_url` = `https://raw.githubusercontent.com/CENPO-CenterOfPower/cenpo-data/<commit>`. Versiya commit-ə bağlanır; `fetch_raw.py` `<base_url>/<path>` endirir və sha256-ı yoxlayır.
- v1: commit `53976a3` (04.12.2026), 12 fayl, 137 MB. v2: commit `46bce93` (04.12.2026), v1 + ETSN-in rayon sərhədləri və yaşayış məntəqələri, 14 fayl, 149 MB. v3: commit `bf866ed` (04.12.2026), v2 + DSK açıq data API-dən əmək haqqı və işsizlik cədvəlləri (`dsk/api/`, JSON cavabının CSV forması), 16 fayl, 149 MB. v4: commit `066587a` (04.12.2026), v3 + əhalinin gəlirləri, pərakəndə ticarət və investisiya cədvəlləri (illər və sətirlər README-dədir), 19 fayl, 149 MB.
- Yeni xam fayl və ya yeni versiya: `cenpo-data`-ya commit, sonra burada manifest-də `base_url` (yeni commit) və hash-lər yenilənir. Tarixçə yenidən yazılmır.
- Hədd: GitHub-da hər fayl 100 MB-dan kiçik olmalıdır (50 MB-dan böyük faylda xəbərdarlıq verir).

### R2 (sonra, data böyüyəndə)

- R2-ni aktiv etmək ödəniş qərarıdır (hesabdakı kart abunəyə bağlanır), onu Kanan verir.
- Bucket `cenpo-data` → Custom domain `data.cenpo.com` (açıq oxuma). Fayllar eyni yollarla yüklənir, manifest-də yalnız `base_url` dəyişir.
- Pulsuz hədd: ayda 10 GB saxlama, 1 mln A və 10 mln B əməliyyatı; çıxış trafiki pulsuzdur.

## Yoxlama

- [x] `https://cenpo.com` və `https://www.cenpo.com` xəritəni açır, SSL keçərlidir (04.12.2026).
- [ ] `https://cenpo.com/data/world.json` cavabında `access-control-allow-origin: *` var.
- [x] `drive.cenpo.com` əvvəlki kimi işləyir. [ ] cenpo.com poçtu göndərir və qəbul edir.
- [x] `python3 pipeline/fetch_raw.py` bütün faylları `cenpo-data`-dan endirir və hash-ləri keçir (04.12.2026, 12/12).
