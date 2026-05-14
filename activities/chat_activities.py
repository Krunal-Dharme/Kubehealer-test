from kubernetes import client, config
from temporalio import activity

from langchain_ollama import ChatOllama

from models import ClaudeRequest, ClaudeResponse


def _init_k8s():
    try:
        config.load_incluster_config()
    except config.ConfigException:
        try:
            config.load_kube_config()
        except config.ConfigException:
            raise RuntimeError(
                "No Kubernetes cluster found. Run setup first."
            )
    return client.CoreV1Api()


v1 = _init_k8s()


# =========================================================
# OLLAMA LLM
# =========================================================

llm = ChatOllama(
    model="gemma4:latest",
    temperature=0
)


@activity.defn
async def call_claude(request: ClaudeRequest) -> ClaudeResponse:
    """
    We keep function name same so workflow code doesn't break.
    But now it uses Ollama instead of Claude.
    """

    activity.logger.info("Calling Ollama (gemma4:latest)")

    latest_user_message = ""

    for msg in reversed(request.messages):
        if msg.get("role") == "user":
            content = msg.get("content", "")
            if isinstance(content, str):
                latest_user_message = content
                break

    if not latest_user_message:
        latest_user_message = "Help with Kubernetes troubleshooting"

    full_prompt = f"""
{request.system_prompt}

User request:
{latest_user_message}

Respond shortly and clearly.
"""

    response = llm.invoke(full_prompt)

    content_dicts = [
        {
            "type": "text",
            "text": response.content
        }
    ]

    return ClaudeResponse(
        stop_reason="end_turn",
        content=content_dicts
    )


# =========================================================
# K8S ACTIVITIES
# =========================================================

@activity.defn
async def list_pods_activity(namespace: str) -> str:
    pods = v1.list_namespaced_pod(namespace=namespace)

    lines = []
    for pod in pods.items:
        lines.append(
            f"{pod.metadata.name} | {pod.status.phase}"
        )

    return "\n".join(lines)


@activity.defn
async def get_pod_details_activity(pod_name: str, namespace: str) -> str:
    pod = v1.read_namespaced_pod(
        name=pod_name,
        namespace=namespace
    )

    return f"""
Pod: {pod.metadata.name}
Namespace: {namespace}
Status: {pod.status.phase}
Node: {pod.spec.node_name}
"""


@activity.defn
async def get_pod_logs_activity(
    pod_name: str,
    namespace: str,
    tail_lines: int
) -> str:
    try:
        logs = v1.read_namespaced_pod_log(
            name=pod_name,
            namespace=namespace,
            tail_lines=tail_lines
        )
        return logs
    except Exception as e:
        return str(e)


@activity.defn
async def get_pod_events_activity(
    pod_name: str,
    namespace: str
) -> str:
    try:
        events = v1.list_namespaced_event(namespace=namespace)

        matched = []
        for event in events.items:
            if event.involved_object.name == pod_name:
                matched.append(
                    f"{event.reason}: {event.message}"
                )

        return "\n".join(matched) if matched else "No events found"

    except Exception as e:
        return str(e)
