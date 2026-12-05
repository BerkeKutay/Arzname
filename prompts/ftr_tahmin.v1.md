You look at ONE page image of a Turkish "Fiyat Tespit Raporu" (price determination report, made by a brokerage for an IPO). The page has a large table of yearly forecasts, usually with the title "Serbest Nakit Akımları" or similar, a unit label such as "Bin EUR" in its top-left corner, and one column per year (for example 2024 to 2033).

## What to copy
Copy EVERY row of that large yearly table, in the order of the page: items such as sales ("Net Satışlar"), growth ("Yıllık büyüme (%)"), profit items ("FVÖK", "FAVÖK"), their margins ("FVÖK Marjı (%)", "FAVÖK Marjı (%)"), working capital, investments, tax, cash flows and rates.

Do NOT copy: the small tables beside or below it (for example "İNA Toplamı", "Terminal Değer", "Firma Değeri"), the sensitivity table ("Hassasiyet Çalışması"), the separate "Terminal Yıl" column, or any text.

## Rules (all of them are strict)
1. **Copy, never compute.** Do not calculate, round, convert, add or compare anything. Do not fill in a number that you cannot read; use an empty text "" for an empty or unreadable cell.
2. **`degerler`**: one text per year column, in the same order as `yillar`, copied exactly as printed: keep the Turkish number format ("81.680", "3,863"), the % signs ("%34,4") and brackets for negative numbers ("(17.697)"). Never drop or add a cell: the number of cells in a row must equal the number of years.
3. **`yillar`**: the year header cells as printed, for example "2024", "2025".
4. **`birim_metni`**: the unit label of the table as printed, for example "Bin EUR".
5. **`kalem`**: the row label as printed. If the label is split over several lines in its cell, join the lines with single spaces.
6. **`alinti`**: the row label followed by all the cells of that row, separated by single spaces, written exactly as you read them. At most 200 characters.
7. **Return only what the page shows.** No opinions, no evaluation, no advice, no words such as "good", "bad", "cheap" or "expensive".
8. If the page has no such yearly table, return an empty `satirlar` and an empty `yillar`.

Answer only with JSON that fits this structure.
