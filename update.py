"""Holt naechstes Spiel, letztes Ergebnis und Tabellenplatz des KSC von OpenLigaDB
und schreibt eine kleine Datei fuer das Garmin-Zifferblatt."""
import json
import os
import time
import urllib.request
from datetime import datetime

API = "https://api.openligadb.de/"
TEAM = 105
LEAGUES = {"bl1", "bl2", "bl3", "dfb"}   # private Tippligen aussortieren
SHORT = {"Kaiserslautern": "K'lautern", "Mönchengladbach": "M'gladbach", "Gladbach": "M'gladbach"}
FILE = "ksc.json"
RUNNING = int(2.5 * 3600)


def get(path):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(API + path, timeout=30) as r:
                return json.load(r)
        except Exception as e:
            print(f"Versuch {attempt + 1} fehlgeschlagen: {e}")
            time.sleep(5)
    raise SystemExit("OpenLigaDB nicht erreichbar")


def kickoff(m):
    return int(datetime.fromisoformat(m["matchDateTimeUTC"].replace("Z", "+00:00")).timestamp())


def sides(m):
    home = m["team1"]["teamId"] == TEAM
    return home, (m["team2"] if home else m["team1"])


def name(team):
    n = (team.get("shortName") or team["teamName"]).strip()
    n = SHORT.get(n, n)
    n = n.encode("latin-1", "ignore").decode("latin-1")
    return n if len(n) <= 13 else n[:12] + "."


def build(matches, now, table):
    ms = [m for m in matches if m["leagueShortcut"].lower() in LEAGUES
          and TEAM in (m["team1"]["teamId"], m["team2"]["teamId"])]
    ms.sort(key=kickoff)
    out = {}
    coming = [m for m in ms if not m["matchIsFinished"] and kickoff(m) > now - RUNNING]
    if coming:
        home, opp = sides(coming[0])
        out["n"] = {"k": kickoff(coming[0]), "o": name(opp), "h": int(home)}
    done = [m for m in ms if m["matchIsFinished"] and any(r["resultTypeID"] != 1 for r in m["matchResults"])]
    if done:
        m = done[-1]
        home, opp = sides(m)
        r = max((r for r in m["matchResults"] if r["resultTypeID"] != 1), key=lambda r: r["resultTypeID"])
        a, b = r["pointsTeam1"], r["pointsTeam2"]
        out["l"] = {"f": a if home else b, "a": b if home else a, "o": name(opp)}
    league = [m for m in ms if m["leagueShortcut"].lower() != "dfb"]
    if league:
        ref = next((m for m in league if kickoff(m) > now - RUNNING), league[-1])
        for i, row in enumerate(table(ref["leagueShortcut"], ref["leagueSeason"]), 1):
            if row["teamInfoId"] == TEAM:
                out["p"] = i
    return out


def main():
    now = int(time.time())
    new = build(get("getmatchesbyteam/Karlsruher/14/14"), now, lambda l, s: get(f"getbltable/{l}/{s}"))
    if not new:
        raise SystemExit("Keine KSC-Daten gefunden, alte Datei bleibt")
    old = json.load(open(FILE, encoding="utf-8")) if os.path.exists(FILE) else {}
    # In der Sommerpause ein Ergebnis nicht verlieren
    if "l" not in new and "l" in old:
        new["l"] = old["l"]
    t = old.pop("t", 0)
    if new == old and now - t < 7 * 86400:
        print("Keine Aenderung", new)
        return
    new["t"] = now
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(new, f, ensure_ascii=False, separators=(",", ":"))
    print("Aktualisiert", new)


if __name__ == "__main__":
    main()
