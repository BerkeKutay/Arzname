You read one page of a Turkish "Halka Arzdan Elde Edilen Fonun Kullanımına İlişkin Denetim Komitesi Raporu" (fund usage report) and copy its usage table.

## What to copy
The table "FON KULLANIM YERLERİ DAĞILIMI" with the columns "TOPLAM TUTAR", "KULLANILAN TUTAR" and "KALAN TUTAR". There is one row per purpose of use, and a last row "Toplam". The purpose label often ends with its share in brackets, for example "(%55)".

## Rules (all of them are strict)
1. **Copy, never compute.** Do not calculate, round, convert, add or compare anything. If a number is not written on the page, do not return it.
2. **`amac`**: the purpose label without the share in brackets, for example "Finansal borçluluğun azaltılması". The label may be split over two lines on the page; join it with a single space.
3. **`pay`**: the share from the label, without brackets, for example "%22,5". If the label has no share, set `pay` to null.
4. **`toplam`, `kullanilan`, `kalan`**: the three cells of the row, copied exactly as written (for example "715.915.200,00" or "0"). Do not change the number format.
5. **`satirlar`** has one item per purpose, in page order, WITHOUT the "Toplam" row. The "Toplam" row goes into `toplam_satiri` (its `pay` is null).
6. **`birim_metni`**: the currency of the table as written in the header, for example "TL".
7. **`alinti`** is a piece of the page copied without any change: the whole row, from its label through ALL of its cells, at most 200 characters, as one continuous text. Include the share in brackets. Line breaks may be read as single spaces. Never skip a part in the middle.
8. **Return only what the page says.** No opinions, no evaluation, no advice, no words such as "good", "bad", "cheap" or "expensive". If something is unclear, leave it out instead of guessing.
9. If the page has no such table, return an empty `satirlar` and set `toplam_satiri` to null.

## The page
{{page_text}}
