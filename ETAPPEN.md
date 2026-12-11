# Etappen von Lunch.ch – und wie man zurückspringt

| Etappe | Stand | Git-Commit auf `main` |
|---|---|---|
| **Etappe 1** | 7 echte Betriebe rund um Oerlikon/Glattbrugg (Hüppin, Ziegler, Panorama Brot, Fleischli ×2, Arnold) + 6 Beispielbetriebe | `0c212c351ca21500a8f2c505b152c8550a46f345` (Merge PR #12) |
| **Etappe 2** | +20 echte Betriebe in Zürich und Umgebung (Metzgereien, Bäckereien, Restaurants mit Mittagsmenü). Ihr Menü wird verlinkt, noch nicht ausgelesen. | Merge dieses Pull Requests |

## Zurück auf Etappe 1 – drei Wege

**1. Am einfachsten (GitHub-Webseite):** Den Pull Request «Etappe 2» öffnen → ganz unten **«Revert»** klicken →
es entsteht ein neuer Pull Request, der alle Änderungen von Etappe 2 rückgängig macht → **«Merge»**.
Nach 1–2 Minuten zeigt lunch.ch wieder den Stand von Etappe 1. Etappe 2 bleibt in der Geschichte erhalten
und kann jederzeit wieder eingespielt werden (den Revert-PR seinerseits «reverten»).

**2. Mit Claude:** einfach schreiben «Setz lunch.ch auf Etappe 1 zurück».

**3. Von Hand (Terminal):**

```bash
git checkout main && git pull
git revert -m 1 <Merge-Commit von Etappe 2>
git push
```

## Markierung «etappe-1» setzen (einmalig, 1 Minute)

Claude darf von seiner Umgebung aus keine Git-Tags hochladen. Damit der Stand auch als Name sichtbar ist:
GitHub → **Releases** → **Draft a new release** → bei «Choose a tag» `etappe-1` eintippen →
«Target» auf den Commit `0c212c3` stellen → **Publish release**.
Oder im Terminal: `git tag etappe-1 0c212c3 && git push origin etappe-1`.
