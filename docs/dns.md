# cenpo.com DNS

Vəziyyət **04.12.2026**: domen GoDaddy-də qeydiyyatdadır, DNS Cloudflare-dədir. Nameserverlər `byron.ns.cloudflare.com` və `teresa.ns.cloudflare.com` (əvvəl `ns31/ns32.domaincontrol.com`). Zona **Active**. DNSSEC söndürülüb.

## Qeydlər

GoDaddy-dəki işlək qeydlər Cloudflare-ə eyni dəyərlə köçürülüb. Yalnız saytın iki qeydi dəyişib: `@` və `www` indi xəritəyə (Cloudflare Pages) gedir. Köhnə CENPO LLC saytı (Hetzner) bu ünvandan çıxarılıb. Qalan qeydlər **DNS only** (boz bulud), həmin xidmətlər əvvəlki kimi işləyir.

| Növ | Ad | Dəyər | Proxy | Nə üçün |
|---|---|---|---|---|
| CNAME | `@` | `cenpo.pages.dev` | Proxied | Xəritə (Pages custom domain). Kökdə CNAME flattening işləyir. Əvvəl: A `178.105.189.139` (köhnə sayt). |
| CNAME | `www` | `cenpo.pages.dev` | Proxied | Xəritə. Əvvəl: CNAME `cenpo.com`. |
| A | `drive` | `178.105.189.139` | DNS only | FileBrowser fayl serveri (Hetzner). Toxunulmur. |
| A | `mcp` | `178.105.189.139` | DNS only | Hetzner-dəki xidmət. Toxunulmur. Cloudflare-in avtomatik skanı bunu tapmamışdı, əl ilə əlavə olundu. |
| MX | `@` | `0 cenpo-com.mail.protection.outlook.com` | DNS only | Microsoft 365 poçtu |
| TXT | `@` | `NETORGFT19277820.onmicrosoft.com` | DNS only | Microsoft 365 domen təsdiqi |
| TXT | `@` | `v=spf1 include:secureserver.net -all` | DNS only | SPF |
| TXT | `_dmarc` | `v=DMARC1; p=reject; adkim=r; aspf=r; rua=mailto:dmarc_rua@onsecureserver.net;` | DNS only | DMARC |
| SRV | `_sip._tls` | `100 1 443 sipdir.online.lync.com` | DNS only | Microsoft 365 (Skype/Teams) |
| SRV | `_sipfederationtls._tcp` | `100 1 5061 sipfed.online.lync.com` | DNS only | Microsoft 365 (Skype/Teams) |

`@` və `www` qeydlərini əl ilə dəyişmək olmaz: onları Pages layihəsinin Custom domains bölməsi idarə edir. `drive` və `mcp` Cloudflare proxy-si ilə işlədilməməlidir: pulsuz planda yükləmə həddi 100 MB-dır və fayl serverini poza bilər.

## Yoxlama (04.12.2026)

- [x] Cloudflare zonası **Active**.
- [x] Pages custom domains: `cenpo.com` və `www.cenpo.com` Active, SSL Cloudflare-dən.
- [x] İctimai DNS (8.8.8.8): NS Cloudflare-in, MX dəyişməyib.
- [x] `https://cenpo.com` və `https://www.cenpo.com` xaricdən xəritəni açır.
- [x] `drive.cenpo.com` açılır (FileBrowser).
- [ ] cenpo.com poçtu: xaricdən test məktubu göndərilir və cavab gedir (MX, SPF, DMARC dəyişməyib).

Köhnə cavabı keşdə saxlayan şəbəkələrdə köhnə sayt bir müddət görünə bilər: adətən bir neçə saat, ən çox 48 saat.

## Qeyd

DKIM yayımlanmayıb, DMARC isə `p=reject`-dir: göndərilən məktublar yalnız SPF-ə görə keçir. Köçürmədə poçt ayarları dəyişdirilmədi. Sonra Microsoft 365-də DKIM-i yandırmaq (iki CNAME qeydi) poçtu daha etibarlı edər.
