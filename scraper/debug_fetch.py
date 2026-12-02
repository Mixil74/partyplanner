"""Print what a page looks like to the scraper: status, size, JSON-LD types, frequent link patterns."""
import re
import sys
from collections import Counter
from urllib.parse import urljoin, urlparse

from .common import Http
from .sources.jsonld import extract_events


def pattern(path):
    return re.sub(r"\d+", "N", re.sub(r"/[^/]+/?$", "/*", path)) if path.count("/") > 1 else path


DETAIL = re.compile(r"(followthebeat\.nl/festivals/[^/#]+/$|djguide\.nl/party\.p/\d+)")


def main(urls, depth=0):
    http = Http(delay=1)
    for url in urls:
        print("=" * 80, "\n", url)
        try:
            r = http.s.get(url, timeout=25)
        except Exception as e:  # noqa: BLE001
            print("  FOUT", e)
            continue
        html = r.text
        print(f"  status {r.status_code}, {len(html)} tekens, final url {r.url}")
        evs, soup = extract_events(html)
        print(f"  JSON-LD events: {len(evs)}; ld+json-tags: {html.count('ld+json')}; __NEXT_DATA__: {'__NEXT_DATA__' in html}; wp-json: {'wp-json' in html}")
        host = urlparse(r.url).netloc
        links = [urljoin(r.url, a["href"]) for a in soup.find_all("a", href=True)]
        own = [urlparse(l).path for l in links if urlparse(l).netloc == host]
        print("  linkpatronen:", Counter(pattern(p) for p in own).most_common(15))
        print("  voorbeelden:", [l for l in links if urlparse(l).netloc == host][20:45])
        for m in re.findall(r'(https?://[^"\']+(?:api|graphql|json|ajax)[^"\']*)', html)[:10]:
            print("  api-achtig:", m)
        print("  tekst:", re.sub(r"\s+", " ", soup.get_text(" "))[:600])
        if evs:
            import json
            print("  eerste event:", json.dumps(evs[0], ensure_ascii=False)[:1200])
        if depth == 0:
            det = [l for l in links if DETAIL.search(l)][:2]
            if det:
                print("  -> detailpagina's:", det)
                main(det, depth=1)


if __name__ == "__main__":
    main(sys.argv[1:])
