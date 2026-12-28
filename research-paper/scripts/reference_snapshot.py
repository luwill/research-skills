"""Fetch only a published DOI or PMLR identifier. No manuscript, keys or prompts sent."""

from __future__ import annotations

import argparse
import json
import re
import sys
from html import unescape
from html.parser import HTMLParser
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

DOI = re.compile(r"10\.\d{4,9}/[^\s<>\"{}]+", re.IGNORECASE)
PMLR = re.compile(r"https://proceedings\.mlr\.press/v\d+/[a-zA-Z0-9_-]+\.html")
LIMIT = 2_000_000


def clean_id(identifier):
    return re.sub(
        r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)",
        "",
        identifier.strip(),
        flags=re.IGNORECASE,
    )


def endpoint(identifier):
    if PMLR.fullmatch(identifier):
        return identifier
    if DOI.fullmatch(identifier):
        return "https://api.crossref.org/works/" + quote(identifier, safe="")
    raise ValueError("Expected a DOI or a canonical PMLR article URL")


class Article(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "meta" and data.get("content"):
            self.fields.setdefault(data.get("name"), []).append(data["content"])


def parse(identifier, raw):
    url = endpoint(identifier)
    try:
        if PMLR.fullmatch(identifier):
            article = Article()
            article.feed(raw)
            fields = article.fields
            if fields["citation_abstract_html_url"] != [identifier]:
                raise ValueError("PMLR canonical URL differs")
            title = fields["citation_title"][0]
            year = fields["citation_publication_date"][0][:4]
            authors = fields["citation_author"]
            venue = fields["citation_conference_title"][0]
        else:
            m = json.loads(raw)["message"]
            if m["DOI"].casefold() != identifier.casefold():
                raise ValueError("Crossref returned a different DOI")
            year = str(m["published"]["date-parts"][0][0])
            title = unescape(re.sub(r"</?[a-zA-Z][^>]*>", "", m["title"][0]))
            authors = [
                a.get("name") or (a.get("given", "") + " " + a["family"]).strip()
                for a in m["author"]
            ]
            venue = m["container-title"][0]
        if not (authors and title and venue and re.fullmatch(r"\d{4}", year)):
            raise ValueError("Incomplete source record")
        return {
            "identifier": identifier,
            "provider_url": url,
            "title": title,
            "authors": authors,
            "year": year,
            "venue": venue,
        }
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ValueError("Missing publication fields") from exc


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected metadata redirect")


def fetch(identifier):
    request = Request(
        endpoint(identifier), headers={"User-Agent": "research-skills/paper-audit"}
    )
    with build_opener(NoRedirect()).open(request, timeout=15) as response:
        raw = response.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Metadata too large")
    return parse(identifier, raw.decode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "identifier", help="DOI or https://proceedings.mlr.press/v.../....html"
    )
    try:
        print(
            json.dumps(
                fetch(clean_id(parser.parse_args().identifier)),
                indent=2,
                ensure_ascii=False,
            )
        )
    except (ValueError, OSError) as error:
        sys.exit(f"Cannot verify: {error}")
