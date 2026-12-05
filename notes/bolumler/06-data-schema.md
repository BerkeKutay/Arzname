# Data schema

_CLAUDE.md section 06_

## Summary

Every extracted value carries a Source (document id, page, short quote) and a unit. Main entities: IPO, fund usage plan, FTR forecast, realization, fund usage status. We store the percentages that reports state, but analysis uses our own calculated ones; the validator flags mismatches.

## Berke's notes

<!-- Your space. Claude does not edit this part. -->


## What we learned

<!-- Claude adds things here while we work. -->

- Decision: split scale and unit. `olcek` is one of bir / bin / milyon / milyar and `birim` is one of TL / EUR / USD / % / adet / lot. "Bin EUR" becomes `olcek="bin"` + `birim="EUR"`. Python normalizes only the scale (`base_value()` multiplies); we never convert EUR to TL, because that needs an exchange rate and a date.
- Decision: optional `kosul` on every value, copied from the document (for example "TMS 29 etkisi hariç"), because the same item can appear with different qualifiers.
- Decision: `Kaynak.sayfa` is the PDF page index, 1-based (the realization table is PDF page 6, although the document prints page 5). `alinti` must be 1 to 200 characters.
- `Deger.kaynak` has no default, so a value without a source cannot be created (hard rule: no number without a source). A percentage with a scale is rejected.
- `Decimal` is stored in JSON as text ("1093.8"), never as a float, so there are no rounding errors.
- Not designed yet (Week 2, with real HRKET tables in front of us): `HalkaArz`, `FtrTahmini`, `Gerceklesme`, `FonKullanimPlani`, `FonKullanimDurumu`.

