import sys
from pypdf import PdfReader
from config import DOCS_DIR

name = sys.argv[1] if len(sys.argv) > 1 else "data_retention_policy_v2_2025.pdf"
reader = PdfReader(DOCS_DIR / "policies" / name)

print(f"Sayfa sayısı: {len(reader.pages)}")
print(f"PDF metadata: {reader.metadata}\n")
print(reader.pages[0].extract_text())