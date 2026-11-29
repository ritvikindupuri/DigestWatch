"""A tiny in-process read-only registry on 127.0.0.1 for tests (no docker needed)."""
import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


def sha(b):
    return "sha256:" + hashlib.sha256(b).hexdigest()


class FakeRegistry:
    def __init__(self):
        self.blobs, self.tags = {}, {}   # tags: name -> manifest bytes
        self.srv = HTTPServer(("127.0.0.1", 0), self._handler())
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()

    def add_image(self, tag, layers, entrypoint=("/bin/app",), env=("A=1",), history=None, signed=False):
        layer_ds = [sha(l.encode()) for l in layers]
        cfg = json.dumps({"config": {"Entrypoint": list(entrypoint), "Env": list(env)},
                          "history": [{"created_by": h} for h in (history or layers)]}).encode()
        self.blobs[sha(cfg)] = cfg
        man = json.dumps({"schemaVersion": 2, "mediaType": "application/vnd.oci.image.manifest.v1+json",
                          "config": {"digest": sha(cfg), "size": len(cfg)},
                          "layers": [{"digest": d, "size": 1} for d in layer_ds]}).encode()
        d = sha(man)
        self.tags[tag] = man
        self.tags[d] = man
        if signed:
            self.tags[d.replace(":", "-") + ".sig"] = b'{"schemaVersion":2,"sig":"x"}'
        return d

    def _handler(self):
        reg = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self._serve(True)

            def do_HEAD(self):
                self._serve(False)

            def _serve(self, body):
                p = self.path
                data, ctype = None, "application/json"
                if "/manifests/" in p:
                    ref = p.split("/manifests/")[1]
                    data = reg.tags.get(ref.replace("%3A", ":"))
                    ctype = "application/vnd.oci.image.manifest.v1+json"
                elif "/blobs/" in p:
                    data = reg.blobs.get(p.split("/blobs/")[1])
                elif "/tags/list" in p:
                    data = json.dumps({"tags": [t for t in reg.tags if not t.startswith("sha256")]}).encode()
                if data is None:
                    self.send_response(404); self.end_headers(); return
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Docker-Content-Digest", sha(data))
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if body:
                    self.wfile.write(data)
        return H
