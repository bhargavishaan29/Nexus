from datetime import datetime, timezone
import io
import json
import sys
from contextlib import redirect_stdout

from .investigator import investigate
from .router import select_domain
from .analytics import summarize_evidence
from .diagnosis import derive_diagnosis


def main():
    request = json.load(sys.stdin)

    question = request["question"].strip()
    domain = request.get("domain")

    if not question or len(question) > 2000:
        raise ValueError("Invalid investigation question")

    selected = select_domain(question, domain)

    buffer = io.StringIO()

    with redirect_stdout(buffer):
        result = investigate(
            question,
            domain=selected
        )

    if selected == "kubernetes":
        evidence = result["evidence"]
        diagnosis = result["diagnosis"]

    else:
        evidence = [
            summarize_evidence(item)
            for item in result
        ]
        diagnosis = derive_diagnosis(evidence)

    response = {
        "domain": selected,
        "question": question,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "diagnosis": diagnosis,
        "evidence": evidence,
        "report": buffer.getvalue()[-30000:],
    }

    print(json.dumps(response, default=str))


if __name__ == "__main__":
    main()
