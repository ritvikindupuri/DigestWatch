from dataclasses import dataclass, field, asdict
from typing import Dict, List

SEV_ORDER = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1, "INFO": 0}

TITLES = {
    "TAG_MOVED": "TAG MOVED",
    "SIGNATURE_MISSING": "SIGNATURE MISSING",
    "SIGNER_CHANGED": "SIGNER CHANGED or signature no longer verifies",
    "SIGNATURE_REPLACED": "SIGNATURE REPLACED",
    "NEW_LAYERS": "NEW LAYERS",
    "ENTRYPOINT_CHANGED": "ENTRYPOINT CHANGED",
    "ENV_CHANGED": "ENVIRONMENT CHANGED",
    "PLATFORMS_CHANGED": "PLATFORMS CHANGED",
    "RUNNING_NE_BUILT": "RUNNING \u2260 BUILT",
    "UNTRACKED_IMAGE": "UNTRACKED IMAGE",
    "UNVERIFIABLE": "CANNOT COMPARE",
    "CHECK_FAILED": "CHECK FAILED",
}


@dataclass
class Finding:
    id: str                 # one of TITLES
    image: str
    severity: str           # CRITICAL, HIGH, MEDIUM, LOW, INFO
    status: str             # CONFIRMED (observed difference or failed verification) or SUSPECTED (judged risky, not proven)
    summary: str            # one plain-English sentence
    why: str                # why it matters
    evidence: List[str] = field(default_factory=list)
    fix: str = ""
    where: str = ""         # registry, or cluster/namespace/pod

    @property
    def title(self) -> str:
        return TITLES.get(self.id, self.id)

    def to_dict(self):
        d = asdict(self)
        d["title"] = self.title
        return d

    def key(self) -> str:
        return f"{self.id}|{self.image}|{self.where}"


@dataclass
class Report:
    mode: str                          # "check" or "cluster"
    images_checked: int
    findings: List[Finding]
    unchanged: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    generated_at: str = ""
    tool_version: str = ""

    def worst(self) -> str:
        best = "INFO"
        for f in self.findings:
            if SEV_ORDER[f.severity] > SEV_ORDER[best]:
                best = f.severity
        return best if self.findings else "NONE"

    def to_dict(self):
        return {"tool": "digestwatch", "version": self.tool_version, "mode": self.mode,
                "generated_at": self.generated_at, "images_checked": self.images_checked,
                "worst_severity": self.worst(), "findings": [f.to_dict() for f in self.findings],
                "unchanged": self.unchanged, "errors": self.errors, "notes": self.notes}
