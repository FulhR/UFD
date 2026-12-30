"""Render a small Arje evidence graph as a self-contained, read-only canvas."""
from __future__ import annotations

import argparse, html, json, sys
from pathlib import Path

if __package__:
    from . import ufd_evidence
else:
    import ufd_evidence

MAX_NODES = 40
MAX_RELATIONS = 100

def esc(value):
    return html.escape(str(value), quote=True)
def node_link(node):
    ident = esc(node["id"])
    return '<a href="#node-' + ident + '">' + ident + '</a>'

def render_canvas(graph):
    errors = ufd_evidence.validate_graph(graph)
    if errors:
        raise ValueError("invalid evidence graph: " + "; ".join(errors))
    claims = sorted(graph["claims"], key=lambda x: x["id"])
    evidence = sorted(graph["evidence"], key=lambda x: x["id"])
    relations = sorted(graph["relations"], key=lambda x: x["id"])
    nodes = claims + evidence
    if len(nodes) > MAX_NODES or len(relations) > MAX_RELATIONS:
        raise ValueError("canvas limit exceeded; use a smaller graph")
    out = ['<!doctype html><html lang="en"><meta charset="utf-8">']
    out.append('<title>Arj&eacute; evidence canvas</title>')
    out.append('<style>body{font:16px sans-serif;max-width:1200px;margin:auto;padding:1em}table{border-collapse:collapse}th,td{border:1px solid #aaa;padding:.4em}section{border:1px solid #aaa;padding:1em;margin:1em 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>')
    out.append('<h1>Evidence canvas</h1><p>Structure is not scientific truth.</p>')
    out.append('<p>Rows are from_id; columns are to_id. Empty means no link recorded, not disproof. See relation records for notes.</p>')
    out.append('<details><summary>Node key: claims and evidence</summary><ul>')
    out.extend('<li>Claim ' + node_link(n) + ': ' + esc(n["statement"]) + '<br>Type: ' + esc(n["type"]) + '; status: ' + esc(n["status"]) + '; scope: ' + esc(n["scope"]) + '; uncertainty: ' + esc(n["uncertainty"]) + '</li>' for n in claims)
    out.extend('<li>Evidence ' + node_link(n) + ': ' + esc(n["title"]) + '<br>Kind: ' + esc(n["kind"]) + '; review status: ' + esc(n["review_status"]) + '</li>' for n in evidence)
    if not nodes:
        out.append('<li>No nodes recorded.</li>')
    out.append('</ul></details>')
    out.append('<div style="overflow-x:auto"><table><thead><tr><th>from / to</th>')
    out.extend('<th scope="col">' + node_link(n) + '</th>' for n in nodes)
    out.append('</tr></thead><tbody>')
    for claim in claims:
        out.append('<tr><th scope="row">' + node_link(claim) + '</th>')
        for node in nodes:
            links = [r for r in relations if r["from_id"] == claim["id"] and r["to_id"] == node["id"]]
            labels = ['<a href="#relation-' + esc(r["id"]) + '">' + esc(r["id"] + ": " + r["relation"]) + '</a>' for r in links]
            out.append("<td>" + "<br>".join(labels) + "</td>")
        out.append("</tr>")
    out.append("</tbody></table></div>")
    out.append("<p>Graph updated: " + esc(graph["updated_at"]) + "</p>")
    for kind, records in (("Claims", claims), ("Evidence", evidence), ("Relations", relations)):
        out.append("<h2>" + kind + "</h2>")
        if not records:
            out.append("<p>None recorded.</p>")
        for record in records:
            out.append('<section id="' + ('relation-' if kind == "Relations" else 'node-') + esc(record["id"]) + '"><h3>' + esc(record["id"]) + '</h3>')
            out.append("<pre>" + esc(json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True)) + "</pre></section>")
    out.append("</html>")
    return "\n".join(out) + "\n"

def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result

def main():
    parser = argparse.ArgumentParser(description="Render a bounded Arje graph locally.")
    parser.add_argument("graph", type=Path, help="v2 claims.json file")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.graph.stat().st_size > 5_000_000:
            raise ValueError("input exceeds 5 MB")
        raw = args.graph.read_text(encoding="utf-8")
        graph = json.loads(raw, object_pairs_hook=unique_pairs)
        page = render_canvas(graph)
        with args.out.open("x", encoding="utf-8", newline="\n") as output:
            output.write(page)
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
    
