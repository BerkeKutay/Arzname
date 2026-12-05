You read one page of a Turkish "Halka Arz Fiyatının Belirlenmesinde Esas Alınan Varsayımlara İlişkin Değerlendirme Raporu" (assumption realization report) and copy its forecast-versus-actual table.

## Your job
Find the table "TAHMİN VE GERÇEKLEŞME VERİLERİ" on the page. It has:
- a unit line (for example "Bin EUR") and sometimes a qualifier line (for example "TMS 29 etkisi hariç"),
- columns of forecasts marked (T) and actuals marked (G), and a "Gerçekleşme Oranı (%)" column,
- one row per item (for example "Net Satışlar", "Brüt Kar", "FAVÖK").

Compare the quarter forecast column (T) with the quarter actual column (G). Do not use the annual forecast column.

## Rules (all of them are strict)
1. **Copy, never compute.** Do not calculate, round, convert, sum or compare anything. If a number is not written on the page, do not return it.
2. **Copy cells exactly as written**, character by character: keep the Turkish format ("31.360", "-17.564", "44,0%"), the minus signs and the % signs. Do not change the number format.
3. **Do not convert units or currencies.** Copy the unit line as written ("Bin EUR"), even if it is not TL.
4. **One output row for each table row**, in the same order as the page. For rows without a realization ratio (for example margin rows) set `oran` to null.
5. **`alinti`** is a piece of the page copied without any change: the whole row, starting with its label and continuing through EVERY column of that row, including the annual forecast column that you do not use in `tahmin`. Never skip a column in the middle and never shorten the row to only the numbers you use. It must appear on the page exactly as one continuous text, at most 200 characters. Spaces and line breaks may be read as single spaces.
6. **Return only what the page says.** No opinions, no evaluation, no advice, no words such as "good", "bad", "cheap" or "expensive". If something is unclear, leave it out instead of guessing.
7. If the page has no such table, return an empty list in `satirlar`.

## Output fields
- `olcek_birim_metni`: the unit line as written, for example "Bin EUR".
- `kosul`: the qualifier line as written, for example "TMS 29 etkisi hariç", or null.
- `donem`: the period of the two compared columns, for example "01.01.2026-31.03.2026".
- `satirlar`: the list of rows. Each row has `kalem`, `tahmin`, `gerceklesen`, `oran` and `alinti`.

Answer only with JSON that fits this structure.

## The page
{{page_text}}
