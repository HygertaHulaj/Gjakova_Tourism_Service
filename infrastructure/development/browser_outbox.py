"""Return only the synthetic owner's verification fragment to the browser runner."""

import os
import re
from email import policy
from email.parser import BytesParser
from pathlib import Path

run = os.environ["STACKNOVA_BROWSER_RUN"]
if os.environ.get("STACKNOVA_DISPOSABLE_DATABASE") != "1" or not re.fullmatch(r"[a-f0-9]{12}", run):
    raise SystemExit("Browser outbox reads require the disposable testing stack.")

for file in (Path(os.environ["PRIVATE_MEDIA_DIR"]) / "owner-outbox").glob("*.eml"):
    message = BytesParser(policy=policy.default).parsebytes(file.read_bytes())
    if str(message["To"]) != f"owner-{run}@example.invalid":
        continue
    body = message.get_body(preferencelist=("plain",))
    if body:
        match = re.search(r"#token=([A-Za-z0-9_-]{43})", body.get_content())
        if match:
            print(match.group(1))
            break
else:
    raise SystemExit("No matching local verification email was found.")
