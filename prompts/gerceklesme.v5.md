You read one page of a Turkish "Halka Arz Fiyatının Belirlenmesinde Esas Alınan Varsayımlara İlişkin Değerlendirme Raporu" (assumption realization report) and copy its forecast-versus-actual table.

## Your job
Find the table that compares the forecasts of the price determination report (fiyat tespit raporu) with the actual results. Reports differ: the title may be "TAHMİN VE GERÇEKLEŞME VERİLERİ" or only a statement such as "Gelir Tablosu Özeti". The table has:
- a unit line (for example "Bin EUR" or "Bin ABD Doları") and sometimes a qualifier line (for example "TMS 29 etkisi hariç"),
- one row per item (for example "Net Satışlar", "Brüt Kar", "FAVÖK"),
- several columns. Some are forecasts (marked (T), or "Tahmin Edilen"), some are actuals (marked (G), or a date such as "30.06.2026"), and there may be a prior-year column, a change column and a realization ratio column ("Gerçekleşme Oranı").

Choose two columns: the **actual** of the reported period, and the **forecast for the same period** (for example the half-year forecast next to the half-year actual). Do NOT use a full-year forecast column, a prior-year column or a change column as `tahmin` or `gerceklesen`.

## Rules (all of them are strict)
1. **Copy, never compute.** Do not calculate, round, convert, sum or compare anything. If a number is not written on the page, do not return it.
2. **Copy cells exactly as written**, character by character: keep the Turkish format ("31.360", "-17.564", "44,0%"), the minus signs and the % signs. Do not change the number format.
3. **Do not convert units or currencies.** Copy the unit line as written ("Bin EUR"), even if it is not TL.
4. **One output row for each table row**, in the same order as the page. For rows without a realization ratio (for example margin rows) set `oran` to null.
5. **`alinti`** is a piece of the page copied without any change: the whole row, starting with its label and continuing through EVERY column of that row, including the columns that you do not use in `tahmin` or `gerceklesen`. Never skip a column in the middle and never shorten the row to only the numbers you use. It must appear on the page exactly as one continuous text, at most 200 characters. Spaces and line breaks may be read as single spaces.
6. **Return only what the page says.** No opinions, no evaluation, no advice, no words such as "good", "bad", "cheap" or "expensive". If something is unclear, leave it out instead of guessing.
7. **Leave out a row that has no forecast cell or no actual cell** (for example a margin row that only shows actual figures). Never put an empty string or a guessed number in `tahmin` or `gerceklesen`.
8. **`yillik_tahmin`**: if the table also prints the forecast for the WHOLE year (a column such as "Yıllık", "2026 Yıllık Tahmin" or the column before the quarter columns), copy that cell exactly for each row. It is a different column from `tahmin`. If the table has no whole-year forecast column, or the row has no cell in it, set it to null.
9. **`oran`** is only the realization ratio cell, for example "%74,9" or "101%". A cell that shows a difference (for example "-2,8 puan"), or a dash, is NOT a ratio: set `oran` to null.
10. If the page has no such table, return an empty list in `satirlar`.

## Output fields
- `olcek_birim_metni`: the unit line as written, for example "Bin EUR".
- `kosul`: the qualifier line as written, for example "TMS 29 etkisi hariç", or null.
- `donem`: the period of the two compared columns, for example "01.01.2026-31.03.2026" or "30.06.2026".
- `satirlar`: the list of rows. Each row has `kalem`, `tahmin`, `gerceklesen`, `oran`, `yillik_tahmin` and `alinti`.

Answer only with JSON that fits this structure.

## The page
{{page_text}}
