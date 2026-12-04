# Yerləşdirmə: GitHub → Cloudflare Pages, data → Cloudflare R2

Qərar (04.12.2026): sayt Cloudflare Pages-də, DNS Cloudflare-də (domen GoDaddy-də qeydiyyatda qalır), kod və emal olunmuş data açıq GitHub repo-sunda, xam data R2-də (`data.cenpo.com`). Cloudflare: WESA-nın mövcud hesabı (Kanan.atakisiyev@wesa.az); CenPo orada ayrıca Pages layihəsi və ayrıca zona kimidir. CenPo sonra ayrıca hesaba keçərsə, zona və layihə bu repo-dan yenidən qurulur.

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

## 4. Cloudflare R2

- R2 → bucket `cenpo-data` → Settings → Custom domain `data.cenpo.com` (açıq oxuma).
- API token: yalnız bu bucket üçün **Object Read & Write**, qısa müddətli. Xam faylları (`data/manifest.json`, ~137 MB) bu token ilə yükləmək olar; açar heç vaxt repo-ya yazılmır.
- Pulsuz hədd: ayda 10 GB saxlama, 1 mln A və 10 mln B əməliyyatı; çıxış trafiki pulsuzdur.

## Yoxlama

- [x] `https://cenpo.com` və `https://www.cenpo.com` xəritəni açır, SSL keçərlidir (04.12.2026).
- [ ] `https://cenpo.com/data/world.json` cavabında `access-control-allow-origin: *` var.
- [x] `drive.cenpo.com` əvvəlki kimi işləyir. [ ] cenpo.com poçtu göndərir və qəbul edir.
- [ ] `python3 pipeline/fetch_raw.py` bütün faylları `data.cenpo.com`-dan endirir və hash-ləri keçir (R2 qurulandan sonra).
