import contextlib
import http.client
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import ufd_sources as sources

ANSWERS = {
    "ebi.ac.uk": {"resultList": {"result": [{"title": "A", "authorString": "B", "pubYear": "2020", "doi": "10/a", "pmid": "7"}]}},
    "esearch": {"esearchresult": {"idlist": ["7"]}},
    "esummary": {"result": {"uids": ["7"], "7": {"uid": "7", "title": "A", "pubdate": "2020 Jan"}}},
    "openalex": {"results": [{"id": "https://openalex.org/W1", "title": "A", "publication_year": 2020, "doi": None}]},
    "crossref": {"message": {"items": [{"title": ["A"], "DOI": "10/a", "URL": "https://doi.org/10/a"}, {"DOI": "10/b"}]}},
    "uniprot": {"results": [{"primaryAccession": "P1", "organism": {"scientificName": "Homo sapiens"}}]},
}
ATOM = (b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title> A </title><id>http://arxiv.org/abs/1</id>'
        b"<published>2020-01-01T00:00:00Z</published></entry></feed>")


def answer(url):
    return ATOM if "arxiv" in url else json.dumps(next(v for k, v in ANSWERS.items() if k in url)).encode()


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = sources.main(list(map(str, args)))
    return code, out.getvalue(), err.getvalue()


class Tests(unittest.TestCase):
    def test_six_providers(self):
        self.assertEqual(sources.PROVIDERS, ("europepmc", "pubmed", "openalex", "crossref", "arxiv", "uniprot"))
        self.assertEqual(run("providers")[1].split(), list(sources.PROVIDERS))

    def test_each_provider_is_read(self):
        with mock.patch.object(sources, "get", side_effect=answer) as get:
            found = {p: sources.search(p, "a b&c", 3) for p in sources.PROVIDERS}
        self.assertTrue(all("a%20b%26c" in call.args[0] for call in get.call_args_list if "esummary" not in call.args[0]))
        for provider, rows in found.items():
            self.assertEqual(rows[0]["provider"], provider)
            self.assertTrue(rows[0]["url"].startswith("http"), rows[0])
        self.assertEqual(found["pubmed"], [{"title": "A", "year": "2020", "pmid": "7", "url": "https://pubmed.ncbi.nlm.nih.gov/7/",
                                            "provider": "pubmed"}])
        self.assertEqual((found["arxiv"][0]["title"], found["arxiv"][0]["year"]), ("A", "2020"))
        self.assertIsNone(found["crossref"][1]["title"])

    def test_a_broken_provider_does_not_lose_the_others(self):
        for broken in (ConnectionResetError("reset"), http.client.IncompleteRead(b""), TimeoutError("slow"), b"null", b"[]", b"no JSON",
                       b'{"message": null}'):
            def reply(url, broken=broken):
                if "crossref" not in url:
                    return answer(url)
                if isinstance(broken, Exception):
                    raise broken
                return broken
            with self.subTest(broken=broken), mock.patch.object(sources, "get", side_effect=reply):
                code, printed, warned = run("search", "q", "--providers", "europepmc", "crossref", "arxiv")
                saved = json.loads(printed)
                self.assertEqual(code, 0)
                self.assertEqual([r["provider"] for r in saved["results"]], ["europepmc", "arxiv"])
                self.assertEqual([e["provider"] for e in saved["errors"]], ["crossref"])
                self.assertIn("crossref did not answer", warned)

    def test_a_saved_search_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sources, "get", side_effect=answer) as get:
            out = Path(folder) / "found.json"
            self.assertEqual(run("search", "q", "--out", out)[0], 0)
            before, calls = out.read_bytes(), get.call_count
            with self.assertRaises(SystemExit):
                run("search", "other", "--out", out)
            self.assertEqual((out.read_bytes(), get.call_count), (before, calls))


if __name__ == "__main__":
    unittest.main()
