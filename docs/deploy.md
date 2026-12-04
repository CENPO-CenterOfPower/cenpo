# Yerləşdirmə: GitHub → Cloudflare Pages, data → Cloudflare R2

Qərar (04.12.2026): sayt Cloudflare Pages-də, DNS Cloudflare-də (domen GoDaddy-də qeydiyyatda qalır), kod və emal olunmuş data açıq GitHub repo-sunda, xam data R2-də (`data.cenpo.com`). Bütün hesablar CenPo-nun adınadır və cenpo.com poçtu ilə açılır, WESA hesablarından ayrıdır. Hər hesabda 2FA, ən azı iki admin.

## 1. GitHub

- Təşkilat `CENPO-CenterOfPower` (Free plan), repo `cenpo`, **public**: https://github.com/CENPO-CenterOfPower/cenpo
- Bu qovluq ora push olunur. `main` = sayt; hər dəyişiklik ayrıca branch və pull request ilə.

## 2. Cloudflare hesabı və DNS

- Hesab cenpo.com poçtu ilə; 2FA.
- **Add a domain** → `cenpo.com` → Free plan → DNS qeydlərini GoDaddy faylından import et (`docs/dns.md`).
- GoDaddy → cenpo.com → **Nameservers** → öz nameserverlərini daxil et → Cloudflare-in verdiyi iki ünvan.

## 3. Cloudflare Pages

- Workers & Pages → Create → Pages → **Connect to Git** → GitHub-da `CENPO-CenterOfPower/cenpo` repo-suna icazə ver.
- Production branch `main`; Framework preset **None**; Build command boş; Build output directory **`web`**.
- Deploy-dan sonra: Custom domains → `cenpo.com` və `www.cenpo.com`. DNS Cloudflare-də olduğu üçün qeydlər və SSL avtomatik yaranır.
- `web/_headers`: təhlükəsizlik başlıqları və `/data/*` üçün açıq CORS (başqa saytlar JSON-u birbaşa oxuya bilsin).

## 4. Cloudflare R2

- R2 → bucket `cenpo-data` → Settings → Custom domain `data.cenpo.com` (açıq oxuma).
- API token: yalnız bu bucket üçün **Object Read & Write**. Xam faylları (`data/manifest.json`, ~137 MB) bu token ilə yükləmək olar; açar heç vaxt repo-ya yazılmır.
- Pulsuz hədd: ayda 10 GB saxlama, 1 mln A və 10 mln B əməliyyatı; çıxış trafiki pulsuzdur.

## Yoxlama

- `https://cenpo.com` və `https://www.cenpo.com` açılır, SSL keçərlidir.
- `https://cenpo.com/data/world.json` cavabında `access-control-allow-origin: *` var.
- cenpo.com poçtu göndərir və qəbul edir.
- `python3 pipeline/fetch_raw.py` bütün faylları `data.cenpo.com`-dan endirir və hash-ləri keçir.
