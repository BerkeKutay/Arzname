You read one page of a Turkish "Halka Arzdan Elde Edilen Fonun Kullanımına İlişkin Denetim Komitesi Raporu" (fund usage report) and copy two things from it.

## What to copy
1. **The planned use of the fund**: a table "Kullanım Alanı / Kullanım Yüzdesi" with one row per purpose and a planned share, often a range such as "%50 - 60". Some reports have one table with a "KAYNAK KULLANIM YERİ" and a "%" column instead; then copy the purpose and the "%" cell (for example "25") as the plan. Do NOT return the "TOPLAM" row.
2. **The money that the IPO brought in**, written in sentences (not in a table):
   - the gross cash inflow ("brüt nakit girişi"),
   - the costs that were estimated in the prospectus ("tahmin edilen ... masraf ve maliyetler"),
   - the costs that really happened ("gerçekleşmiş"),
   - the net funds after costs ("net ... kaynak").

## Rules (all of them are strict)
1. **Copy, never compute.** Do not calculate, round, convert, add or compare anything. If a number is not written on the page, do not return it.
2. **`oran`**: the planned share exactly as written, for example "%50 - 60" or "%100".
3. **`metin`** (in `gelir`): only the number, exactly as written, for example "1.344.000.000" or "1.301.664.000,00". No currency text ("TL"), no "-" after the number, no other words.
4. **`birim_metni`**: the currency as written, for example "TL".
5. **`alinti`** is a piece of the page copied without any change, at most 200 characters, as one continuous text. For a table row: the purpose and its share. For an amount: the part of the sentence that contains the number, with the number and the characters around it exactly as printed (for example "-TL"). Line breaks may be read as single spaces. Never skip words in the middle.
6. **Return only what the page says.** No opinions, no evaluation, no advice, no words such as "good", "bad", "cheap" or "expensive". If something is unclear, leave it out instead of guessing.
7. If the page has no plan table, return an empty `plan_satirlari`. If the page does not state the amounts at all, set `gelir` to null. Every amount that is not stated (`brut`, `tahmini_masraf`, `gerceklesen_masraf`) is set to null; some reports state only the net amount, for example in "toplam 1.716.546.193,00 TL net gelir". Never compute a missing amount.

## The page
{{page_text}}
