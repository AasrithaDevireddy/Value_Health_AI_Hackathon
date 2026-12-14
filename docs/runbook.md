# Runbook

## Start
Use the README PowerShell commands. The dashboard is at `/`; API docs are at `/docs`.

## OCR setup (Windows)
Image and scanned-PDF OCR requires the Tesseract OCR engine in addition to Python packages. Install the Windows Tesseract binary, then set `TESSERACT_CMD` in your terminal to its executable path if it is not on PATH. Example: `$env:TESSERACT_CMD="C:\Program Files\Tesseract-OCR\tesseract.exe"`. Restart Uvicorn after changing it. Text-based PDFs do not need Tesseract.

## Upload troubleshooting
Use a clear, upright image; accepted formats are PDF, PNG, JPG, WEBP and TXT, max 10 MB and 20 PDF pages. A successful upload may still have missing fields: OCR is best-effort. The UI lists extracted fields and warnings. Verify vendor, invoice, date and total manually. Business purpose is not inferred from a receipt and must be entered by the reviewer.

## Reset local data
Stop Uvicorn, back up `runtime/expense_checker.db`, then remove it to create a clean local database on next start. Re-run data generation and load scripts as needed.
