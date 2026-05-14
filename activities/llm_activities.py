import json
import re

from temporalio import activity
from temporalio.exceptions import ApplicationError

from langchain_ollama import ChatOllama

from models import Diagnosis


SYSTEM_PROMPT = """
You are a Kubernetes SRE expert.

You receive pod diagnostic info and must identify:
1. root cause
2. severity
3. best safe fix

Respond ONLY with valid JSON.

Format:

{
  "pod_name": "pod-name",
  "root_cause": "brief cause",
  "severity": "low or medium or high",
  "action": "restart_pod OR fix_image OR patch_resources OR skip",
  "explanation": "simple explanation",
  "fix_details": {}
}

Rules:

- fix_image → include:
  {
    "image": "correct-image:tag"
  }

- patch_resources → include:
  {
    "memory": "128Mi"
  }

- restart_pod or skip:
  {}

Common patterns:

- latestt = typo → nginx:latest
- OOMKilled → increase memory
- ConfigMap missing → skip
"""


VALID_ACTIONS = {
    "restart_pod",
    "fix_image",
    "patch_resources",
    "skip",
}


def parse_json_response(text: str):
    """
    Clean model response and parse JSON safely
    """

    cleaned = re.sub(r"```json", "", text)
    cleaned = re.sub(r"```", "", cleaned)
    cleaned = cleaned.strip()

    return json.loads(cleaned)


@activity.defn
async def diagnose_pod(pod_details: str) -> Diagnosis:
    """
    Use local Ollama model instead of Anthropic
    """

    activity.logger.info("Diagnosing pod using local Ollama model")

    try:
        llm = ChatOllama(
            model="qwen2.5-coder:7b",
            temperature=0
        )

        prompt = f"""
{SYSTEM_PROMPT}

Pod Details:

{pod_details}
"""

        response = llm.invoke(prompt)

        if not response.content:
            raise ApplicationError(
                "Ollama returned empty response"
            )

        raw_text = response.content

        data = parse_json_response(raw_text)

        action = data.get("action", "skip")

        if action not in VALID_ACTIONS:
            activity.logger.warning(
                f"Invalid action from model: {action}"
            )
            action = "skip"

        diagnosis = Diagnosis(
            pod_name=data["pod_name"],
            root_cause=data["root_cause"],
            severity=data["severity"],
            action=action,
            explanation=data["explanation"],
            fix_details=data.get("fix_details", {}),
        )

        activity.logger.info(
            f"Diagnosis: {diagnosis.pod_name} -> {diagnosis.action}"
        )

        return diagnosis

    except Exception as e:
        raise ApplicationError(
            f"Ollama diagnosis failed: {str(e)}"
        )
