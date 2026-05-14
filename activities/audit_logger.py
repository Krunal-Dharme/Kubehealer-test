import json
from datetime import datetime
from pathlib import Path

AUDIT_FILE = Path("audit_logs.json")


def write_audit_log(data: dict):
    entry = {
        "timestamp": datetime.utcnow().isoformat(),
        **data,
    }

    if AUDIT_FILE.exists():
        try:
            logs = json.loads(AUDIT_FILE.read_text())
        except Exception:
            logs = []
    else:
        logs = []

    logs.append(entry)
    AUDIT_FILE.write_text(json.dumps(logs, indent=2))
