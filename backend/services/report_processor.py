import os
import re

_reader = None

def get_reader():
    """Lazily load EasyOCR reader so it doesn't block server startup."""
    global _reader
    if _reader is None:
        try:
            import easyocr
            _reader = easyocr.Reader(['en'], gpu=False)
        except Exception as e:
            print(f"Warning: EasyOCR could not be initialized: {e}")
            return None
    return _reader

def extract_values_from_text(text):
    """
    Uses regex heuristics to extract Blood Pressure, Cholesterol, Blood Sugar,
    and Heart Rate from raw clinical text.
    Returns a dictionary of extracted values.
    """
    if not text:
        return {}
        
    extracted = {}
    
    # 1. Blood Pressure: e.g. "BP: 120/80", "Blood Pressure (B.P.) 130/85 mmHg", "140 / 90", or separate "Systolic: 130 / Diastolic: 85"
    bp_match = re.search(r'(?:bp|blood\s*pressure|b\.p\.|nibp|sys\s*/\s*dia)(?:\s*\([^)]*\))?[\s:=]*(\d{2,3})\s*[/\\-]\s*(\d{2,3})', text, re.IGNORECASE)
    if not bp_match:
        # Check for separate Systolic and Diastolic entries
        sys_separate = re.search(r'(?:systolic(?:\s*bp)?|sys)[\s:=]*(\d{2,3})', text, re.IGNORECASE)
        dia_separate = re.search(r'(?:diastolic(?:\s*bp)?|dia)[\s:=]*(\d{2,3})', text, re.IGNORECASE)
        if sys_separate and dia_separate:
            sys_val = int(sys_separate.group(1))
            dia_val = int(dia_separate.group(1))
            if 70 <= sys_val <= 250 and 40 <= dia_val <= 150:
                extracted['bloodPressure'] = f"{sys_val}/{dia_val}"
                extracted['systolic'] = sys_val
                extracted['diastolic'] = dia_val
    if not bp_match and 'bloodPressure' not in extracted:
        # Fallback to search for common systolic/diastolic ranges e.g. 120/80
        bp_match = re.search(r'\b([89]\d|1\d{2}|2[0-4]\d)\s*[/]\s*([4-9]\d|1[01]\d)\b', text)
    
    if bp_match and 'bloodPressure' not in extracted:
        sys_val = int(bp_match.group(1))
        dia_val = int(bp_match.group(2))
        extracted['bloodPressure'] = f"{sys_val}/{dia_val}"
        extracted['systolic'] = sys_val
        extracted['diastolic'] = dia_val
        
    # 2. Cholesterol: e.g. "Total Cholesterol: 210 mg/dl", "Total Serum Cholesterol 228 mg/dL", "S. Cholesterol", "T. Chol"
    chol_match = re.search(r'(?:total\s*serum\s*cholesterol|total\s*cholesterol|serum\s*cholesterol|s\.\s*cholesterol|t\.\s*cholesterol|cholesterol(?:\s*-\s*total)?|chol)(?:\s*\([^)]*\))?[\s:=]*(\d{2,3})(?:\s*mg\s*/\s*dl)?', text, re.IGNORECASE)
    if chol_match:
        val = int(chol_match.group(1))
        extracted['cholesterolValue'] = val
        if val < 200:
            extracted['cholesterol'] = "Normal"
        elif 200 <= val <= 239:
            extracted['cholesterol'] = "Borderline"
        else:
            extracted['cholesterol'] = "High"
    else:
        # Check for descriptive terms
        desc_chol = re.search(r'(?:total\s*serum\s*cholesterol|total\s*cholesterol|serum\s*cholesterol|cholesterol|chol)(?:\s*\([^)]*\))?[\s:=]*(normal|borderline|high|elevated|desirable)', text, re.IGNORECASE)
        if desc_chol:
            c_text = desc_chol.group(1).lower()
            if c_text in ['normal', 'desirable']:
                extracted['cholesterol'] = "Normal"
            elif c_text in ['borderline']:
                extracted['cholesterol'] = "Borderline"
            else:
                extracted['cholesterol'] = "High"
            
    # 3. Blood Sugar / Glucose: e.g. "Fasting Blood Sugar (FBS) 112 mg/dL", "Blood Glucose: 95 mg/dl", "FBS: 105", "RBS", "PPBS"
    bs_match = re.search(r'(?:fasting\s*blood\s*sugar|random\s*blood\s*sugar|blood\s*sugar|fasting\s*blood\s*glucose|fasting\s*glucose|serum\s*glucose|s\.\s*glucose|blood\s*glucose|glucose|fbs|rbs|ppbs)(?:\s*\([^)]*\))?[\s:=]*(\d{2,3})(?:\s*mg\s*/\s*dl)?', text, re.IGNORECASE)
    if bs_match:
        val = int(bs_match.group(1))
        extracted['bloodSugarValue'] = val
        if val < 100:
            extracted['bloodSugar'] = "Normal"
        elif 100 <= val <= 125:
            extracted['bloodSugar'] = "Borderline"
        else:
            extracted['bloodSugar'] = "High"
    else:
        desc_bs = re.search(r'(?:fasting\s*blood\s*sugar|blood\s*sugar|glucose|fbs|rbs)(?:\s*\([^)]*\))?[\s:=]*(normal|borderline|high|elevated|impaired)', text, re.IGNORECASE)
        if desc_bs:
            b_text = desc_bs.group(1).lower()
            if b_text in ['normal']:
                extracted['bloodSugar'] = "Normal"
            elif b_text in ['borderline', 'impaired']:
                extracted['bloodSugar'] = "Borderline"
            else:
                extracted['bloodSugar'] = "High"

    # 4. Heart Rate / Pulse: e.g. "Resting Heart Rate (Pulse) 76 bpm", "Heart Rate: 80 bpm", "Pulse: 72 bpm", "PR: 75 bpm"
    hr_match = re.search(r'(?:resting\s*heart\s*rate|heart\s*rate|pulse(?:\s*rate)?|\bpr\b|\bhr\b)(?:\s*\([^)]*\))?[\s:=]*(\d{2,3})(?:\s*(?:bpm|/min))?', text, re.IGNORECASE)
    if hr_match:
        extracted['heartRate'] = int(hr_match.group(1))
        
    return extracted

