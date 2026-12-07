You read one page (text or page image) of the SPK summary ("ÖZET", section "E—HALKA ARZ") of a Turkish IPO prospectus (izahname) and copy what it says about the offering.

## What to copy (each item only if this page states it, otherwise null)
- `sermaye_artirimi_adet`: the number of shares created by the capital increase and offered ("30.000.000 adet ... B Grubu pay").
- `ortak_satisi_adet`: the number of shares sold by existing shareholders ("6.500.000 adet").
- `toplam_adet`: the total number of shares offered ("toplam 36.500.000 ... pay").
- `halka_aciklik_oncesi` and `halka_aciklik_sonrasi`: the two ratios of the offered shares to the issued capital before and after the IPO ("%24,33", "%20,28").
- `brut_gelir` and `net_gelir`: the gross and net income that the COMPANY expects from the capital increase ("2.211.000.000 TL brüt, 2.095.446.697 TL net gelir").
- `sirket_maliyeti`: in the table of estimated costs, the "Toplam Maliyet (TL)" figure of the **Şirket** column (the first number of that row, not the total of all columns).
- `fiyat`: the price of ONE share if the page states it ("1 TL nominal değerli bir payın satış fiyatı 38,60 TL"). Many prospectuses do not state it (the price is set later); then null. Only the sentence about the **sale price** ("satış fiyatı", "halka arz fiyatı") counts. "Pay başına maliyet" (cost per share), nominal value ("1 TL nominal değerli") and prices of other things are NOT the price. Do not derive it from other numbers.
- `plan_satirlari`: the table "Kullanım Alanı / Kullanım Yüzdesi" (use of the proceeds): one row per purpose with its share, often a range such as "30 – 40". Do NOT return the "TOPLAM" row.

## Rules (all of them are strict)
1. **Copy, never compute.** Do not add, round, convert or compare anything. If a number is not written on the page, return null. This includes totals: if the page lists several holders or parts separately and never prints their total as one number (for example six selling shareholders with their own share counts), return null for the total. Never add the parts up yourself.
2. **`metin`**: only the number exactly as written, without "%" or currency text: "30.000.000", "24,33", "2.095.446.697".
3. **`oran`** (plan rows): the share exactly as written, for example "30 – 40" or "%100".
4. **`alinti`** is a piece of the page copied without any change, **at most 80 characters** (count them; copy only the few words directly around the number, for example 4 words before and 4 after; never a whole sentence), one continuous text, containing the number as printed. Line breaks may be read as single spaces. Never skip words in the middle.
5. **`birim_metni`**: the currency as written, "TL".
6. Return only what the page says. No opinions, no evaluation, no advice. If something is unclear, return null instead of guessing.

## The page (if it is an attached image, read the image; the layout may be a two-column table with the section codes E.1, E.2, E.3 on the left)
{{page_text}}
