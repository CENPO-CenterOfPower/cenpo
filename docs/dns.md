# cenpo.com DNS

Vəziyyət **04.12.2026**: domen GoDaddy-də qeydiyyatdadır, DNS Cloudflare-ə köçürülür. Nameserverlər `byron.ns.cloudflare.com` və `teresa.ns.cloudflare.com` ilə əvəz olunub (əvvəl `ns31/ns32.domaincontrol.com`). DNSSEC söndürülüb.

## Qeydlər

GoDaddy-dəki 11 işlək qeydin hamısı Cloudflare-ə eyni dəyərlə köçürülüb, hamısı **DNS only** (boz bulud): heç bir xidmət dəyişmədən işləməyə davam edir.

| Növ | Ad | Dəyər | Nə üçün |
|---|---|---|---|
| A | `@` | `178.105.189.139` | Köhnə CENPO LLC saytı (Hetzner). Pages qoşulanda xəritə ilə əvəz olunur. |
| CNAME | `www` | `cenpo.com` | Pages qoşulanda `cenpo.pages.dev`-ə keçir. |
| A | `drive` | `178.105.189.139` | FileBrowser fayl serveri (Hetzner). Toxunulmur. |
| A | `mcp` | `178.105.189.139` | Hetzner-dəki xidmət. Toxunulmur. Cloudflare-in avtomatik skanı bunu tapmamışdı, əl ilə əlavə olundu. |
| MX | `@` | `0 cenpo-com.mail.protection.outlook.com` | Microsoft 365 poçtu |
| TXT | `@` | `NETORGFT19277820.onmicrosoft.com` | Microsoft 365 domen təsdiqi |
| TXT | `@` | `v=spf1 include:secureserver.net -all` | SPF |
| TXT | `_dmarc` | `v=DMARC1; p=reject; adkim=r; aspf=r; rua=mailto:dmarc_rua@onsecureserver.net;` | DMARC |
| SRV | `_sip._tls` | `100 1 443 sipdir.online.lync.com` | Microsoft 365 (Skype/Teams) |
| SRV | `_sipfederationtls._tcp` | `100 1 5061 sipfed.online.lync.com` | Microsoft 365 (Skype/Teams) |

`drive` və `mcp` Cloudflare proxy-si ilə işlədilməməlidir: pulsuz planda yükləmə həddi 100 MB-dır və fayl serverini poza bilər.

## Yoxlama

- Cloudflare zonası **Active** olur (adətən 1–2 saat, 24 saata qədər).
- cenpo.com-a xaricdən məktub göndərilir və cenpo.com-dan cavab gedir.
- `drive.cenpo.com` və `mcp.cenpo.com` əvvəlki kimi açılır.

## Qeyd

DKIM yayımlanmayıb, DMARC isə `p=reject`-dir: göndərilən məktublar yalnız SPF-ə görə keçir. Köçürmədə poçt ayarları dəyişdirilmədi. Sonra Microsoft 365-də DKIM-i yandırmaq (iki CNAME qeydi) poçtu daha etibarlı edər.
