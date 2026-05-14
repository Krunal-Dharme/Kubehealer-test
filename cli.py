import asyncio
import sys
import uuid

from dotenv import load_dotenv
from temporalio.client import Client
from temporalio.service import RPCError

load_dotenv()

from models import ConversationInput
from workflows.conversation_workflow import ConversationWorkflow


# Every CLI start gets a NEW workflow ID
WORKFLOW_ID = f"kubehealer-{uuid.uuid4().hex[:8]}"


BANNER = """
\033[1;96m  ╔═══════════════════════════════════════╗
  ║         KubeHealer AI Assistant        ║
  ╚═══════════════════════════════════════╝\033[0m
  \033[2mAI-powered Kubernetes debugging, orchestrated by Temporal.\033[0m
"""


async def get_or_start_workflow(client: Client, namespace: str):
    """
    Always start a fresh workflow.
    No reconnect to stale/completed workflow.
    """

    handle = await client.start_workflow(
        ConversationWorkflow.run,
        ConversationInput(
            namespace=namespace,
            session_id=WORKFLOW_ID,
        ),
        id=WORKFLOW_ID,
        task_queue="kubehealer",
    )

    return handle


async def main():
    client = await Client.connect("localhost:7233")
    namespace = sys.argv[1] if len(sys.argv) > 1 else "default"

    handle = await get_or_start_workflow(client, namespace)

    print(BANNER)
    print(
        f"  \033[2mSession: {WORKFLOW_ID} | Namespace: {namespace}\033[0m"
    )
    print(
        "  Talk to me about your cluster. Type 'exit' to quit.\n"
    )

    while True:
        try:
            user_input = input("\033[96myou>\033[0m ")
        except (EOFError, KeyboardInterrupt):
            print("\n  Goodbye!")
            break

        if not user_input.strip():
            continue

        if user_input.strip().lower() in ("exit", "quit", "bye"):
            try:
                await handle.execute_update(
                    ConversationWorkflow.send_message,
                    "exit"
                )
            except Exception:
                pass

            print("  Goodbye!")
            break

        print(
            "  \033[2m[thinking...]\033[0m",
            end="\r",
            flush=True
        )

        try:
            response = await handle.execute_update(
                ConversationWorkflow.send_message,
                user_input
            )

            print(f"\033[2K\n{response}\n")

        except RPCError as e:
            print(f"\033[2K  \033[91mError: {e}\033[0m\n")

        except Exception as e:
            print(f"\033[2K  \033[91mError: {e}\033[0m\n")


if __name__ == "__main__":
    asyncio.run(main())
