"""Normalize link destinations shared by the importer and builder."""


def normalize_href(url: str) -> str:
    # Browsers trim surrounding whitespace and remove tabs and newlines.
    url = url.strip().translate(str.maketrans("", "", "\t\n\r"))
    old_prefix = "http://www.signwriting.org/"
    if url.startswith(old_prefix):
        return "https://www.signwriting.org/" + url.removeprefix(old_prefix)
    return url
