# Reddit Pain Scanner

Lokální nástroj pro sběr pain signals z Reddit komunit content creatorů.

## Požadavky

- Python 3.8+
- Reddit účet

## Instalace (jednorázová)

```bash
pip install praw
```

## Nastavení Reddit API (jednorázové, 3 minuty)

1. Jdi na https://www.reddit.com/prefs/apps
2. Klikni **"create another app"** → vyber **"script"**
3. Vyplň:
   - Name: `PainScanner`
   - Redirect URI: `http://localhost:8080`
4. Klikni **Create app**
5. Zkopíruj:
   - **client_id** = řádek pod názvem aplikace (krátký kód)
   - **client_secret** = secret

## První spuštění

```bash
python scanner.py
```

Při prvním spuštění se vytvoří `config.json`. Otevři ho a vyplň credentials:

```json
{
  "reddit": {
    "client_id":     "TVŮJ_CLIENT_ID",
    "client_secret": "TVŮJ_CLIENT_SECRET",
    "user_agent":    "PainScanner/1.0 by TVŮJ_REDDIT_USERNAME"
  },
  ...
}
```

Pak spusť znovu:

```bash
python scanner.py
```

## Výstup

Otevři `report.html` v prohlížeči.

## Přizpůsobení

V `config.json` můžeš:
- Přidat/odebrat **subreddits**
- Přidat vlastní **pain_keywords**
- Změnit počet scanovaných postů (`posts_per_subreddit`)

## Vlastní output soubor

```bash
python scanner.py --output muj_report_2024-03.html
```

## Jak číst report

- **Pain score** = čím vyšší, tím silnější signál bolesti
- **HIGH** (červená) = prioritní, přečíst jako první
- **Zvýrazněný text** = nalezené klíčové slovo
- Klik na titulek = otevře originální Reddit post
# scanner