def process_image(filepath):
    """Process a JPG/PNG file using EasyOCR."""
    reader = get_reader()
    if reader is None:
        print("EasyOCR reader not available. Skipping image OCR.")
        return ""
    try:
        results = reader.readtext(filepath)
        full_text = " ".join([text for (_, text, _) in results])
        return full_text
    except Exception as e:
        print(f"Error during EasyOCR processing of {filepath}: {e}")
        return ""

def process_pdf(filepath):
    """
    Process a PDF file using PyMuPDF (fitz) or fallback PDF extractors.
    If text is sparse (scanned document), renders pages to images for EasyOCR.
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        print("PyMuPDF (fitz) not installed. Trying pypdf...")
        try:
            from pypdf import PdfReader
            reader = PdfReader(filepath)
            return " ".join([p.extract_text() or "" for p in reader.pages])
        except Exception as e:
            print(f"Fallback PDF reader error: {e}")
            return ""

    try:
        doc = fitz.open(filepath)
        full_text = ""
        
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            text = page.get_text("text").strip()
            
            # If the page has very little text, it might be a scanned image
            if len(text) < 50:
                print(f"Page {page_num} of {filepath} has minimal text. Attempting OCR...")
                reader = get_reader()
                if reader:
                    try:
                        from PIL import Image
                        import numpy as np
                        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                        mode = "RGBA" if pix.alpha else "RGB"
                        img = Image.frombytes(mode, [pix.width, pix.height], pix.samples)
                        img_np = np.array(img.convert('RGB'))
                        results = reader.readtext(img_np)
                        page_text = " ".join([t for (_, t, _) in results])
                        full_text += page_text + " "
                    except Exception as err:
                        print(f"OCR page render error: {err}")
                        full_text += text + " "
                else:
                    full_text += text + " "
            else:
                full_text += text + " "
                
        return full_text
    except Exception as e:
        print(f"Error reading PDF {filepath}: {e}")
        return ""

def process_report_file(filepath, filename):
    """
    Main entry point. Takes a filepath, routes it to the correct processor,
    and returns the extracted clinical values.
    """
    ext = filename.lower().split('.')[-1]
    
    try:
        if ext == 'pdf':
            raw_text = process_pdf(filepath)
        elif ext in ['jpg', 'jpeg', 'png']:
            raw_text = process_image(filepath)
        else:
            print(f"Unsupported file extension: {ext}")
            return {}
            
        print(f"Extracted raw text ({len(raw_text)} chars): {raw_text[:120]}...")
        extracted = extract_values_from_text(raw_text)
        if raw_text.strip():
            extracted['rawSnippet'] = raw_text.strip()[:300]
        return extracted
        
    except Exception as e:
        print(f"Error processing report file {filename}: {e}")
        return {}
