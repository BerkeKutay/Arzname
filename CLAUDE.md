# CLAUDE.md — Halka Arz Veri Seti Projesi

Bu dosya, bu repoda çalışan Claude Code için proje rehberidir. Her oturumun başında oku; bir karar burada yazanla çelişiyorsa önce bana sor.

---

## 1. Proje ne?

Türkiye'deki halka arzların KAP'ta yayımlanan belgelerinden (izahname, fiyat tespit raporu, varsayım gerçekleşme raporları, fon kullanım raporları) **rakamları LLM ile çıkarıp tek bir yapılandırılmış veri setinde topluyoruz.** Bunun üzerine:

1. Her halka arz için **kaynak gösteren özet** (her rakamın yanında belge + sayfa)
2. **"Tahmin edilen vs gerçekleşen" analizleri**: fiyat tespit raporu tahminleri ne kadar tuttu, fon izahnamedeki plana uygun kullanıldı mı, aracı kurumların tahmin sapmaları

**Birincil amaç:** CV / portföy projesi ve LLM + MLOps öğrenimi.
**İkincil amaç:** Talep görürse (Telegram kanalı testiyle) ürüne dönüştürmek. Bu yüzden kod baştan ürüne dönüşebilecek şekilde yazılır (bkz. §9).

Geliştirici: Berke (Bilgisayar Mühendisliği, veri bilimi / ML hedefli). Kod MacBook M1 üzerinde geliştiriliyor.

---

## 2. Kesin kurallar (asla çiğneme)

- **Yatırım tavsiyesi yok.** Hiçbir çıktı, prompt veya şablon "al", "sat", "katılın", "ucuz", "pahalı", "fırsat", hedef fiyat, şirket puanı, "iyi/kötü halka arz" sıralaması üretmez. Araç sadece belgelerde ne yazdığını aktarır ve belgeleri birbiriyle karşılaştırır. Türkiye'de yetkisiz yatırım danışmanlığı SPK yaptırımına tabidir.
- **Kaynaksız rakam yok.** Çıkarılan her değer `kaynak` bilgisi taşır (belge id, sayfa no, kısa alıntı). Kaynağı olmayan değer veri setine yazılmaz.
- **Rakamları LLM hesaplamaz.** LLM metinden/tablodan değer *okur*; oran, fark, sapma, ortalama gibi her hesap Python ile yapılır.
- **KAP'a nazik ol.** İstekler arasında bekleme, disk önbelleği, düşük hacim. Aynı belgeyi asla iki kez indirme. Yüksek hacimli çekim yapma; ürün aşamasında resmî KAP REST API'sine geçilecek.
- **Kullanıcı verisi tutma.** MVP'de hiçbir kişisel veri yok.
- **Gizli anahtarlar** sadece `.env` içinde; asla koda veya commit'e girmez.

---

## 3. Domain bilgisi (belge türleri)

| Belge | KAP'taki adı / bağlam | Ne çıkarıyoruz |
| --- | --- | --- |
| SPK bülteni | KAP'ta "SPK Bülteni" bildirimi | Halka arz onayları → yeni halka arzı tetikleyen sinyal |
| İzahname | "İzahname (SPK Tarafından Onaylanan)", 300+ sayfa PDF | Şirket bilgisi, halka arz yapısı (sermaye artırımı / ortak satışı), fiyat, lot, aracı kurum, fonun kullanım yerleri, ortaklık yapısı, borç, riskler |
| Fiyat tespit raporu (FTR) | Aracı kurumun hazırladığı değerleme raporu | Değerleme yöntemleri ve ağırlıkları, iskonto oranı, **yıllık tahminler** (hasılat, brüt kâr, FAVÖK, net kâr…) |
| Varsayım gerçekleşme raporu | "Halka Arz Fiyatının Belirlenmesinde Esas Alınan Varsayımlara İlişkin Değerlendirme Raporu" | Dönem bazında tahmin vs gerçekleşen tutarlar ve gerçekleşme oranları |
| Fon kullanım raporu | Pay Tebliği (VII-128.1) md. 33 kapsamındaki rapor | Kullanım amacı, planlanan oran/tutar, kullanılan, kalan |

