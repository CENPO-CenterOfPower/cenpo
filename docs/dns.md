# cenpo.com DNS: köçürmədən əvvəlki vəziyyət

Yoxlanılıb **04.12.2026**, açıq DNS (dns.google) ilə. Nameserverlər: `ns31.domaincontrol.com`, `ns32.domaincontrol.com` (GoDaddy). Son dəyişiklik: SOA seriyası 2026091609 (16.09.2026).

| Növ | Ad | Dəyər | Qeyd |
|---|---|---|---|
| MX | `@` | `0 cenpo-com.mail.protection.outlook.com` | Microsoft 365 poçtu |
| TXT | `@` | `NETORGFT19277820.onmicrosoft.com` | Microsoft 365 domen təsdiqi |
| TXT | `@` | `v=spf1 include:secureserver.net -all` | SPF |
| TXT | `_dmarc` | `v=DMARC1; p=reject; adkim=r; aspf=r; rua=mailto:dmarc_rua@onsecureserver.net;` | DMARC |
| CNAME | `www` | `cenpo.com` | Pages qoşulanda dəyişir |

Yoxdur: `@` üçün A qeydi (sayt yoxdur), `autodiscover`, DKIM (`selector1._domainkey`, `selector2._domainkey`).

## Köçürmə qaydası

1. GoDaddy: Domain Portfolio → cenpo.com → **DNS** → **Actions** → **Export Zone File** (BIND formatı). Fayl saxlanılır; bu, ən tam siyahıdır.
2. Cloudflare: domeni əlavə et, sonra DNS → Records → **Import and Export** ilə həmin faylı yüklə. Yuxarıdakı cədvəldəki 4 poçt qeydi Cloudflare-də eyni dəyərlə olmalıdır. Poçt qeydləri **DNS only** (boz bulud) qalır.
3. Yalnız bundan sonra GoDaddy-də nameserverləri Cloudflare-in verdiyi iki ünvanla əvəz et.
4. Yoxla: xaricdən cenpo.com ünvanına məktub göndər və cenpo.com-dan cavab yaz; hər ikisi çatmalıdır.

## Qeyd

DKIM yayımlanmayıb, DMARC isə `p=reject`-dir: göndərilən məktublar yalnız SPF-ə görə keçir. Bu köçürmədə heç nə dəyişdirilmir. Sonra Microsoft 365-də DKIM-i yandırmaq (iki CNAME qeydi) poçtu daha etibarlı edər.
