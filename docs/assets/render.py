"""Render the DigestWatch architecture diagram (docs/assets/architecture-v5.png).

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


W, H = 2200, 1280
ACCENTS = {"flow": "#94A3B8", "read": V}
P = {
    "chat": (200, 260), "sched": (200, 560), "deploy": (200, 860),
    "bot": (570, 560), "base": (570, 860),
    "cli": (970, 340), "cmp": (970, 710),
    "registry": (1370, 260), "sig": (1370, 560), "cluster": (1370, 860),
    "report": (1870, 230), "gate": (1870, 460), "fix": (1870, 690), "alert": (1870, 920),
}
HW, HH = CARD_W / 2, CARD_H / 2
L = lambda n: (P[n][0] - HW, P[n][1])
R = lambda n: (P[n][0] + HW, P[n][1])
T = lambda n: (P[n][0], P[n][1] - HH)
B = lambda n: (P[n][0], P[n][1] + HH)


def diagram() -> str:
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
             defs(ACCENTS), f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>']
    for x, w, title in [(60, 280, "TRIGGERS"), (400, 340, "GROK BOT"), (800, 340, "DIGESTWATCH ENGINE"),
                        (1200, 340, "READ-ONLY SOURCES"), (1600, 540, "REPORT AND ALERT")]:
        parts.append(band(x, 50, w, 1060, title))
    labels = []
    bus = 370
    for n in ("chat", "sched", "deploy"):
        x1, y1 = R(n)
        parts.append(arrow([(x1, y1), (bus, y1), (bus, P["bot"][1]), (L("bot")[0] - 2, P["bot"][1])]))
    # Labels sit in open gaps so 2-4 word pills do not overlap cards.
    labels.append(pill(380, P["chat"][1] - 28, "ask a check"))
    labels.append(pill((R("sched")[0] + L("bot")[0]) / 2, P["sched"][1] - 22, "daily re-check"))
    labels.append(pill(370, 710, "after a deploy"))
    jx = 770
    parts.append(arrow([(R("bot")[0], P["bot"][1] - 30), (jx, P["bot"][1] - 30), (jx, P["cli"][1]), (L("cli")[0] - 2, P["cli"][1])]))
    labels.append(pill(jx, 481, "run a check"))
    parts.append(arrow([T("base"), (P["bot"][0], B("bot")[1] + 2)]))
    labels.append(pill(P["bot"][0], 710, "trusted state"))
    parts.append(arrow([(R("base")[0], P["base"][1]), (jx, P["base"][1]), (jx, P["cmp"][1]), (L("cmp")[0] - 2, P["cmp"][1])]))
    labels.append(pill(820, 884, "compare to baseline"))
    parts.append(arrow([B("cli"), (P["cmp"][0], T("cmp")[1] - 2)]))
    labels.append(pill(P["cli"][0], 525, "fresh snapshot"))
    sx = 1170
    for n in ("registry", "sig", "cluster"):
        parts.append(arrow([(R("cli")[0], P["cli"][1] + 24), (sx, P["cli"][1] + 24), (sx, P[n][1]), (L(n)[0] - 2, P[n][1])],
                           accent="read", color=V, dashed=True, width=2.6))
    read = dict(color=V, border="#C4B5FD")
    labels.append(pill(1280, 140, "pull manifest + digest", **read))
    labels.append(pill(1211, 410, "verify the signature", **read))
    labels.append(pill(1211, 710, "running image IDs", **read))
    out_bus = 1570
    cx, cy = R("cmp")
    parts.append(arrow([(cx, cy), (out_bus, cy), (out_bus, P["report"][1]), (L("report")[0] - 2, P["report"][1])]))
    labels.append(pill(1450, cy, "CONFIRMED findings"))
    parts.append(f'<path d="M{out_bus} {P["report"][1] + 16} L{out_bus} {P["alert"][1]}" stroke="#94A3B8" stroke-width="2.6" fill="none"/>')
    for n in ("gate", "fix", "alert"):
        parts.append(arrow([(out_bus, P[n][1]), (L(n)[0] - 2, P[n][1])]))
    mid_out = (out_bus + L("report")[0]) / 2
    labels.append(pill(mid_out, P["report"][1] - 22, "SARIF / JSON report"))
    labels.append(pill(mid_out, P["gate"][1] - 22, "fail the build"))
    labels.append(pill(mid_out, P["fix"][1] - 22, "digest pin + policy"))
    labels.append(pill(mid_out, P["alert"][1] - 22, "new findings only"))
    cards = [
        ("chat", gi("chat"), "You", "Name the images", {}),
        ("sched", gi("clock"), "Schedule", "Checks run every day", {}),
        ("deploy", gi("box"), "Deploy", "After a new release", {}),
        ("bot", bot_icon(), "DigestWatch", "Explains what changed", {}),
        ("base", gi("db"), "Baseline", "The state you trusted", {}),
        ("cli", gi("term"), "Engine", "Takes a fresh snapshot", {}),
        ("cmp", gi("compare"), "Comparer", "Looks for what changed", {}),
        ("registry", brand_icon("docker"), "Registry", "Where your images live", {"border": V, "dashed": True}),
        ("sig", gi("shield"), "Signatures", "Who signed the image", {"border": V, "dashed": True}),
        ("cluster", brand_icon("kubernetes"), "Cluster", "What is running now", {"border": V, "dashed": True}),
        ("report", gi("report"), "Report", "What changed, plainly", {}),
        ("gate", gi("gate"), "CI gate", "Fails a risky build", {}),
        ("fix", gi("wrench"), "Fixes", "Fixes you can apply", {}),
        ("alert", gi("alert"), "Alert", "Only what is new", {}),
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
    parts.append(f'<g transform="translate({(W - end + 44) / 2} 1168)">{leg}</g>')
    parts.append(f'<text x="{W / 2}" y="{H - 22}" text-anchor="middle" font-family="{FONT}" font-size="15" '
                 f'fill="#94A3B8">Docker and Kubernetes icons: Simple Icons (CC0).</text>')
    parts.append("</svg>")
    return "\n".join(parts)


if __name__ == "__main__":
    svg = diagram()
    open(os.path.join(HERE, "architecture-v5.svg"), "w").write(svg)
    cairosvg.svg2png(bytestring=svg.encode(), write_to=os.path.join(HERE, "architecture-v5.png"),
                     output_width=W * 2, output_height=H * 2)
    print("rendered")
