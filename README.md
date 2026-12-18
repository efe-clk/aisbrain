# aisbrain

Efe'nin kişisel AI beyni. İki parça:

1. **AvenoxBeyin** (değiştirilmeden): notlar, görevler ve arama. Resmi sürüm paketinden kurulur, her gece yeni sürüm varsa kendini günceller.
2. **Köprü** (bu depo): AvenoxBeyin'i MCP üzerinden dışarıdaki tüm AI'lara açar. Girişi GitHub hesabıyla korunur.

Adres: `https://aisbrain.romlab.dev/mcp`

## Konteynerler

| Servis | Görevi |
|---|---|
| `kapi` | [mcp-auth-proxy](https://github.com/sigbit/mcp-auth-proxy): GitHub ile giriş, yalnız `hexionis` geçer |
| `kopru` | MCP sunucusu + AvenoxBeyin kasası (`/kasa`) |
| `gitsync` | Kasada değişiklik varsa dakikada bir `hexionis/aisbrain-notes` deposuna gönderir |

Zamanlanmış görev (Coolify, `kopru` konteyneri, her gece 04:00): `python3 -m kopru.guncelle`

## MCP araçları

| Araç | Ne yapar |
|---|---|
| `ara` | Notlarda arar, kısa liste döner |
| `baglam` | Bir soru için karakter bütçesine sığan bağlam paketi |
| `oku` | Tek notu okur (içerik + sha256) |
| `yaz` | `notes/` veya `knowledge/` altına yeni not |
| `duzenle` | Notu sha256 kontrolüyle düzenler (çakışmada yazmaz) |
| `gorev` | `tasks/` altına görev açar |
| `ozet` | Son N günün özeti |
| `durum` | Sağlık ve sürüm bilgisi |

## Güncelleme nasıl çalışır

1. GitHub'daki son kararlı sürüm indirilir, SHA-256 doğrulanır.
2. `update --plan` çakışma veya güven onayı isterse güncelleme yapılmaz.
3. Kasa git ile kaydedilir, durum klasörünün yedeği alınır.
4. AvenoxBeyin'in kendi `update --package` komutu çalışır.
5. Sözleşme testi (`python3 -m kopru.sozlesme`) köprünün kullandığı komutları dener. Test geçmezse `rollback` ile eski sürüme dönülür.

Bir sürümde kalmak için ortam değişkeni: `AISBRAIN_AVENOX_SURUM=3.25.2`

## Ortam değişkenleri (Coolify)

| Ad | Açıklama |
|---|---|
| `GITHUB_CLIENT_ID` | GitHub OAuth uygulamasının kimliği |
| `GITHUB_CLIENT_SECRET` | GitHub OAuth uygulamasının gizli anahtarı (yalnız Coolify'da) |
| `GIT_SSH_KEY` | İsteğe bağlı. Boşsa `gitsync` kendi anahtarını üretir; açık anahtarı logda yazar |
| `AISBRAIN_AVENOX_SURUM` | Boşsa son sürüm; doluysa o sürümde kalır |

OAuth uygulaması: Homepage `https://aisbrain.romlab.dev`, callback `https://aisbrain.romlab.dev/.auth/github/callback`.

OAuth bilgileri girilmeden kapı kimseyi içeri almaz.

## Not yedeği için deploy key

`gitsync` ilk açılışta bir SSH anahtarı üretir ve açık anahtarı loga yazar. O satır, `aisbrain-notes` deposunun Settings > Deploy keys sayfasına "Allow write access" işaretli olarak eklenir. Özel anahtar konteynerden çıkmaz.

## Yedek ve dışa aktarma

- Notların tamamı düz Markdown, `aisbrain-notes` deposunda.
- Başka makineye taşımak: depoyu klonla, `python3 -I beyin.py doctor` ile kontrol et.
