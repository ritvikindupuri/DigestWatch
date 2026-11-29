"""Parse image references and list-file lines."""
import re
import shlex
from dataclasses import dataclass, field
from typing import Dict, List, Optional

DOCKER_HUB = "registry-1.docker.io"


@dataclass
class ImageRef:
    registry: str      # host[:port] to talk to
    repo: str          # path, e.g. library/alpine
    tag: str           # tag, or "" when pinned by digest only
    digest: str = ""   # sha256:... if the reference carried one
    display_registry: str = ""

    @property
    def name(self) -> str:
        """Stable key used in baselines: registry/repo:tag."""
        reg = self.display_registry or self.registry
        return f"{reg}/{self.repo}:{self.tag}" if self.tag else f"{reg}/{self.repo}@{self.digest}"

    @property
    def base(self) -> str:
        return f"{self.display_registry or self.registry}/{self.repo}"

    def insecure_http(self) -> bool:
        host = self.registry.split(":")[0]
        return host in ("localhost", "127.0.0.1", "::1") or host.endswith(".localhost")


def parse_ref(ref: str) -> ImageRef:
    ref = ref.strip()
    digest = ""
    if "@" in ref:
        ref, digest = ref.split("@", 1)
    first, _, rest = ref.partition("/")
    if rest and ("." in first or ":" in first or first == "localhost"):
        registry, path = first, rest
    else:
        registry, path = "docker.io", ref
    tag = ""
    last = path.rsplit("/", 1)[-1]
    if ":" in last:
        path, tag = path.rsplit(":", 1)
    if not tag and not digest:
        tag = "latest"
    display = registry
    if registry in ("docker.io", "index.docker.io", "registry-1.docker.io"):
        registry, display = DOCKER_HUB, "docker.io"
        if "/" not in path:
            path = "library/" + path
    return ImageRef(registry, path, tag, digest, display)


@dataclass
class WatchEntry:
    ref: str
    opts: Dict[str, str] = field(default_factory=dict)


def parse_list(text: str) -> List[WatchEntry]:
    """One image per line: `ref [key=cosign.pub] [identity=... issuer=...]`. `#` starts a comment."""
    out = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = shlex.split(line)
        opts = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
        out.append(WatchEntry(parts[0], opts))
    return out


SEMVER = re.compile(r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:[.-][0-9A-Za-z.-]+)?$")
EXACT = re.compile(r"^v?\d+\.\d+\.\d+([.-][0-9A-Za-z.-]+)?$")


def tag_kind(tag: str) -> str:
    """'exact' (a full release version, which should never move), 'floating' (latest, major, minor,
    stable and similar, which move on every release) or 'other'."""
    if not tag:
        return "digest"
    if tag in ("latest", "stable", "main", "master", "edge", "nightly", "lts", "slim", "alpine"):
        return "floating"
    if EXACT.match(tag):
        return "exact"
    if SEMVER.match(tag):
        return "floating"
    return "other"


def version_key(tag: str) -> Optional[tuple]:
    m = SEMVER.match(tag)
    if not m or not EXACT.match(tag):
        return None
    return tuple(int(x or 0) for x in m.groups())
