# Domain knowledge

_CLAUDE.md section 03_

## Summary

The document types we use: SPK bulletin, prospectus (izahname), price determination report (FTR), assumption realization report, fund usage report. Tables in these PDFs are messy and use Turkish number format (1.093,8), so we need a tested parse_tr_number helper. Amounts can be in TL or million TL; we store the unit separately and normalize to TL. KAP URL patterns are unofficial and can change, so they stay behind one adapter.

## Berke's notes

<!-- Your space. Claude does not edit this part. -->


## What we learned

<!-- Claude adds things here while we work. -->

- KAP has three URL kinds, all unofficial: `/tr/Bildirim/{id}` (HTML page), `/tr/api/BildirimPdf/{id}` (only the 2-page cover page, NOT the real documents), and `/tr/api/file/download/{objId}` (the real attachment).
- To find the real documents, read the notification HTML page: it embeds an escaped JSON list of attachments (`objId`, `fileName`, `fileExtension`) and an `attachmentCount`. We check the count so a layout change fails loudly.
- Attachments come wrapped in a Java-serialized byte array. The PDF starts a few bytes after the header (`%PDF` within the first 64 bytes), so `_unwrap_pdf` cuts the wrapper off.
- Some PDFs are scans without a text layer (HRKET prospectus part 1 and the FTR). Text PDFs: the realization report and the fund usage report. OCR plan: Tesseract finds the right pages, then a vision LLM reads only those pages.
- Real example of a "forecast vs actual" table (HRKET realization report, PDF page 6): header "TMS 29 etkisi hariç / Bin EUR"; columns forecast year, forecast quarter, actual quarter, realization ratio. So amounts can be in EUR, not only TL, and a table can carry a qualifier like "TMS 29 etkisi hariç".
- First example IPO: HRKET (Hareket Proje Taşımacılığı ve Yük Mühendisliği A.Ş.), FTR by TSKB. THY was rejected: its IPO was in 1990, before KAP existed.

