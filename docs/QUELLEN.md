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
