# Quellenprüfung

Stand 28.11.2026. Dokumentationsprüfung, keine Live-Erfolgsbehauptung.

| Quelle | Ansatz | Status |
|---|---|---|
| Geizhals | Geteilte Wunschliste, Produkt-ID, vorhandene Angebote und Versand; Import/Preisverlauf separat prüfen | Offen |
| Idealo | Merkzettel und Preiswecker im angemeldeten Browser; kein Passworttransfer | Dienst dokumentiert, Import ungetestet |
| Amazon | Wunschliste/Preiswecker über zugängliche Ansicht oder Nutzerexport; ASIN, Variante, Verkäufer, Zustand | Offen |
| Keepa | Optionaler offizieller API-Zugang; Amazon-Historie/Angebote | Dokumentiert, Kosten/Zugang offen |
| Beliebige Händler | Schema.org Product/Offer, danach zulässige Händlerregeln; Browser nur wenn erlaubt | Offline-Probe in Entwicklung |
| mydealz | Deal-Kandidaten, Bedingungen, Laufzeit; Zielprodukt separat bestätigen | Offen |
| Suchmaschinen/SearXNG | Kandidatensuche per GTIN oder Modell, kein Suchtreffer als Preisbeleg | Offen |

Referenzen:
- https://www.idealo.de/services/vorteile/merkzettel
- https://www.idealo.de/legal/agb
- https://partner.idealo.com/partner-idealo-com/de/idealo-academy/faqs/faq-technische-anbindung (Angebotsübermittlung für Händler, keine öffentliche Verbraucher-Preis-API)
- https://keepa.com/api-docs/
- https://schema.org/Product
- https://schema.org/Offer

## Prüfvorgehen
1. Zugangsbedingungen, robots/Rate-Limits, offizielle API, mögliche Exporte und private Listen prüfen.
2. Lokale, freigegebene HTML-Fixtures mit erwarteten Ergebnissen erstellen. Keine echten Wunschlisten, Session-Cookies oder private URLs committen.
3. Je Anbieter unabhängige Test- und Validierungsfälle; EAN/MPN, exakte Variante, Zustand, Menge, Währung, Versand, Verfügbarkeit und Rabattbedingungen notieren.
4. Unbekannt/mehrdeutig, nicht verfügbar, gesperrt, veraltet und geprüft unterscheiden.
5. Preise aus AggregateOffer, UVP, Raten, Mitgliedschaft, Variantenwechsel oder nicht bestätigten Suchtreffern nicht automatisch als kaufbaren Bestpreis werten.
6. Bei 403/429/Challenge aussetzen; keine Umgehung. Nur zulässige Abrufe. Sicherheit: SSRF, Redirects, DNS, Antwortgröße, XSS, keine Geheimnisse in Logs.
7. Live-Test aus Nutzerumgebung mit kleinen, begrenzten Stichproben und ausdrücklicher Freigabe; Quellabdeckung separat von Präzision ausweisen.

## Testmatrix
Mindestens 30 Fälle je Geizhals/Idealo/Amazon, 50 andere Händler, 30 Varianten und 30 Duplikate, 20 Rabattfälle, 15 B-Ware/Gebraucht, 15 nicht verfügbar, 20 dynamisch (Überschneidungen zulässig). Für einen ersten Offline-Smoke-Test synthetische Fälle ausreichend, nicht als Qualitätsbenchmark ausgeben.

## Sparvorteile: Quellenprüfung (28.11.2026)

| Quelle | Rolle | Befund / Status |
|---|---|---|
| [TopCashback](https://www.topcashback.de/) | Primärbeleg für Cashback und dort veröffentlichte Gutscheine | Hilfe und Händlerbedingungen öffentlich auffindbar; zulässige technische Anbindung, Datenfrische und echte Extraktion offen |
| [Shoop](https://www.shoop.de/) | Primärbeleg | Web-Stichprobe mehrerer Händlerseiten zeigte Fehlermeldungen; kein nutzbarer Adapter nachgewiesen |
| [PAYBACK](https://www.payback.de/online-shopping) | Optional, Punkte und Coupons | Offizielle Beschreibung vorhanden; persönliche Coupon-Aktivierung erforderlich, wo vorgesehen; kein bestätigter Import |
| [Cashback Optimizer](https://cashback-optimizer.de/) ([alternative URL](https://kolateeprojects.gitlab.io/cashback_optimizer/)) | Vorlage und mögliche sekundäre Hinweisquelle | Öffentliche Seite gesichtet: Händlerfilter, Cashback-Vergleich, Wertgutscheine, Mitgliedervorteile, Punkte; Betreiber garantiert keine Aktualität; API, Lizenz und Nutzungsfreigabe offen |
| iGraal, ShopBack und weitere | Optionale Primärquellen | Zugriffswege, Bedingungen und Adapter offen |
| Offizielle Händler-/Herstellerseiten | Priorisierte Primärquelle für Rabattcodes, Aktionen, Hersteller-Cashback | Je Quelle und Aktion prüfen |
| mydealz | Kandidatenhinweise | Primärbeleg vor Preisberechnung erforderlich |
| Cadooz/BestChoice, Corporate Benefits, Karten- und weitere Vorteilsprogramme | Optional, persönliche Teilnahme | Nur autorisierter lokaler Import bzw. manuelle Erfassung; keine vorausgesetzte Mitgliedschaft |

Referenzen für Kombinationsregeln: https://www.topcashback.de/hilfe/kann-ich-bei-meiner-cashback-transaktion-einen-rabattcode-oder-gutscheinverwenden/ und https://www.payback.de/faq/punktesammeln-online-shopping sowie https://www.payback.de/online-shopping/so-funktionierts. TopCashback nennt nicht dort veröffentlichte Codes als Ausschlussgrund; PAYBACK warnt vor zusätzlichen Rabattcodes im Shop. Bedingungen je Händler prüfen, keine universelle Kombinationsregel ableiten.

Positivliste statt freier Gutschein-Websuche; primärer Beleg, konkrete Bedingungen, Gültigkeit und Abrufzeit verpflichtend für Berechnung. Unbelegte, unklare, abgelaufene oder veraltete Hinweise allenfalls separat zur Prüfung, nicht als bestätigte Ersparnis. Keine beliebigen Gutscheinportale oder Affiliate-Clickbait. Verbindungstest mit begrenzten, zulässigen Stichproben; keine automatischen Kontoanmeldungen, keine Cookies, kein Scraping ohne Rechteprüfung. Bisher reine Web-/Dokumentationssichtung, kein Live-Adapter, keine automatisierten Funktions- oder Kombinationstests.

Beide Adressen am 28.11.2026 per Web-Sichtung erreichbar, gleiche sichtbare Inhalte und gleiches Impressum. Die eigene Domain ist die bevorzugte Referenz; die GitLab-Pages-Adresse ist ein Alias derselben Quelle, kein unabhängiger Beleg und kein zweiter Abgleich. Betreiberhinweise zu Urheberrecht und fehlender Aktualitätsgarantie beachten; keine API oder Freigabe zur automatisierten Übernahme bestätigt.
