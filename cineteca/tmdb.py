"""TMDB (facoltativo): locandine e trame in italiano, solo con la chiave inserita in Impostazioni.

Accetta sia la «chiave API (v3)» corta sia il «token di accesso in lettura (v4)» lungo.
"""

from __future__ import annotations

from .net import HttpClient, NetError, NotFound

API = "https://api.themoviedb.org/3"
IMAGE = "https://image.tmdb.org/t/p/w500"


class TmdbClient:
    def __init__(self, key: str, http: HttpClient | None = None):
        self.key = key.strip()
        self.http = http or HttpClient(pause=0.05)

    def _get(self, path: str, params: dict | None = None):
        params = dict(params or {})
        headers = {}
        if len(self.key) > 40:  # token v4
            headers["Authorization"] = f"Bearer {self.key}"
        else:
            params["api_key"] = self.key
        return self.http.get_json(API + path, params, headers)

    def check(self) -> bool:
        try:
            self._get("/configuration")
            return True
        except (NetError, NotFound) as exc:
            if "accesso negato" in str(exc):
                return False
            raise

    def find(self, kind: str, title: str, year: int | None, tmdb_id: int | None = None) -> dict | None:
        """Dettagli in italiano: per identificativo (da Wikidata) o con una ricerca."""
        path = "movie" if kind == "film" else "tv"
        if not tmdb_id:
            params = {"query": title, "language": "it-IT", "include_adult": "false"}
            if year:
                params["year" if kind == "film" else "first_air_date_year"] = str(year)
            results = self._get(f"/search/{path}", params).get("results", [])
            if not results and year:
                params.pop("year", None)
                params.pop("first_air_date_year", None)
                results = self._get(f"/search/{path}", params).get("results", [])
            if not results:
                return None
            tmdb_id = results[0]["id"]
        try:
            data = self._get(f"/{path}/{tmdb_id}", {"language": "it-IT"})
        except NotFound:
            return None
        poster = data.get("poster_path")
        return {
            "tmdb_id": data.get("id"),
            "trama": (data.get("overview") or "").strip() or None,
            "locandina_url": f"{IMAGE}{poster}" if poster else None,
            "titolo": data.get("title") or data.get("name"),
            "generi": [g["name"] for g in data.get("genres", []) if g.get("name")],
            "durata_min": data.get("runtime") or None,
        }