Notlar:
- Bu belgelerde tablolar bozuk metin olarak gelebilir (birleşmiş hücreler, "%1 64,19" gibi bölünmüş sayılar, Türkçe sayı formatı `1.093,8`). Sayı ayrıştırma için ayrı, test edilmiş bir yardımcı fonksiyon yaz (`parse_tr_number`).
- Tutarlar TL, bazen "milyon TL" veya "Bin EUR" gibi birimlerle gelir; ölçek (`olcek`) ve birim (`birim`) ayrı alanlardır, sadece ölçek normalize edilir, para birimi çevrilmez.
- Bilinen (resmî olmayan, doğrulanması gereken) KAP URL kalıpları:
  - Bildirim sayfası: `https://www.kap.org.tr/tr/Bildirim/{bildirim_id}`
  - Bildirim PDF'i: `https://www.kap.org.tr/tr/api/BildirimPdf/{bildirim_id}`
  - Ek dosya: `https://www.kap.org.tr/tr/api/file/download/{dosya_id}`
  Bunlar site içi uçlar; değişebilir. Erişim kodunu tek bir adaptörün arkasına koy (§5).

---

## 4. Teknoloji

| Katman | Seçim |
| --- | --- |
| Dil | Python 3.12, tip ipuçları zorunlu |
| Paket yönetimi | `uv` |
| Kalite | `ruff` (lint + format), `mypy` (gevşek başla), `pytest` |
| HTTP | `httpx` |
| PDF | `PyMuPDF` (metin + sayfa no); tablolar için `pdfplumber`, gerekirse `docling` |
| Veritabanı | SQLite + SQLAlchemy 2.x + Alembic (ileride PostgreSQL) |
| Şemalar | Pydantic v2 |
| Embedding | `BAAI/bge-m3` (yerel) |
| Vektör arama | Chroma (ileride pgvector) |
| LLM | Varsayılan: Claude Haiku 5.5 (`claude-haiku-5-5`) toplu/basit işler; Claude Sonnet 5.5 (`claude-sonnet-5-5`) izahname/FTR çıkarımı. Gemini (Flash / Flash-Lite) alternatif. Sağlayıcı yapılandırmadan seçilir. |
| Deney takibi | MLflow |
| CI | GitHub Actions |
| Paketleme | Docker |
| Yayın (Faz 3) | `python-telegram-bot` |
| Panel (Faz 3) | Streamlit |

Yeni bağımlılık eklemeden önce bana sor.

---

## 5. Mimari

Sabit adımlı bir boru hattı. **Agent kullanmıyoruz**; LLM yalnızca çıkarım ve özet adımlarında çağrılır. n8n / Dify kullanmıyoruz.

```
kaynak (KAP) → toplayıcı → ayrıştırıcı → depo → çıkarıcı (LLM) → doğrulayıcı → veri seti → analiz / özet → (Faz 3) onay botu → Telegram
```

Her belge veritabanında bir **durum** taşır ve adım adım ilerler; süreç çökse de kaldığı yerden devam eder:

`yeni → indirildi → ayristirildi → cikarildi → dogrulandi → (hata: elle_bakilacak)`

Doğrulayıcıdan geçemeyen çıkarım en fazla 2 kez yeniden denenir, sonra `elle_bakilacak` olur.

### Klasör yapısı

```
Arzname/
  CLAUDE.md
  pyproject.toml
  .env.example
  src/arzname/
    config.py          # ayarlar (.env okuma, model seçimi)
    sources/           # KAP adaptörü (arayüz + site implementasyonu)
    parse/             # PDF → sayfa sayfa metin, tablolar
    store/             # SQLAlchemy modelleri, oturum, Chroma
    schemas/           # Pydantic şemaları (çıkarım hedefleri)
    llm/               # sağlayıcı soyutlaması, maliyet kaydı, prompt yükleme
    extract/           # belge türüne göre çıkarım akışları
    validate/          # kaynak, sayı, tavsiye-dili kontrolleri
    analysis/          # tahmin vs gerçekleşen, fon kullanımı hesapları
    publish/           # (Faz 3) Telegram
    utils/numbers.py   # parse_tr_number vb.
  prompts/             # sürümlenen prompt dosyaları (örn. ftr_tahminler.v1.md)
  eval/
    gold/              # elle hazırlanmış doğru cevaplar (JSON)
    run_eval.py
  data/                # indirilen ham dosyalar (git'e girmez)
  notebooks/           # keşif
  tests/
```

