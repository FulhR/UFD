import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import ufd_canvas, ufd_evidence

class CanvasTests(unittest.TestCase):
  def setUp(self):
    self.graph = ufd_evidence.empty_graph()
    ufd_evidence.add_claim(self.graph, claim_id="C-000001", statement="<script>alert(1)</script>", claim_type="hypothesis", scope="System S", uncertainty="Unknown.")
    ufd_evidence.add_evidence(self.graph, evidence_id="E-000001", kind="publication", title="Study", locator="https://example.org/paper", provider="Example", method="Observation", published_on="2025-04-02")
    ufd_evidence.review_evidence(self.graph, "E-000001", "Reviewed methods and limitations.")
    ufd_evidence.add_relation(self.graph, from_id="C-000001", to_id="E-000001", relation="supports", note="Example relation.")

  def test_render_is_escaped_and_read_only(self):
    before = copy.deepcopy(self.graph)
    page = ufd_canvas.render_canvas(self.graph)
    self.assertEqual(self.graph, before)
    self.assertIn("R-000001: supports", page)
    self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
    self.assertNotIn("<script>", page)
    self.assertIn("E-000001", page)
    self.assertEqual(page.count('<a href="#node-C-000001">C-000001</a>'), 3)
    self.assertEqual(page.count('<a href="#node-E-000001">E-000001</a>'), 2)
    self.assertEqual(page.count('<section id="node-C-000001">'), 1)
    self.assertEqual(page.count('<section id="node-E-000001">'), 1)
    self.assertEqual(page.count('<a href="#relation-R-000001">R-000001: supports</a>'), 1)
    self.assertEqual(page.count('<section id="relation-R-000001">'), 1)
    self.assertNotIn('<section id="node-R-000001">', page)
    ufd_evidence.add_relation(self.graph, from_id="C-000001", to_id="E-000001", relation="qualifies", note="Boundary conditions.")
    before = copy.deepcopy(self.graph)
    page = ufd_canvas.render_canvas(self.graph)
    self.assertEqual(self.graph, before)
    self.assertIn('<td><a href="#relation-R-000001">R-000001: supports</a><br><a href="#relation-R-000002">R-000002: qualifies</a></td>', page)
    self.assertEqual(page.count('<section id="relation-R-000002">'), 1)
  def test_claim_relation_direction(self):
    ufd_evidence.add_claim(self.graph, claim_id="C-000002", statement="Second claim", claim_type="hypothesis", scope="System S", uncertainty="Unknown.")
    ufd_evidence.add_relation(self.graph, from_id="C-000001", to_id="C-000002", relation="depends_on", note="Dependency.")
    page = ufd_canvas.render_canvas(self.graph)
    rows = page.split("<tbody>", 1)[1].split("</tbody>", 1)[0].split("</tr>")
    self.assertIn('<th scope="row"><a href="#node-C-000001">C-000001</a></th>', rows[0])
    self.assertEqual([line for line in rows[0].splitlines() if line.startswith("<td>")], ['<td></td>', '<td><a href="#relation-R-000002">R-000002: depends_on</a></td>', '<td><a href="#relation-R-000001">R-000001: supports</a></td>'])
    self.assertIn('<th scope="row"><a href="#node-C-000002">C-000002</a></th>', rows[1])
    self.assertEqual([line for line in rows[1].splitlines() if line.startswith("<td>")], ['<td></td>', '<td></td>', '<td></td>'])
    
  def test_node_key_escapes_labels_and_handles_empty_graph(self):
    self.graph["evidence"][0]["title"] = 'Study <b> & "quote"'
    self.graph["claims"][0]["scope"] = 'Scope <s> & "quote"'
    self.graph["claims"][0]["uncertainty"] = 'Unknown <u> & "quote"'
    page = ufd_canvas.render_canvas(self.graph)
    key = page.split('<details><summary>Node key: claims and evidence</summary><ul>', 1)[1].split('</ul></details>', 1)[0]
    self.assertIn('<li>Claim <a href="#node-C-000001">C-000001</a>: &lt;script&gt;alert(1)&lt;/script&gt;<br>Type: hypothesis; status: ' + self.graph["claims"][0]["status"], key)
    self.assertIn('<li>Evidence <a href="#node-E-000001">E-000001</a>: Study &lt;b&gt; &amp; &quot;quote&quot;<br>Kind: publication; review status: ' + self.graph["evidence"][0]["review_status"], key)
    self.assertIn('scope: Scope &lt;s&gt; &amp; &quot;quote&quot;', key)
    self.assertIn('uncertainty: Unknown &lt;u&gt; &amp; &quot;quote&quot;', key)
    self.assertNotIn('<script>', key)
    empty = ufd_canvas.render_canvas(ufd_evidence.empty_graph())
    self.assertEqual(empty.split('<details><summary>Node key: claims and evidence</summary><ul>', 1)[1].split('</ul></details>', 1)[0].strip(), '<li>No nodes recorded.</li>')
  def test_invalid_graph_and_limit_are_rejected(self):
    broken = copy.deepcopy(self.graph)
    broken["relations"][0]["to_id"] = "E-999999"
    with self.assertRaises(ValueError):
      ufd_canvas.render_canvas(broken)
    with patch.object(ufd_canvas, "MAX_NODES", 1):
      with self.assertRaises(ValueError):
        ufd_canvas.render_canvas(self.graph)
  def test_duplicate_json_keys_rejected(self):
    with self.assertRaises(ValueError):
      json.loads('{"a": 1, "a": 2}', object_pairs_hook=ufd_canvas.unique_pairs)
  def test_cli_wont_overwrite(self):
    with tempfile.TemporaryDirectory() as directory:
      graph = Path(directory) / "graph.json"
      out = Path(directory) / "canvas.html"
      graph.write_text(json.dumps(self.graph), encoding="utf-8")
      args = ["ufd_canvas", str(graph), "--out", str(out)]
      with patch.object(sys, "argv", args):
        self.assertEqual(ufd_canvas.main(), 0)
      original = out.read_text(encoding="utf-8")
      self.assertIn("R-000001", original)
      with patch.object(sys, "argv", args):
        self.assertEqual(ufd_canvas.main(), 2)
      self.assertEqual(out.read_text(encoding="utf-8"), original)
      
  def test_cosmic_history_example_validates_and_renders(self):
    path = Path(__file__).resolve().parent.parent / "templates" / "cosmic-history.evidence.example.json"
    graph = json.loads(path.read_text(encoding="utf-8"))
    self.assertEqual(ufd_evidence.validate_graph(graph), [])
    page = ufd_canvas.render_canvas(graph)
    self.assertIn('href="#node-C-CMB-AGE"', page)
    self.assertIn('href="#node-C-CMB-LIGHT"', page)
    self.assertIn('href="#node-E-NASA-COSMIC"', page)
    self.assertIn('href="#relation-R-000001"', page)
    self.assertIn('href="#relation-R-000002"', page)
    self.assertIn("not independently analyzed here", page)
