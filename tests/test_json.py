import re
import json

raw_text = """
```json
{"occurring_step_index": 2, "summary": "Upset Forging (Flattening) is actively happening."}
```
"""

match = re.search(r"\{.*\}", raw_text.replace('\n', ' '), re.DOTALL)
if match:
    print("Match found:", match.group(0))
    try:
        print("Parsed:", json.loads(match.group(0)))
    except Exception as e:
        print("JSON Error:", e)
else:
    print("No match")