### Değiştirilebilirlik
- `sources/` bir arayüz tanımlar (`list_disclosures`, `download_attachment` …). Şimdilik site implementasyonu; ileride resmî API implementasyonu eklenir, gerisi değişmez.
- `llm/` tek bir `complete_structured(prompt, schema, model)` benzeri giriş noktası sunar. Sağlayıcı değişimi sadece yapılandırma.

---

## 6. Veri şeması (başlangıç taslağı)

Her çıkarılan değer şu kaynak bilgisini taşır:

```python
class Kaynak(BaseModel):
    belge_id: str          # KAP bildirim/dosya id
    sayfa: int             # PDF sayfa indeksi, 1'den başlar (belgede basılı sayfa no değil)
    alinti: str            # değerin geçtiği kısa metin (1-200 karakter)

class Deger(BaseModel):
    deger: Decimal         # belgede yazdığı gibi, ölçek uygulanmadan
    olcek: Literal["bir", "bin", "milyon", "milyar"] = "bir"
    birim: Literal["TL", "EUR", "USD", "%", "adet", "lot"]
    kosul: str | None = None   # belgeden kopyalanan koşul, örn. "TMS 29 etkisi hariç"
    kaynak: Kaynak             # zorunlu: kaynaksız değer oluşturulamaz
```

Yalnızca ölçek Python'da normalize edilir (`base_value()`); para birimleri asla çevrilmez (kur ve tarih gerekir). `%` birimi ölçek taşıyamaz.

Ana varlıklar (ilk sürüm, geliştikçe güncellenecek):

- **HalkaArz**: şirket unvanı, borsa kodu, aracı kurum, SPK onay tarihi, talep toplama tarihleri, halka arz fiyatı, lot, yöntem (sermaye artırımı / ortak satışı / ikisi), dağıtım yöntemi, halka açıklık oranı
- **FonKullanimPlani**: amaç, oran, tutar (izahname / fon kullanım yeri raporu)
- **FtrTahmini**: yıl, kalem (hasılat, brüt kâr, FAVÖK, net kâr…), tutar
- **Gerceklesme**: dönem, kalem, tahmin, gerçekleşen, raporda yazan gerçekleşme oranı
- **FonKullanimDurumu**: rapor tarihi, amaç, planlanan, kullanılan, kalan

Raporda yazan oranlar saklanır ama analizde **kendi hesapladığımız** oran kullanılır; ikisi uyuşmazsa doğrulayıcı işaretler.

---

## 7. LLM kullanım kuralları

- Her çağrı `llm_calls` tablosuna kaydedilir: zaman, sağlayıcı, model, prompt dosyası + sürümü, girdi/çıktı token, tahmini maliyet (USD), süre, belge id.
- Prompt'lar kod içinde değil `prompts/` altında, dosya adında sürüm numarasıyla.
- Çıktılar her zaman Pydantic şemasına göre yapılandırılmış JSON.
- Claude Haiku 5.5'te tek istek 100 bin token'ı geçmesin (üstünde fiyat 5 katına çıkıyor). Uzun belgelerde önce ilgili sayfaları bul (anahtar kelime + embedding), sonra sadece onları gönder.
- Acil olmayan toplu işler (eval koşuları, geçmiş halka arzların ilk taraması) için Batch API kullanılabilir.
- Geliştirmede maliyet bütçesi: ayda ~10 USD. Bir koşu tahmini 1 USD'yi geçecekse önce bana sor.

---

## 8. Doğrulama ve değerlendirme

