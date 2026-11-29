"""Ready-to-paste fix snippets. Nothing here is applied automatically."""
from typing import Dict

from .models import Finding
from .refs import parse_ref


def pin_snippet(image: str, good_digest: str) -> str:
    r = parse_ref(image)
    return (f"# Pin by digest so a moved tag cannot change what you run\n"
            f"image: {r.base}@{good_digest}\n"
            f"# Dockerfile:  FROM {r.base}@{good_digest}")


def kyverno_policy(image_pattern: str, key_pem: str = "<paste cosign.pub contents>") -> str:
    return f"""apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: require-signed-images
spec:
  validationFailureAction: Enforce
  webhookTimeoutSeconds: 30
  rules:
    - name: verify-image-signature
      match:
        any:
          - resources:
              kinds: [Pod]
      verifyImages:
        - imageReferences: ["{image_pattern}"]
          mutateDigest: true
          required: true
          attestors:
            - entries:
                - keys:
                    publicKeys: |-
                      {key_pem}
"""


def snippets_for(findings, baseline: Dict[str, dict]) -> str:
    """One pin snippet per image, one Kyverno policy per repository, only where a finding calls for it."""
    out = []
    pinned, policies = set(), set()
    for f in findings:
        if not f.fix:
            continue
        kinds = {x.fix for x in findings if x.image == f.image and x.fix}
        good = baseline.get(f.image, {}).get("digest")
        if not good:
            base = parse_ref(f.image).base
            good = next((e["digest"] for n, e in baseline.items() if parse_ref(n).base == base), None)
        if "pin" in kinds and good and f.image not in pinned:
            pinned.add(f.image)
            out.append(f"## {f.image}: pin to the baseline digest\n```yaml\n{pin_snippet(f.image, good)}\n```")
        base = parse_ref(f.image).base
        signed_before = baseline.get(f.image, {}).get("signature", {}).get("present")
        if ("kyverno" in kinds or signed_before) and base not in policies:
            policies.add(base)
            out.append(f"## {base}: refuse unsigned images in the cluster\n```yaml\n"
                       f"{kyverno_policy(base + '*')}```")
    return "\n\n".join(out) + "\n"
