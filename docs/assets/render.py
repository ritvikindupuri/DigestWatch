"""Render the DigestWatch architecture diagram (docs/assets/architecture.png).

Requires cairosvg. Docker and Kubernetes icons: Simple Icons (CC0). The header logo is docs/assets/logo.png."""

import base64
import os
import re

import cairosvg

from diagram_kit import CARD_H, CARD_W, FONT, arrow, band, card, defs, legend, pill

HERE = os.path.dirname(os.path.abspath(__file__))
ICONS = os.path.join(HERE, "icons")
BRAND = {"docker": "#2496ED", "kubernetes": "#326CE5"}
V = "#7C3AED"   # read-only access accent

GENERIC = {
    "chat": '<path d="M4 5h16v10H9l-5 4z" fill="none" stroke="#4C1D95" stroke-width="1.8" stroke-linejoin="round"/>'
            '<path d="M8 9h8M8 12h5" stroke="#F59E0B" stroke-width="1.6" stroke-linecap="round"/>',
    "clock": '<circle cx="12" cy="12" r="9" fill="none" stroke="#4C1D95" stroke-width="1.8"/>'
             '<path d="M12 7v5l3.5 2.5" fill="none" stroke="#F59E0B" stroke-width="1.8" stroke-linecap="round"/>',
    "box": '<path d="M12 2l9 5v10l-9 5-9-5V7z" fill="none" stroke="#4C1D95" stroke-width="1.7" stroke-linejoin="round"/>'
           '<path d="M3 7l9 5 9-5M12 12v10" fill="none" stroke="#4C1D95" stroke-width="1.7"/>'
           '<circle cx="18.5" cy="5.5" r="3" fill="#16A34A"/>',
    "db": '<ellipse cx="12" cy="6" rx="7" ry="3" fill="none" stroke="#475569" stroke-width="1.7"/>'
          '<path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3" fill="none" stroke="#475569" stroke-width="1.7"/>',
    "term": '<rect x="2.5" y="4" width="19" height="16" rx="2.5" fill="none" stroke="#4C1D95" stroke-width="1.8"/>'
            '<path d="M6 9l3.5 3L6 15M11.5 15h5" fill="none" stroke="#F59E0B" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    "shield": '<path d="M12 2l8 3v6c0 5-3.5 9-8 11-4.5-2-8-6-8-11V5z" fill="none" stroke="#475569" stroke-width="1.8" stroke-linejoin="round"/>'
              '<path d="M8.5 12l2.5 2.5 4.5-5" fill="none" stroke="#16A34A" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
    "compare": '<rect x="3" y="4" width="7" height="16" rx="1.5" fill="none" stroke="#4C1D95" stroke-width="1.7"/>'
               '<rect x="14" y="4" width="7" height="16" rx="1.5" fill="none" stroke="#4C1D95" stroke-width="1.7"/>'
               '<path d="M10 9h4M10 15h4" stroke="#F59E0B" stroke-width="1.8" stroke-linecap="round"/>',
    "report": '<rect x="4" y="3" width="16" height="18" rx="2" fill="none" stroke="#475569" stroke-width="1.6"/>'
              '<path d="M8 15v2M12 11v6M16 8v9" stroke="#F59E0B" stroke-width="2" stroke-linecap="round"/>',
    "gate": '<path d="M5 21V4h3v17M16 21V4h3v17M8 8h8M8 15h8" fill="none" stroke="#475569" stroke-width="1.7" stroke-linecap="round"/>'
            '<circle cx="12" cy="11.5" r="2" fill="#DC2626"/>',
    "wrench": '<path d="M14.5 6.5a4 4 0 0 0 4.8 4.8L21 13l-3 3-1.7-1.7a4 4 0 0 1-4.8-4.8L5 16.5 7.5 19l5.5-5.5" fill="none" stroke="#475569" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"/>'
              '<circle cx="18.5" cy="5.5" r="2" fill="#16A34A"/>',
    "alert": '<path d="M12 3l10 18H2z" fill="none" stroke="#DC2626" stroke-width="1.8" stroke-linejoin="round"/>'
             '<path d="M12 10v5" stroke="#DC2626" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="18" r="1.2" fill="#DC2626"/>',
}


def brand_icon(name: str) -> str:
    raw = open(os.path.join(ICONS, f"{name}.svg")).read()
    d = re.search(r'<path d="([^"]+)"', raw).group(1)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{d}" fill="{BRAND[name]}"/></svg>'


def gi(name: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{GENERIC[name]}</svg>'


def bot_icon() -> str:
    raw = open(os.path.join(HERE, "logo.png"), "rb").read()
    b64 = base64.b64encode(raw).decode()
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
            f'<image href="data:image/png;base64,{b64}" width="512" height="512"/></svg>')


W, H = 1990, 1110
ACCENTS = {"flow": "#94A3B8", "read": V}
P = {
    "chat": (170, 280), "sched": (170, 500), "deploy": (170, 720),
    "bot": (520, 500), "base": (520, 760),
    "cli": (890, 360), "cmp": (890, 640),
    "registry": (1260, 260), "sig": (1260, 500), "cluster": (1260, 760),
    "report": (1760, 220), "gate": (1760, 420), "fix": (1760, 620), "alert": (1760, 820),
}
HW, HH = CARD_W / 2, CARD_H / 2
L = lambda n: (P[n][0] - HW, P[n][1])
R = lambda n: (P[n][0] + HW, P[n][1])
T = lambda n: (P[n][0], P[n][1] - HH)
B = lambda n: (P[n][0], P[n][1] + HH)


