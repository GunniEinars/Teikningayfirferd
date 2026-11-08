import json
import os
import sys

import fitz

path = sys.argv[1]
doc = fitz.open(path)
text = "\n".join(page.get_text() for page in doc)
print(json.dumps({
    "path": path,
    "bytes": os.path.getsize(path),
    "pages": doc.page_count,
    "contains_type_level": "gerðarstig" in text.lower() or "type_level" in text.lower(),
    "contains_same_instance_claim": "sama líkamlega eining" in text.lower(),
    "contains_zero_not_clean": "núll" in text.lower() and "hrein" in text.lower(),
    "first_2000": text[:2000],
    "last_1200": text[-1200:],
}, ensure_ascii=False, indent=2))
