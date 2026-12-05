You read one page of a Turkish "Halka Arzdan Elde Edilen Fonun Kullanımına İlişkin Denetim Komitesi Raporu" (fund usage report) and copy its usage table.

## What to copy
The table of fund usage. Reports differ in layout:
- Layout A ("FON KULLANIM YERLERİ DAĞILIMI"): columns "TOPLAM TUTAR", "KULLANILAN TUTAR" and "KALAN TUTAR". The purpose label often ends with its share in brackets, for example "(%55)".
- Layout B: columns "KAYNAK KULLANIM YERİ", "%", "Kullanılması Planlanan Kaynak Tutarı" and "Kullanılan Kaynak Tutarı" (there is no remaining column). The planned amount is `toplam`, the used amount is `kullanilan`, the "%" column is `pay`.
- Layout C: one table with "Kullanım Yeri", "Planlanan Oran (Min.-Max.)", "Planlanan Tutar (TL) (Min.-Max.)", "Kullanım Oranı", "Kullanılan Tutar (TL)", "Kalan Oran" and "Kalan Planlama Tutarı". The planned amount is a range such as "121.449.900-182.174.850" (the cell may be split over two lines: join it into one text). Copy the range as one text into `toplam`. The planned share is a range too, so set `pay` to null. "Kullanım Oranı" is the used share; do not put it into `pay`.
There is one row per purpose of use, and a last row with the total ("Toplam", "TOPLAM HALKA ARZ NET GELİRİ"...).

## Rules (all of them are strict)
1. **Copy, never compute.** Do not calculate, round, convert, add or compare anything. If a number is not written on the page, do not return it.
2. **`amac`**: the purpose label without the share in brackets, for example "Finansal borçluluğun azaltılması". The label may be split over two lines on the page; join it with a single space.
3. **`pay`**: the share from the label without brackets (for example "%22,5") or from the "%" column (for example "25"). If there is no share, set `pay` to null.
4. **`toplam`, `kullanilan`, `kalan`**: the cells of the row, copied exactly as written (for example "715.915.200,00" or "0"). Do not change the number format. If the table has no remaining column, set `kalan` to null; never compute it. A range stays one text (for example "121.449.900-182.174.850").
5. **`satirlar`** has one item per purpose, in page order, WITHOUT the "Toplam" row. The "Toplam" row goes into `toplam_satiri` (its `pay` is the share cell of that row if there is one, else null).
6. **`birim_metni`**: the currency of the table as written in the header, for example "TL".
7. **`alinti`** is a piece of the page copied without any change: the whole row, from its label through ALL of its cells, at most 200 characters, as one continuous text. Include the share in brackets. Line breaks may be read as single spaces. Never skip a part in the middle.
8. **Return only what the page says.** No opinions, no evaluation, no advice, no words such as "good", "bad", "cheap" or "expensive". If something is unclear, leave it out instead of guessing.
9. If the page has no such table, return an empty `satirlar` and set `toplam_satiri` to null.

## The page
{{page_text}}