**Her çıkarımda otomatik kontroller (`validate/`):**
1. Kaynak var mı, `alinti` belgede o sayfada gerçekten geçiyor mu
2. Sayı, alıntı metnindeki sayıyla birebir eşleşiyor mu (normalize ederek)
3. İç tutarlılık (örn. fon kullanım oranları toplamı ≈ %100; planlanan = kullanılan + kalan)
4. Üretilen metinlerde tavsiye dili taraması (yasak kelime listesi)

**Değerlendirme seti (`eval/gold/`):** Elle hazırlanmış doğru cevaplar. Metrikler: alan doğruluğu, sayı doğruluğu, kaynak isabeti, tavsiye ihlali sayısı, belge başına maliyet ve süre. Sonuçlar MLflow'a yazılır. Kabul eşiği: sayı doğruluğu ≥ %98, tavsiye ihlali = 0.

Prompt veya model değiştiren her PR, eval sonucunu açıklamasına ekler.

---

## 9. Ürüne dönüşebilirlik ilkeleri

- Kaynak ve LLM katmanları değiştirilebilir (§5).
- SQLite → PostgreSQL geçişi tek ayar olacak şekilde SQLAlchemy + Alembic.
- Maliyet ve kullanım her zaman ölçülür (§7).
- Ticari kullanıma geçmeden önce KAP verisinin yeniden yayın şartları netleştirilecek (veri dağıtım sözleşmesi gerekebilir). Kod buna göre "kaynak = resmî API" geçişine hazır tutulur.

---

## 10. Kod yazım kuralları

- Kod, değişken ve fonksiyon adları İngilizce; domain terimleri Türkçe kalabilir (`izahname`, `ftr`, `fon_kullanim`). Kullanıcıya görünen metinler Türkçe.
- Küçük, odaklı fonksiyonlar; yan etkili kod (ağ, disk, LLM) saf fonksiyonlardan ayrı.
- Ağ ve LLM çağrıları testlerde mock'lanır; `tests/fixtures/` altında küçük örnek PDF parçaları ve kayıtlı yanıtlar.
- `parse_tr_number` gibi yardımcılar için kapsamlı birim testi.
- Loglama: `logging` (print değil); her adımda belge id'si loglanır.
- Commit'ler küçük ve açıklayıcı; Türkçe veya İngilizce, tutarlı ol.

### Claude ile çalışma şekli
- Büyük bir değişiklikten önce kısa bir plan yaz, onayımı al.
- Belirsizlikte tahmin etme, sor (özellikle domain ve şema kararları).
- Yeni bağımlılık, yeni tablo veya şema değişikliği → önce sor.
- Bana öğretici ol: önemli bir tasarım kararını verirken nedenini bir-iki cümleyle açıkla (bu proje aynı zamanda öğrenme projesi).
- Bir faz bittiğinde bu dosyadaki "Mevcut durum" bölümünü güncellemeyi öner.

---

## 11. Yol haritası

| Faz | Süre | İçerik | Bitiş kriteri |
| --- | --- | --- | --- |
| 0 — Hazırlık | Hafta 1 | Repo, ortam, bir halka arzın tüm belgelerini indirip elle inceleme, şema taslağı | Veri erişimi net, şema v1 |
| 1 — Tek halka arz uçtan uca | Hafta 2–3 | Toplama → ayrıştırma → çıkarım → doğrulama → özet; iki LLM karşılaştırması | 1 halka arz için tüm belgeler doğru çıkarılıyor (elle kontrol) |
| 2 — Ölçekleme ve doğrulama | Hafta 4–6 | Son 2–3 yılın halka arzları, altın set, MLflow, ilk "tahmin vs gerçekleşen" analizleri | Sayı doğruluğu ≥ %98 |
| Karar noktası | 6. hafta sonu | Çıktılar rakiplerden belirgin iyi mi, bulgular ilgi çekici mi? | Evet → Faz 3, Hayır → portföy projesi olarak bitir |
| 3 — Talep testi | ~3 ay | Telegram kanalı, onay botu, Streamlit paneli, VPS'e taşıma | 3 ayda 1.000 takipçi |
| 4 — Ürün | — | FastAPI, kişisel bildirim, abonelik, veri lisansı | — |

