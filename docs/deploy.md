# Yerləşdirmə: GitHub → Cloudflare Pages, xam data → GitHub Releases

Qərar (04.12.2026): sayt Cloudflare Pages-də, DNS Cloudflare-də (domen GoDaddy-də qeydiyyatda qalır), kod və emal olunmuş data açıq GitHub repo-sunda, xam data həmin repo-nun release-ində (bölmə 4). Cloudflare: WESA-nın mövcud hesabı (Kanan.atakisiyev@wesa.az); CenPo orada ayrıca Pages layihəsi və ayrıca zona kimidir. CenPo sonra ayrıca hesaba keçərsə, zona və layihə bu repo-dan yenidən qurulur.

## 1. GitHub

- Təşkilat `CENPO-CenterOfPower` (Free plan), repo `cenpo`, **public**: https://github.com/CENPO-CenterOfPower/cenpo
- `main` = canlı sayt; hər dəyişiklik ayrıca branch və pull request ilə.
- Quraşdırılmış GitHub tətbiqləri (yalnız `cenpo` repo-su): Claude (kod yükləmək üçün), Cloudflare Workers and Pages (deploy üçün).

## 2. Cloudflare Pages

- Layihə `cenpo` → https://cenpo.pages.dev. Production branch `main`; Framework preset **None**; Build command boş; Build output directory **`web`**. `main`-ə hər push avtomatik yayımlanır.
- Custom domains: `cenpo.com` və `www.cenpo.com`, hər ikisi **Active**, SSL Cloudflare-dən (04.12.2026). Köhnə A qeydi (Hetzner, CENPO LLC saytı) əvəz olunub. Bu iki qeydi DNS-də əl ilə dəyişmək olmaz, Custom domains bölməsindən idarə olunur.
- `web/_headers`: təhlükəsizlik başlıqları və `/data/*` üçün açıq CORS (başqa saytlar JSON-u birbaşa oxuya bilsin).

## 3. DNS

- Zona `cenpo.com`, Free plan, **Active** (04.12.2026). Nameserverlər: `byron.ns.cloudflare.com`, `teresa.ns.cloudflare.com` (GoDaddy-də 04.12.2026-da dəyişdirilib).
- Qeydlərin tam siyahısı və poçt qaydaları: `docs/dns.md`.

## 4. Xam data: GitHub Releases

Qərar (04.12.2026, Kanan): R2 WESA hesabında aktiv deyil, aktiv etmək isə hesabdakı WESA kartını R2 abunəsinə bağlayır. Ona görə xam fayllar indilik repo-nun release-indədir.

- Release `raw-v1`: 12 fayl, 137 MB. Asset adları və sha256 `data/manifest.json`-dadır; `pipeline/fetch_raw.py` onları endirib yoxlayır.
- Yeni xam fayl və ya yeni versiya: yeni release (`raw-v2`), manifest-də `base_url` və hash-lər yenilənir. Köhnə release silinmir, köhnə commit-lər öz datası ilə qurulmağa davam edir.
- Hədd: hər asset 2 GB-dan kiçik olmalıdır; endirmə pulsuzdur.

### R2 (sonra, data böyüyəndə)

- R2-ni aktiv etmək ödəniş qərarıdır (hesabdakı kart abunəyə bağlanır), onu Kanan verir.
- Bucket `cenpo-data` → Custom domain `data.cenpo.com` (açıq oxuma). Fayllar eyni asset adları ilə yüklənir, manifest-də yalnız `base_url` dəyişir.
- Pulsuz hədd: ayda 10 GB saxlama, 1 mln A və 10 mln B əməliyyatı; çıxış trafiki pulsuzdur.

## Yoxlama

- [x] `https://cenpo.com` və `https://www.cenpo.com` xəritəni açır, SSL keçərlidir (04.12.2026).
- [ ] `https://cenpo.com/data/world.json` cavabında `access-control-allow-origin: *` var.
- [x] `drive.cenpo.com` əvvəlki kimi işləyir. [ ] cenpo.com poçtu göndərir və qəbul edir.
- [ ] `python3 pipeline/fetch_raw.py` bütün faylları `raw-v1` release-indən endirir və hash-ləri keçir.
