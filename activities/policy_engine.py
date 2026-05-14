PROTECTED_NAMESPACES = {
    "kube-system",
    "kube-public",
    "kube-node-lease",
}


def validate_namespace(namespace: str) -> tuple[bool, str]:
    if namespace in PROTECTED_NAMESPACES:
        return False, f"Namespace '{namespace}' is protected and cannot be auto-fixed"

    return True, "allowed"
