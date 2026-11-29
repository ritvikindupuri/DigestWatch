"""Pure-HTTP read-only OCI/Docker registry client (urllib only). Anonymous or basic auth with bearer token flow."""
import base64
import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict, List, Optional, Tuple

from .refs import ImageRef

ACCEPT = ", ".join([
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
])
INDEX_TYPES = ("application/vnd.oci.image.index.v1+json",
               "application/vnd.docker.distribution.manifest.list.v2+json")


class RegistryError(Exception):
    pass


def _docker_config_auth(registry: str) -> Optional[str]:
    """Read a static base64 'auth' entry from ~/.docker/config.json (credential helpers are not supported)."""
    path = os.path.join(os.environ.get("DOCKER_CONFIG", os.path.expanduser("~/.docker")), "config.json")
    try:
        auths = json.load(open(path)).get("auths", {})
    except (OSError, ValueError):
        return None
    for key in (registry, "https://" + registry, "https://index.docker.io/v1/" if "docker" in registry else ""):
        if key and key in auths and auths[key].get("auth"):
            return auths[key]["auth"]
    return None


class Client:
    def __init__(self, timeout: float = 20.0):
        self.timeout = timeout
        self.tokens: Dict[Tuple[str, str], str] = {}
        self.ctx = ssl.create_default_context()

    # -- low level -----------------------------------------------------------------------------
    def _basic(self, registry: str) -> Optional[str]:
        u, p = os.environ.get("DIGESTWATCH_USER"), os.environ.get("DIGESTWATCH_PASSWORD")
        if u and p:
            return base64.b64encode(f"{u}:{p}".encode()).decode()
        return _docker_config_auth(registry)

    def _open(self, ref: ImageRef, path: str, method="GET", accept=None):
        scheme = "http" if ref.insecure_http() else "https"
        url = f"{scheme}://{ref.registry}{path}"
        tok = self.tokens.get((ref.registry, ref.repo))
        for attempt in range(2):
            req = urllib.request.Request(url, method=method)
            if accept:
                req.add_header("Accept", accept)
            if tok:
                req.add_header("Authorization", "Bearer " + tok)
            try:
                return urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx)
            except urllib.error.HTTPError as e:
                if e.code == 401 and attempt == 0:
                    tok = self._token(ref, e.headers.get("WWW-Authenticate", ""))
                    if tok:
                        self.tokens[(ref.registry, ref.repo)] = tok
                        continue
                raise
            except (urllib.error.URLError, OSError) as e:
                raise RegistryError(f"cannot reach {ref.registry}: {getattr(e, 'reason', e)}")

    def _token(self, ref: ImageRef, challenge: str) -> Optional[str]:
        if not challenge.lower().startswith("bearer"):
            return None
        params = dict(re.findall(r'(\w+)="([^"]*)"', challenge))
        realm = params.get("realm")
        if not realm:
            return None
        q = {"service": params.get("service", ""), "scope": f"repository:{ref.repo}:pull"}
        req = urllib.request.Request(realm + "?" + urllib.parse.urlencode(q))
        basic = self._basic(ref.registry)
        if basic:
            req.add_header("Authorization", "Basic " + basic)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx) as r:
                d = json.load(r)
            return d.get("token") or d.get("access_token")
        except (urllib.error.URLError, OSError, ValueError):
            return None

    # -- operations ----------------------------------------------------------------------------
    def manifest(self, ref: ImageRef, reference: str) -> Tuple[str, str, dict]:
        """Return (digest, media_type, parsed manifest) for a tag or digest. Digest is computed from the bytes."""
        import hashlib
        try:
            with self._open(ref, f"/v2/{ref.repo}/manifests/{urllib.parse.quote(reference, safe=':')}",
                            accept=ACCEPT) as r:
                body = r.read()
                hdr = r.headers.get("Docker-Content-Digest", "")
        except urllib.error.HTTPError as e:
            raise RegistryError(f"{ref.base}:{reference}: HTTP {e.code}")
        digest = "sha256:" + hashlib.sha256(body).hexdigest()
        if hdr and hdr != digest and not reference.startswith("sha256:"):
            digest = hdr
        m = json.loads(body)
        return digest, m.get("mediaType") or ("application/vnd.oci.image.index.v1+json" if "manifests" in m else
                                              "application/vnd.docker.distribution.manifest.v2+json"), m

    def head_digest(self, ref: ImageRef, reference: str) -> Optional[str]:
        try:
            with self._open(ref, f"/v2/{ref.repo}/manifests/{urllib.parse.quote(reference, safe=':')}",
                            method="HEAD", accept=ACCEPT) as r:
                return r.headers.get("Docker-Content-Digest")
        except urllib.error.HTTPError:
            return None
        except RegistryError:
            return None

    def blob_json(self, ref: ImageRef, digest: str) -> dict:
        try:
            with self._open(ref, f"/v2/{ref.repo}/blobs/{digest}") as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise RegistryError(f"{ref.base}: config blob {digest[:19]}: HTTP {e.code}")

    def tags(self, ref: ImageRef, limit: int = 1000) -> List[str]:
        try:
            with self._open(ref, f"/v2/{ref.repo}/tags/list?n={limit}") as r:
                return json.load(r).get("tags") or []
        except (urllib.error.HTTPError, RegistryError):
            return []


def cosign_sig_tag(digest: str) -> str:
    return digest.replace(":", "-") + ".sig"


def referrers(client: "Client", ref: ImageRef, digest: str) -> List[dict]:
    """OCI 1.1 referrers API; returns [] when the registry does not support it."""
    try:
        with client._open(ref, f"/v2/{ref.repo}/referrers/{digest}") as r:
            return json.load(r).get("manifests") or []
    except (urllib.error.HTTPError, RegistryError, ValueError):
        return []
