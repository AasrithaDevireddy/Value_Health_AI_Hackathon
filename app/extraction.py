"""Best-effort receipt extraction for text PDFs, scanned PDFs and images."""
import io, re, os
from datetime import datetime
from pathlib import Path

MAX_BYTES = 10 * 1024 * 1024
ALLOWED = {'.pdf', '.png', '.jpg', '.jpeg', '.webp', '.txt'}

def _normalise_date(value):
    for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y'):
        try: return datetime.strptime(value, fmt).date().isoformat()
        except ValueError: pass
    return None

def extract_from_text(text: str) -> dict:
    text = (text or '').replace('\x00', '')[:50000]
    patterns = {
        'amount': r'(?:grand\s+total|total\s+amount|amount\s+due|net\s+amount|total|tola|ola)\s*[:=\-]?\s*(?:INR|Rs\.?|₹)?\s*([0-9][0-9,]*(?:\.\d{1,2})?)',
        'expense_date': r'\b(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4}|\d{2}\.\d{2}\.\d{4})\b',
        'gst_number': r'\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z])\b',
        'bill_number': r'^\s*(?:invoice|bill|receipt)\s*(?:no\.?|ne|number|#)?\s*[:#=\-]?\s*([A-Z0-9][A-Z0-9/\-]{2,})',
    }
    out = {'raw_text': text, 'vendor': None, 'amount': None, 'expense_date': None,
           'gst_number': None, 'bill_number': None, 'category': None,
           'expense_time': None, 'airport_trip': False, 'prior_approval': False,
           'unclear_total': False, 'extraction_warnings': []}
    for key, pattern in patterns.items():
        m = re.search(pattern, text, re.I | re.M)
        if not m: continue
        value = m.group(1).strip()
        if key == 'amount':
            try: out[key] = float(value.replace(',', ''))
            except ValueError: out['extraction_warnings'].append('Amount could not be parsed.')
        elif key == 'expense_date': out[key] = _normalise_date(value)
        else:
            cleaned=value.upper()
            if key=='bill_number' and cleaned in {'NOT','NOTA','NONE','MISSING','N/A','NA'}: continue
            out[key] = cleaned
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    ignored = ('synthetic demo receipt', 'invoice no', 'bill no', 'date:', 'category:', 'total:', 'gstin:')
    for line in lines:
        if not line.lower().startswith(ignored) and len(line) >= 2:
            out['vendor'] = line[:120]; break
    low = text.lower()
    for term, cat in [('meal','MEAL'),('restaurant','MEAL'),('cafe','MEAL'),('food','MEAL'),('cab','CAB'),('taxi','CAB'),('uber','CAB'),('hotel','HOTEL'),('residency','HOTEL'),('rail','TRAIN'),('train','TRAIN')]:
        if term in low: out['category'] = cat; break
    tm = re.search(r'\b(?:time|txn\s*time)\s*[:=]?\s*(\d{1,2}:\d{2})\b', text, re.I)
    if tm: out['expense_time'] = tm.group(1).zfill(5)
    out['airport_trip'] = bool(re.search(r'airport\s*(?:transfer|pickup|drop)', low))
    out['prior_approval'] = bool(re.search(r'prior\s+approval|approval\s+ref', low))
    out['unclear_total'] = out['amount'] is None
    if not out['vendor']: out['extraction_warnings'].append('Vendor not detected; enter it manually.')
    if not out['bill_number']: out['extraction_warnings'].append('Invoice number not detected; enter it manually.')
    if out['amount'] is None: out['extraction_warnings'].append('Total not detected; enter it manually.')
    if not out['expense_date']: out['extraction_warnings'].append('Date not detected; enter it manually.')
    return out

def _ocr_image(image):
    try:
        import pytesseract
        from PIL import ImageOps, ImageEnhance
        image = ImageOps.grayscale(image)
        image = ImageEnhance.Contrast(image).enhance(1.8)
        cmd = os.getenv('TESSERACT_CMD')
        if cmd: pytesseract.pytesseract.tesseract_cmd = cmd
        return pytesseract.image_to_string(image, config='--psm 6')
    except Exception as exc:
        raise ValueError('Image OCR could not start. Install Tesseract OCR and pytesseract; see docs/runbook.md. Details: ' + str(exc))

def extract_file(filename: str, content: bytes) -> dict:
    suffix = Path(filename or '').suffix.lower()
    if suffix not in ALLOWED: raise ValueError('Unsupported file type. Upload PDF, PNG, JPG, WEBP or TXT.')
    if not content: raise ValueError('The uploaded file is empty.')
    if len(content) > MAX_BYTES: raise ValueError('File exceeds 10 MB limit.')
    text = ''
    if suffix == '.pdf':
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(content), strict=False)
            if len(reader.pages) > 20: raise ValueError('PDF exceeds 20 pages.')
            text = '\n'.join(page.extract_text() or '' for page in reader.pages)
        except ValueError: raise
        except Exception as exc: raise ValueError('Could not read this PDF. It may be encrypted or damaged: ' + str(exc))
        if len(text.strip()) < 25:
            # Scanned PDF fallback: render pages and OCR them.
            try:
                import fitz
                from PIL import Image
                doc = fitz.open(stream=content, filetype='pdf')
                if doc.page_count > 20: raise ValueError('PDF exceeds 20 pages.')
                chunks=[]
                for page in doc:
                    pix=page.get_pixmap(matrix=fitz.Matrix(2,2), alpha=False)
                    im=Image.frombytes('RGB',[pix.width,pix.height],pix.samples)
                    chunks.append(_ocr_image(im))
                text='\n'.join(chunks)
            except ImportError:
                raise ValueError('This PDF appears to be scanned. Install PyMuPDF and Tesseract OCR to read scanned PDFs.')
    elif suffix in ('.png','.jpg','.jpeg','.webp'):
        try:
            from PIL import Image, UnidentifiedImageError
            im=Image.open(io.BytesIO(content)); im.verify(); im=Image.open(io.BytesIO(content))
            if im.width*im.height > 25_000_000: raise ValueError('Image dimensions exceed 25 megapixels.')
            text=_ocr_image(im)
        except ValueError: raise
        except Exception as exc: raise ValueError('Image could not be decoded: '+str(exc))
    else:
        try: text=content.decode('utf-8-sig')
        except UnicodeDecodeError: raise ValueError('TXT receipt must be UTF-8 encoded.')
    if not text.strip(): raise ValueError('No readable text found. Try a sharper image or enter the fields manually.')
    result=extract_from_text(text)
    result['source_filename']=Path(filename).name
    result['extraction_method']='text_pdf' if suffix=='.pdf' and len(text.strip())>=25 else ('ocr' if suffix in ('.png','.jpg','.jpeg','.webp') or suffix=='.pdf' else 'text')
    return result
