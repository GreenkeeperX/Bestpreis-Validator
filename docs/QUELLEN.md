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

## Ergänzende Händler-, Deal- und Vorteilsquellen (28.11.2026)

| Quelle | Rolle | Prüfung / Grenzen |
|---|---|---|
| [Google Shopping](https://shopping.google.de/) | P1 Händlerentdeckung, ergänzende Produktsuche | [Merchant Reports API](https://developers.google.com/merchant/api/guides/reports/understand-the-market) auf Händler und eigenes Sortiment ausgerichtet, keine allgemeine Verbraucher-Such-API nachgewiesen. [Google-Suchrichtlinien](https://developers.google.com/search/docs/essentials/spam-policies) untersagen nicht genehmigte automatisierte Suchabfragen. Zuerst Suchlinks/manuelle Übernahme; [SerpApi Shopping](https://serpapi.com/google-shopping-api) optional nach Rechte-/Datenschutzprüfung. [Tarife](https://serpapi.com/pricing): 250 Suchen/Monat kostenlos, 1.000 für 25 USD/Monat laut aktueller Seite; kein Pflichtabo, harte Limits. [Google Preis-Tracking](https://support.google.com/googleshopping/answer/13971184?hl=de) listet Deutschland aktuell nicht als unterstütztes Land für diese Suchfunktion; andere Chrome-Funktionen separat prüfen. |
| [mydealz](https://www.mydealz.de/) | P1 gezielte Deal-Entdeckung, Hinweise auf Aktionen und alternative Produkte | [Deal-Alarme](https://help.mydealz.de/help/wie-werde-ich-informiert-wenn-deals-die-mich-interessieren-veroffentlicht-werden) dokumentiert; [Drittverzeichnis mit RSS-Hinweis](https://feeder.co/de/discover/716b9ef324/mydealz-de-custom) nennt /rss/new, direkter Abruf in Web-Prüfumgebung nicht zugänglich, RSS-Verfügbarkeit und Nutzungsrechte offen. Keine private fremde Feed-Adresse verwenden. [Creator-Leitfaden](https://help.mydealz.de/help/deal-leitfaden-fur-creator) trennt Cashback vom Dealpreis. [Moderation](https://help.mydealz.de/help/werden-deals-moderiert-oder-bearbeitet-c59b2732) ersetzt keinen aktuellen Händlerbeleg. |
| Corporate Benefits | P1/P2 persönliche Vorteile | [Teilnahmebedingungen einer Unternehmensplattform](https://api-gmbh.mitarbeiterangebote.de/meta/termsofuse) laut indexiertem Auszug nur für Berechtigte; direkter Abruf scheiterte, konkrete Nutzerbedingungen separat prüfen. Nur private Handeingabe oder ausdrücklich zulässiger Import, kein Zugriff auf Arbeitgeberkonten, keine Codes in Git/Logs oder öffentlichen Exporten. Keine API bestätigt. |
| [CHECK24](https://preisvergleich.check24.de/) | P2 ergänzender Preisvergleich für Sachprodukte | [Elektronik & Haushalt](https://www.check24.de/unternehmen/ueber-uns/) tatsächlich vorhanden, Händlerdaten und [Partnerportal](https://www.check24.de/partner/produktanbieter-vertrieb/) dokumentiert; keine allgemeine Verbraucher-API nachgewiesen. Erst inkrementellen Nutzen gegenüber Geizhals/Idealo/Google messen. |

Keine dieser Quellen wurde technisch integriert oder durch einen eigenen Live-Adapter getestet. Abgleich nur für aktive Vorhaben; Angebote als Kandidaten bis zur Prüfung von Identität, Versand, Zustand, Aktualität und Bedingungen.

Erster praktischer lokaler Importweg: TXT, CSV, JSON und Netscape-Lesezeichenexport werden offline geparst und über bestehende Vorschau zugeordnet (jetzt 2.000 Einträge, 1.000.000 Bytes; 100 eindeutige Links je Bestätigung). Generische Formate und lokale Portal-Linkerkennung, kein Nachweis für einen konkreten privaten Portalexport. Google Shopping und mydealz: generierte Suchlinks per Titel, keine serverseitigen Abrufe, API oder bestätigte Ergebnisse. Verbindungstests und echte Adapter weiterhin offen.

Quellenregister und erster Verbindungstest: Geizhals, Idealo, Amazon, Google, mydealz, TopCashback, Shoop, Cashback Optimizer (Alias ohne separaten Test), PAYBACK, iGraal, ShopBack, CHECK24, Keepa und Corporate Benefits registriert; HTTP-Rechte und Adapter offen. Manuelle DNS/TLS-Probe auf feste öffentliche Hosts (keine HTTP-Anfrage an Portale); HTTP HEAD ausschließlich example.com als technische Referenz. Corporate Benefits und beliebige Händler nicht für Netzprobe freigegeben. Kein Redirect, keine Cookies, keine privaten URLs. Lokale HTML-Probe prüft nur unbestätigte Extraktionskandidaten. CI verwendet simulierte Netzwerkresultate; keine tatsächliche Nutzerumgebungs-/Portalprüfung. Vor Portal-HTTP-Abruf Zugriffsbedingungen und geeignete Samples separat prüfen.

### Portal-Wunschlisten: vertiefte Dokumentationsprüfung (28.11.2026)

- Geizhals: [offizielle Wunschlistenübersicht](https://geizhals.de/wishlists), [Betreiberbeschreibung der Wunschlisten](https://blog.geizhals.at/2019/05/20/smart-shopping-mit-geizhals-teil-2/): lokale oder kontogebundene Speicherung sowie öffentliche Freigabe dokumentiert. Die öffentliche Suche liefert indexierte Listenansichten mit Artikeln/Preisangaben, aber auch Fehlerseiten. Keine privaten oder fremden Listen-IDs in Fixtures speichern, keine Freigabe eigener privater Listen verlangen. Priorität lokaler Export/ausgewählte Produktlinks; konkrete zulässige Parserprobe noch offen.
- Idealo: [Merkzettel](https://www.idealo.de/services/vorteile/merkzettel) und [Preiswecker](https://www.idealo.de/services/vorteile/preiswecker) offiziell dokumentiert; kontogebundene Funktionen. Kein bestätigter maschinenlesbarer Wunschlisten-/Preisweckerexport. Zunächst lokale Übernahme selbst ausgewählter Produktlinks; Zielpreise getrennt erfassen. Keine Cookie-/Passwortübernahme, kein direkter Kontoabruf.
- Amazon: [Betreiberbeschreibung der Wunschlisten](https://www.aboutamazon.de/news/amazon-prime-und-shopping/so-erstellst-du-amazon-wunschlisten) dokumentiert Listen und Einstellungen. [Datenauskunft](https://www.amazon.de/gp/privacycentral/dsar/preview.html) als mögliche autorisierte Exportquelle (auch [Verbraucherzentrale](https://www.verbraucherzentrale.de/wissen/digitale-welt/datenschutz/datenauskunft-so-erfahren-sie-was-unternehmen-ueber-sie-wissen-44238)); konkretes Wunschlisten-Dateiformat nicht verifiziert. Nur lokal eigene relevante Dateien auswählen, keine vollständigen Kontoarchive, Adressen, Bestellungen oder Geheimnisse einlesen. Keine öffentliche Freigabe erforderlich.
- Nächster praktischer Schritt: datensparsame lokale Browser-Übernahme ausgewählter Produktlinks (Geizhals-Produkt-ID, Idealo-Produkt-ID, Amazon-ASIN als Identitätskandidaten), anschließend Vorschau/Zuordnung; Zielpreise, Varianten, Mengen und Preise nicht aus URL allein ableiten. Echte repräsentative, bereinigte Exporte erst mit eigenen Testlisten prüfen. Die bisherige Web-Dokumentationssichtung ist kein eigener Live-Netztest und kein Nachweis eines Importadapters.

Lokale Portal-Linkprobe umgesetzt: Geizhals /…-a<ID>.html, Idealo /preisvergleich/OffersOfProduct/<ID>_….html, Amazon /dp/<ASIN> bzw. /gp/product/<ASIN> (enge Pfadvarianten); nur bekannte deutsche Hosts und HTTPS im Portalformat. Amazon-ASIN-Linkformat siehe https://partnernet.amazon.de/help/node/topic/GP38PJ6EUR6PFBEC. Keine Garantie für vollständige Portalabdeckung; synthetische Beispiele, keine echten privaten Listen geprüft. Keine Navigation, Weiterleitungen, dynamische Inhalte oder Konto-/Live-Abrufe. Offensichtliche Geheimnisparameter abweisen; keine kompletten privaten HTML-Seiten/Archive einlesen, sichtbare Vorschau prüfen. Original-URL bleibt erhalten, Kennung ist nur abgeleiteter Hinweis.

Browserexport-Prototyp für Geizhals, Idealo, Amazon: selbst ausgewählte aktuell sichtbare Produktlinks lokal als JSON-Datei, keine automatisierten Seitenaufrufe, keine Cookie-/Login-Daten, keine privaten HTML-Archive. Bekannte Trackingparameter werden entfernt, unbekannte Parameter/Fragmente abgewiesen; Selektoren nur eng freigegeben. Keine Garantie auf vollständige URL-Abdeckung oder Vermeidung aller personenbezogenen Linktitel; Nutzer prüft Datei/Vorschau. Synthetische Tests, kein direkter Portal-/Browserabnahmetest, keine Preiswecker/Zielpreise oder automatische Listensynchronisierung.

Lokales Importjournal speichert normalisierte Links/Titel/Herkunft (auch übersprungene) bis zur ausdrücklichen Entfernung des abgeschlossenen Journals; keine Original-HTML-Dateien. Keine privaten Kontoseiten, Geheimnisse oder ungeprüfte URL-Parameter importieren. Kein Live-Abruf oder neuer Portaladapter.

Einzelne Quellenbelege können lokal reversibel entfernt werden. Original-URL, Herkunft und Importzeit bleiben im Korrekturaudit, Importjournal bleibt historisch. Kein Netzwerkzugriff, keine neue Portalabdeckung. Erneuter bestätigter Import kann entfernte URLs wieder aufnehmen; keine Sperrliste für Wiederimporte.

R16 / Etappe 27.4: Eine aus einer anderen URL desselben deutschen Portals abgeleitete gleiche Kennung ist kein Identitätsnachweis. Nur bei ungelöster Quellenentfernung (gleiches Herkunftslabel oder kein weiterer aktiver Beleg der alten URL am Vorhaben) bzw. inaktivem/archiviertem Vorhaben wird ein Konflikthinweis erzeugt; keine automatische neue Anlage oder Zusammenführung in diesen Fällen. Eine ausdrücklich erneut zugeordnete exakte Herkunft darf wiederholt werden. Unterschiedliche Portale/Kennungen bleiben getrennt. Keine echten Portalexporte geprüft; indizierte Kennungen und unabhängige Produkt-/Variantenvalidierung bleiben offen.
