# Domain knowledge

_CLAUDE.md section 03_

## Summary

The document types we use: SPK bulletin, prospectus (izahname), price determination report (FTR), assumption realization report, fund usage report. Tables in these PDFs are messy and use Turkish number format (1.093,8), so we need a tested parse_tr_number helper. Amounts can be in TL or million TL; we store the unit separately and normalize to TL. KAP URL patterns are unofficial and can change, so they stay behind one adapter.

## Berke's notes

<!-- Your space. Claude does not edit this part. -->


## What we learned

<!-- Claude adds things here while we work. -->