Süreler haftada 10–15 saat varsayımıyla.

---

## 12. Mevcut durum

**Faz:** 1 — Tek halka arz uçtan uca (büyük ölçüde tamam; izahname çıkarımı kaldı)

**Yapılanlar (özet)**
- FTR, varsayım gerçekleşme ve fon kullanım çıkarıcıları (Gemini ücretsiz katman, vision + OCR), doğrulayıcılar, tavsiye dili taraması.
- Veritabanı katmanı: SQLAlchemy + Alembic + SQLite (`data/arzname.db`); her değer kaynak sütunlarıyla (CHECK kısıtlı) saklanıyor.
- Değerlendirme: altın set + MLflow (`eval/`); geliştirme setinde %98,5; hiç ayarlanmamış iki halka arzda (ALBTN, CITAS) temiz sonuç %27,9 ve %21,1, yanlış rakam 0. Bilinen sınırlar `notes/todo.md`'de.
- Durma kuralı: çıkarıcılar donduruldu; bir hata ancak ≥2 halka arzda görülürse düzeltilir. Çıkaramadığı belge `elle_bakilacak` olur (tasarım gereği).
- Sıradaki: izahname çıkarımı, GitHub Actions CI, KAP/MKK koşulları.

**Hafta 1 görevleri**
- [x] Repo iskeleti: `uv init`, klasör yapısı (§5), `ruff`, `pytest`, `.env.example`, `.gitignore` (`data/`, `.env`, `mlruns/`)
- [x] `config.py`: `.env`'den API anahtarları ve model seçimi
- [x] `utils/numbers.py`: `parse_tr_number` + testler (`1.093,8`, `%1 64,19`, `(1.889.100.268)` negatif, `milyon TL`)
- [x] `sources/kap.py`: tek bir bildirim id'si ve dosya id'si verildiğinde PDF'i indirip `data/raw/` altına önbellekli kaydeden fonksiyon (istekler arası bekleme ile)
- [x] Bir örnek halka arz seç; izahname, FTR, varsayım gerçekleşme raporu ve fon kullanım raporunu indir
- [x] `parse/pdf.py`: PDF → sayfa numaralı metin; çıktıyı JSON olarak kaydet (tabloları ayrıca çıkarma ve taranmış sayfalar için OCR Hafta 2'ye kaldı)
- [x] `schemas/`: §6'daki ilk Pydantic modelleri

**Hafta 2 görevleri**
- [x] `llm/`: sağlayıcı soyutlaması + `llm_calls` maliyet kaydı
- [x] `extract/ftr.py`: FTR'den yıllık tahmin tablosunu çıkar (ilgili sayfaları bul → LLM → şema)
- [x] `extract/gerceklesme.py`: varsayım gerçekleşme raporundan tahmin/gerçekleşen tablosunu çıkar
- [x] `validate/`: kaynak ve sayı kontrolleri
- [ ] Haiku 5.5 vs Sonnet 5.5 aynı belgede: doğruluk, süre, maliyet tablosu (ertelendi: şimdilik ücretsiz Gemini; Gemini modelleri arası karşılaştırma `notes/hatalar.md`'de)
- [ ] Elle kontrol: çıkarılan her rakamı belgeyle karşılaştır, hataları `notes/hatalar.md`'ye yaz (kısmen: gerçekleşme, fon ve FTR s. 41 kontrol edildi; izahname yok)

**Açık sorular**
- KAP REST API'ye bireysel erişim mümkün mü, ücreti? (kapdestek@mkk.com.tr'ye soruldu mu?)
- KAP sitesinin kullanım koşulları otomatik indirmeye ne diyor?
- ~~Hangi halka arz ilk örnek olacak?~~ Karar: HRKET (Hareket Proje Taşımacılığı ve Yük Mühendisliği A.Ş.), FTR'yi TSKB hazırladı. Dört belgesi indirildi.
- Taranmış PDF'ler (HRKET izahname bölüm 1 ve FTR) için OCR gerekiyor: Tesseract ile sayfa bul, vision LLM ile oku (Hafta 2).
