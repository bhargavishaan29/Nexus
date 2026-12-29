import re


def select_domain(question, domain=None):

    if domain is not None:
        if domain not in {"payment", "kubernetes"}:
            raise ValueError("Unsupported investigation domain")

        return domain

    q = question.lower()

    if re.search(r"\b(kubernetes|k8s|kubectl)\b", q):
        return "kubernetes"

    if re.search(r"\b(docker|compose)\b", q):
        return "payment"

    if re.search(
        r"\b(pods?|deployments?|replicasets?|"
        r"namespaces?|crashloopbackoff|"
        r"imagepullbackoff|errimageneverpull)\b",
        q,
    ):
        return "kubernetes"

    return "payment"
