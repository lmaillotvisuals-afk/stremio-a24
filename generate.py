"""
Génère un addon Stremio statique listant les films A24 (source TMDB).
Output: docs/manifest.json + docs/catalog/movie/*.json
Usage: TMDB_API_KEY=xxx python generate.py
"""
import json, os, sys, time, datetime, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor

KEY = os.environ.get("TMDB_API_KEY", "").strip()
LANG = os.environ.get("LANG_TMDB", "fr-FR")
OUT = "docs"
PAGE = 100  # films par page Stremio (skip)
IMG = "https://image.tmdb.org/t/p/"


def tmdb(path, **params):
    params["language"] = LANG
    headers = {"accept": "application/json"}
    if len(KEY) > 40:                      # v4 "Read Access Token"
        headers["Authorization"] = f"Bearer {KEY}"
    else:                                   # v3 API key
        params["api_key"] = KEY
    url = f"https://api.themoviedb.org/3{path}?{urllib.parse.urlencode(params)}"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
                return json.load(r)
        except Exception as e:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def find_a24_id():
    # Cherche l'ID au lieu de le coder en dur : plus fiable
    # TMDB contient plusieurs sociétés nommées « A24 » (doublons quasi vides) :
    # on garde celle qui a le plus de films.
    forced = os.environ.get("A24_COMPANY_ID", "").strip()
    if forced:
        return int(forced)
    res = tmdb("/search/company", query="A24")["results"]
    candidates = [c for c in res if c["name"].strip().lower() == "a24"] or res[:5]
    def count(c):
        n = tmdb("/discover/movie", with_companies=c["id"])["total_results"]
        print(f"  candidat {c['id']} ({c['name']}) : {n} films")
        return n
    return max(candidates, key=count)["id"]


def all_films(company):
    films, page = [], 1
    while True:
        d = tmdb("/discover/movie", with_companies=company, page=page,
                 sort_by="primary_release_date.desc", include_adult="false")
        films += d["results"]
        if page >= d["total_pages"]:
            return films
        page += 1


def details(f):
    d = tmdb(f"/movie/{f['id']}", append_to_response="external_ids")
    imdb = d.get("imdb_id") or d.get("external_ids", {}).get("imdb_id")
    if not imdb:
        return None  # sans ID IMDb, Stremio ne trouve ni fiche ni flux
    return {
        "id": imdb,
        "type": "movie",
        "name": d.get("title") or d.get("original_title"),
        "poster": IMG + "w500" + d["poster_path"] if d.get("poster_path") else None,
        "background": IMG + "w1280" + d["backdrop_path"] if d.get("backdrop_path") else None,
        "description": d.get("overview") or None,
        "releaseInfo": (d.get("release_date") or "")[:4] or None,
        "genres": [g["name"] for g in d.get("genres", [])],
        "imdbRating": f"{d['vote_average']:.1f}" if d.get("vote_count", 0) > 20 else None,
        "runtime": f"{d['runtime']} min" if d.get("runtime") else None,
        "_date": d.get("release_date") or "9999",
    }


WIKIDATA_A24 = "Q16248298"  # fiche Wikidata de la société A24


def wikidata_imdb_ids():
    """Films produits OU distribués par A24 (TMDB ne connaît que les producteurs)."""
    q = ("SELECT DISTINCT ?imdb WHERE { ?f wdt:P750|wdt:P272 wd:%s ; wdt:P345 ?imdb ; "
         "wdt:P31/wdt:P279* wd:Q11424 . FILTER(STRSTARTS(?imdb, \"tt\")) }" % WIKIDATA_A24)
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q})
    req = urllib.request.Request(url, headers={
        "Accept": "application/sparql-results+json",
        "User-Agent": "stremio-a24-addon/1.1 (github.com)"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return {b["imdb"]["value"] for b in json.load(r)["results"]["bindings"]}
    except Exception as e:  # Wikidata en panne : on garde au moins TMDB
        print(f"  Wikidata indisponible ({e}), TMDB seul")
        return set()


def from_imdb(imdb):
    res = tmdb(f"/find/{imdb}", external_source="imdb_id").get("movie_results") or []
    return details(res[0]) if res else None


def write(path, obj):
    path = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))


def write_catalog(cid, metas):
    clean = [{k: v for k, v in m.items() if v is not None and not k.startswith("_")} for m in metas]
    for i in range(0, max(len(clean), 1), PAGE):
        chunk = {"metas": clean[i:i + PAGE]}
        write(f"catalog/movie/{cid}.json" if i == 0 else f"catalog/movie/{cid}/skip={i}.json", chunk)
        # certains clients demandent aussi skip=0
        if i == 0:
            write(f"catalog/movie/{cid}/skip=0.json", chunk)


def main():
    if not KEY:
        sys.exit("TMDB_API_KEY manquante")
    company = find_a24_id()
    print(f"A24 = TMDB company {company}")
    raw = {f["id"]: f for f in all_films(company)}.values()
    with ThreadPoolExecutor(8) as ex:
        metas = [m for m in ex.map(details, raw) if m]
        known = {m["id"] for m in metas}
        extra_ids = wikidata_imdb_ids() - known
        print(f"TMDB : {len(metas)} films, Wikidata ajoute {len(extra_ids)} films distribués")
        metas += [m for m in ex.map(from_imdb, sorted(extra_ids)) if m]
    seen, uniq = set(), []
    for m in metas:                       # dédoublonnage par ID IMDb
        if m["id"] not in seen:
            seen.add(m["id"]); uniq.append(m)

    today = datetime.date.today().isoformat()
    released = sorted([m for m in uniq if m["_date"] <= today], key=lambda m: m["_date"], reverse=True)
    upcoming = sorted([m for m in uniq if m["_date"] > today], key=lambda m: m["_date"])
    chrono = list(reversed(released))

    write_catalog("a24-recent", released)
    write_catalog("a24-upcoming", upcoming)
    write_catalog("a24-chrono", chrono)

    extra = [{"name": "skip", "isRequired": False}]
    write("manifest.json", {
        "id": "community.a24.catalog",
        "version": "1.0." + today.replace("-", ""),
        "name": "A24 Films",
        "description": f"Tous les films A24, triés et mis à jour chaque jour. "
                       f"{len(released)} sortis, {len(upcoming)} à venir. Mise à jour : {today}.",
        "resources": ["catalog"],
        "types": ["movie"],
        "idPrefixes": ["tt"],
        "catalogs": [
            {"type": "movie", "id": "a24-recent", "name": "A24 · Dernières sorties", "extra": extra},
            {"type": "movie", "id": "a24-upcoming", "name": "A24 · Prochainement", "extra": extra},
            {"type": "movie", "id": "a24-chrono", "name": "A24 · Depuis 2013", "extra": extra},
        ],
        "behaviorHints": {"configurable": False},
    })
    open(os.path.join(OUT, ".nojekyll"), "w").close()  # GitHub Pages : servir les fichiers tels quels
    print(f"OK : {len(released)} sortis, {len(upcoming)} à venir, {len(uniq)} au total")


if __name__ == "__main__":
    main()
