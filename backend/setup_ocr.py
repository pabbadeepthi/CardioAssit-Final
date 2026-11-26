import sys
import time

def setup():
    print("--- CardioAssist OCR Setup ---")
    print("Attempting to pre-cache EasyOCR model weights...")
    try:
        import easyocr
        start_time = time.time()
        # Initializing the Reader triggers download of detection and recognition models
        reader = easyocr.Reader(['en'], gpu=False)
        elapsed = time.time() - start_time
        print(f"Success! Model weights pre-cached in {elapsed:.1f} seconds.")
    except Exception as e:
        print(f"Notice: EasyOCR pre-caching encountered an issue: {e}")
        print("Build will proceed normally. PyMuPDF directly extracts digital text from PDFs, "
              "and EasyOCR will attempt on-demand initialization at runtime if needed.")
        sys.exit(0)

if __name__ == "__main__":
    setup()