def diagram() -> str:
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
             defs(ACCENTS), f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>']
    for x, w, title in [(50, 240, "TRIGGERS"), (370, 300, "GROK BOT"), (740, 300, "DIGESTWATCH ENGINE"),
                        (1110, 300, "READ-ONLY SOURCES"), (1500, 450, "REPORT AND ALERT")]:
        parts.append(band(x, 40, w, 920, title))
    labels = []
    bus = 410
    for n, lab in [("chat", "ask"), ("sched", "daily"), ("deploy", "deploy")]:
        x1, y1 = R(n)
        parts.append(arrow([(x1, y1), (bus, y1), (bus, P["bot"][1]), (L("bot")[0] - 2, P["bot"][1])]))
        labels.append(pill((x1 + bus) / 2, y1, lab))
    # bot -> cli (check), bot -> cmp is via cli
    jx = 705
    parts.append(arrow([(R("bot")[0], P["bot"][1] - 30), (jx, P["bot"][1] - 30), (jx, P["cli"][1]), (L("cli")[0] - 2, P["cli"][1])]))
    labels.append(pill(jx, (P["bot"][1] - 30 + P["cli"][1]) / 2, "check"))
    parts.append(arrow([T("base"), (P["bot"][0], B("bot")[1] + 2)]))
    labels.append(pill(P["bot"][0], (T("base")[1] + B("bot")[1]) / 2, "accepted state"))
    parts.append(arrow([(R("base")[0], P["base"][1]), (jx, P["base"][1]), (jx, P["cmp"][1] + 45), (L("cmp")[0] - 2, P["cmp"][1] + 45)]))
    labels.append(pill(jx, (P["base"][1] + P["cmp"][1] + 45) / 2, "baseline.json"))
    parts.append(arrow([B("cli"), (P["cmp"][0], T("cmp")[1] - 2)]))
    labels.append(pill(P["cli"][0], (B("cli")[1] + T("cmp")[1]) / 2, "fresh snapshot"))
    # cli reads sources (read-only, violet dashed)
    sx = 1040
    for n, lab, dy in [("registry", "HTTP API", 0), ("sig", "cosign verify", 0), ("cluster", "kubectl get pods", 0)]:
        parts.append(arrow([(R("cli")[0], P["cli"][1] + 20), (sx, P["cli"][1] + 20), (sx, P[n][1]), (L(n)[0] - 2, P[n][1])],
                           accent="read", color=V, dashed=True))
        labels.append(pill((sx + L(n)[0]) / 2 + 10, P[n][1], lab, color=V, border="#C4B5FD"))
    # comparer -> report bus
    out_bus = 1590
    cx, cy = R("cmp")
    parts.append(arrow([(cx, cy), (out_bus, cy), (out_bus, P["report"][1]), (L("report")[0] - 2, P["report"][1])]))
    labels.append(pill(1010, cy, "findings"))
    parts.append(f'<path d="M{out_bus} {P["report"][1] + 14} L{out_bus} {P["alert"][1]}" stroke="#94A3B8" stroke-width="2.4" fill="none"/>')
    for n in ("gate", "fix", "alert"):
        parts.append(arrow([(out_bus, P[n][1]), (L(n)[0] - 2, P[n][1])]))
    for n, lab in (("gate", "--fail-on"), ("fix", "ready to paste"), ("alert", "new only")):
        labels.append(pill((out_bus + L(n)[0]) / 2 + 6, P[n][1] - 24, lab))
    cards = [
        ("chat", gi("chat"), "Owner chat", "watch these images", {}),
        ("sched", gi("clock"), "Schedule", "daily re-check", {}),
        ("deploy", gi("box"), "Deploy", "or new release", {}),
        ("bot", bot_icon(), "DigestWatch bot", "tamper-check skill", {}),
        ("base", gi("db"), "Baseline", "digests, layers, signer", {}),
        ("cli", gi("term"), "digestwatch CLI", "baseline, check, cluster", {}),
        ("cmp", gi("compare"), "Comparer", "tag, signature, config", {}),
        ("registry", brand_icon("docker"), "Registry", "tags, manifests, blobs", {"border": V, "dashed": True}),
        ("sig", gi("shield"), "Signatures", "cosign, if present", {"border": V, "dashed": True}),
        ("cluster", brand_icon("kubernetes"), "Cluster pods", "running imageIDs", {"border": V, "dashed": True}),
        ("report", gi("report"), "Report", "text, JSON, SARIF", {}),
        ("gate", gi("gate"), "CI gate", "exit 2 on threshold", {}),
        ("fix", gi("wrench"), "Fix snippets", "pin, Kyverno policy", {}),
        ("alert", gi("alert"), "Plain-English alert", "only what is new", {}),
    ]
    for n, icon, title, sub, kw in cards:
        parts.append(card(*P[n], icon, title, sub, **kw))
    parts.extend(labels)
    leg, end = legend(0, 0, [
        ("line", ("#94A3B8", False, "flow"), "data flow"),
        ("line", (V, True, "read"), "read-only access"),
        ("card", (V, True), "external source"),
        ("icon", gi("term"), "DigestWatch component"),
        ("icon", brand_icon("docker"), "external product"),
    ])
    parts.append(f'<g transform="translate({(W - end + 44) / 2} 1010)">{leg}</g>')
    parts.append(f'<text x="{W / 2}" y="{H - 22}" text-anchor="middle" font-family="{FONT}" font-size="13" '
                 f'fill="#94A3B8">Docker and Kubernetes icons: Simple Icons (CC0).</text>')
    parts.append("</svg>")
    return "\n".join(parts)


if __name__ == "__main__":
    svg = diagram()
    open(os.path.join(HERE, "architecture.svg"), "w").write(svg)
    cairosvg.svg2png(bytestring=svg.encode(), write_to=os.path.join(HERE, "architecture.png"),
                     output_width=W * 2, output_height=H * 2)
    print("rendered")
