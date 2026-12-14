# Fremdprojekte: was die Kaufzentrale übernimmt

Einmalige Durchsicht am 13.12.2026 von 42 Preistrackern, Parsern, Abgleich-Werkzeugen, Wunschlisten und eigenen
Projekten. Übernommen werden nur Ideen, kein Code; die Kaufzentrale bleibt bei der Python-Standardbibliothek.

## In 0.3 umgesetzt

| Baustein | Vorbild |
|---|---|
| Nur öffentliche Adressen abrufen, auch nach Weiterleitungen | tet0r/price-tracker (netguard), eShopKompass |
| Abstand je Shop, andere Shops laufen dazwischen | bernalli/price-tracker-bot (domain_spacing) |
| Retry-After beachten | price-tracker-bot, tet0r/price-tracker |
| Ruhezeit in Stufen nach Fehlern, 24 Stunden bei Sperre | price-tracker-bot (Quarantäne), eShopKompass |
| Prüfseiten (Captcha, Browserprüfung) als Sperre erkennen | PriceStalker (detection), tet0r/price-tracker |
| Mehrere Leser mit Herkunft (JSON-LD, Microdata, Meta, Muster) | andrewschultzw/price-tracker, PriceGhost, Kydenius/pricetracker, sonoyumi/price-tracker |
| Preis gehört zum Produkt der Seite; Umleitung auf ein anderes Produkt ist kein Treffer | price-tracker-bot (anchoring, identity) |
| Streich-, UVP- und Mitgliederpreise auslassen | tet0r/price-tracker, PriceStalker |
| Von Hand bestätigter Leser als Anker | PriceStalker (preferred method) |
| Ausreißer gegenüber dem letzten Preis als Vorschlag | price-tracker-bot (outlier), PriceStalker (needs review) |
| Lieferbarkeit aus schema.org, Texte nur als Hinweis | changedetection.io, PriceBuddy |
| Quellenstatus mit letztem Versuch und letztem Erfolg, Verbindungstest | eShopKompass, Buch-Radar, PriceStalker, PriceGrabber |
| Erfundene Beispielseiten als Tests | rahman-io/price-tracker, scrapinghub/product-extraction-benchmark |

## Für später

Benachrichtigung über ntfy, Gotify oder Webhook und ein Mindestabstand für Meldungen (andrewschultzw, PriceBuddy,
price-tracker-bot); Tiefstpreise über 30 und 90 Tage, Zielpreis-Vorschlag und Wochenübersicht (andrewschultzw);
Versandregeln je Shop und Preis je Einheit (PriceBuddy); Teilen vom Handy (andrewschultzw, Munus); Suche nach EAN bei
Vergleichsseiten (Don-Monteverdi/price-scraper); Abgleich gleicher Produkte über EAN, Modellnummer und Titel als
Hinweis (Zarenk/product-matcher, alex-hahn/catalog-forge); Bedenkzeit vor dem Kauf (armanckeser/wishlist);
Warenkorb über mehrere Shops (Price Scout); Produktsuche über eine eigene SearXNG-Instanz.

## Bewusst nicht

- Tarnbrowser, wechselnde Kennungen und jede Umgehung von Sperren.
- Headless-Browser für JavaScript-Seiten: dafür ist das Lesezeichen da.
- KI zum Auslesen oder Entscheiden: unklare Fälle entscheidet der Mensch.
- Shop-Regeln als ausführbarer Code (eval).
- Mehrbenutzer, Teilen, Geschenke reservieren, Geburtstage.
- Fremde Bibliotheken (extruct, price-parser, RapidFuzz, Dedupe): ihre Ideen leisten html.parser, `geld.py` und difflib.
- Wechselkurse: verglichen wird in Euro.

Zwei Kandidaten (aloglu/centsible, furey/price-tracker) waren nicht mehr abrufbar.
