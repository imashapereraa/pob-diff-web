import re
from dataclasses import dataclass
from urllib.parse import quote, urlparse

from .errors import InvalidBuildUrlError


@dataclass(frozen=True, slots=True)
class Provider:
    name: str
    host: str
    path_pattern: re.Pattern[str]
    raw_url_template: str

    def build_raw_url(self, path: str) -> str | None:
        match = self.path_pattern.fullmatch(path)
        if match is None:
            return None
        build_id = quote(match.group("id"), safe="")
        return self.raw_url_template.format(build_id=build_id)


@dataclass(frozen=True, slots=True)
class ProviderUrl:
    provider: Provider
    source_url: str
    raw_url: str


PROVIDERS = (
    Provider("maxroll", "maxroll.gg", re.compile(r"/poe/pob/(?P<id>[^/]+)"), "https://maxroll.gg/poe/api/pob/{build_id}"),
    Provider("pob.codes", "pob.codes", re.compile(r"/b/(?P<id>[^/]+)"), "https://api.pob.codes/{build_id}/raw"),
    Provider("pobb.in", "pobb.in", re.compile(r"/(?P<id>[^/]+)"), "https://pobb.in/pob/{build_id}"),
    Provider("poe.ninja", "poe.ninja", re.compile(r"/(?:poe1/)?pob/(?P<id>[A-Za-z0-9_]+)"), "https://poe.ninja/poe1/pob/raw/{build_id}"),
    Provider("pastebin", "pastebin.com", re.compile(r"/(?P<id>[A-Za-z0-9]+)"), "https://pastebin.com/raw/{build_id}"),
    Provider("pastebinp", "pastebinp.com", re.compile(r"/(?P<id>[A-Za-z0-9]+)"), "https://pastebinp.com/raw/{build_id}"),
    Provider("rentry", "rentry.co", re.compile(r"/(?P<id>[A-Za-z0-9]+)"), "https://rentry.co/paste/{build_id}/raw"),
    Provider("poedb", "poedb.tw", re.compile(r"/pob/(?P<id>[^/]+)"), "https://poedb.tw/pob/{build_id}/raw"),
)


def resolve_build_url(build_url: str) -> ProviderUrl:
    parsed = urlparse(build_url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise InvalidBuildUrlError()
    if parsed.query or parsed.fragment or parsed.params:
        raise InvalidBuildUrlError()

    host = parsed.hostname.lower()
    for provider in PROVIDERS:
        if host != provider.host:
            continue
        raw_url = provider.build_raw_url(parsed.path.rstrip("/"))
        if raw_url is not None:
            return ProviderUrl(provider=provider, source_url=build_url, raw_url=raw_url)
    raise InvalidBuildUrlError()