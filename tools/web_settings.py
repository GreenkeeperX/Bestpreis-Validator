"""Read-only rendering of operational settings; mutations remain in the HTTP layer."""
import shlex
from datetime import datetime, timezone

import managed_backups as backups
import review_reminders as reminders
from source_registry import SOURCES, STATUSES, diagnostic_rows
from web_common import esc, source_link


def backup_panel(path,token):
    body='<details><summary>Sicherung und Wiederherstellung</summary><p>Vollständige private SQLite-Sicherung (unverschlüsselt), einschließlich Notizen, Preise, Import- und Korrekturjournale. Nur lokal, keine fremden Dateien hochladen. Wiederherstellen erzeugt eine separate Datei; die aktive Datenbank wird nie ersetzt.</p>'
    hidden=f'<input type="hidden" name="csrf" value="{token}">'
    def action(route,label,name=None,confirm=False):
        extra='' if name is None else f'<input type="hidden" name="name" value="{esc(name)}">'
        if confirm:
            extra+='<label><input type="checkbox" name="confirm" value="1" required> Nur diese Sicherungsdatei endgültig entfernen</label>'
        return f'<form method="post" action="{route}">{hidden}{extra}<button>{label}</button></form>'
    try:
        rows,receipt,current=backups.status(path)
        parent_temporary,managed_temporary=backups.temporary_artifact_counts(path)
    except (OSError,ValueError):
        return body+'<p>Sicherungsordner nicht verfügbar oder nicht privat (0700 erforderlich).</p></details>'
    body+=action('/backup-create','Vollständige Sicherung erstellen')
    body+=f'<p>{len(rows)}/{backups.MAX_FILES} Dateien · max. 128 MiB je Datei · keine automatische Löschung.</p>'
    if parent_temporary or managed_temporary:
        body+=f'<details><summary>Temporäre Sicherungsdateien prüfen</summary><p>Datenbankordner (alle Datenbanken): {parent_temporary} · eigener Sicherungsordner: {managed_temporary}. Kann eine laufende Sicherung oder ein Überrest nach Abbruch sein. Nur bei gestoppten beteiligten Prozessen manuell prüfen; keine automatische Bereinigung.</p></details>'
    body+='<details><summary>Wiederherstellungstest (alle 30 Tage empfohlen)</summary>'
    if receipt:
        stamp=datetime.fromtimestamp(receipt['at'],timezone.utc).strftime('%d.%m.%Y %H:%M UTC')
        body+=f'<p>Letzter Test: {stamp} · {"Bestanden" if receipt["status"]=="ok" else "Fehlgeschlagen"} · {esc(receipt["backup"])}</p>'
    body+='<p>'+('Test aktuell.' if current else 'Test fällig oder noch nicht durchgeführt.')+' Manuell starten; noch keine automatische Zeitplanung. Testkopie wird anschließend entfernt.</p></details>'
    for name,size,stamp,valid in rows[:backups.MAX_FILES]:
        body+=f'<article><strong>{esc(name)}</strong>'
        if not valid:
            body+='<p>Datei ungültig oder nicht privat. Keine Aktion möglich.</p></article>'
            continue
        body+=f'<p>{size/1048576:.2f} MiB · {datetime.fromtimestamp(stamp,timezone.utc).strftime("%d.%m.%Y %H:%M UTC")}</p>'
        if name.startswith('backup-'):
            body+=action('/backup-download','Herunterladen',name)+action('/backup-restore','In separate Datei wiederherstellen',name)+action('/backup-test','Wiederherstellung testen',name)
        else:
            # No automatic switch. The shell example quotes the full local path.
            restored=backups.private_dir(path)/name
            cmd='python3 tools/web_preview.py --db '+shlex.quote(str(restored))+' --port 8789'
            body+=f'<details><summary>Wiederhergestellte Kopie öffnen (manuell)</summary><p>Nur bei Bedarf aus dem Projektordner starten:</p><code>{esc(cmd)}</code></details>'
        if name.startswith('backup-'):
            body+='<details><summary>Sicherung entfernen</summary>'+action('/backup-forget','Sicherung entfernen',name,True)+'</details>'
        else:
            body+='<p><small>Kopie nur manuell bei gestoppter Kopie entfernen; möglicherweise anderweitig geöffnet.</small></p>'
        body+='</article>'
    return body+'</details>'


def package_panel(token):
    body='<details><summary>Getrennte Datenpakete (JSON)</summary><p>Private, unverschlüsselte Dateien. Persönlich: Vorhaben, manuelle Preise, Zuordnungen und Journale. Abgleich: abgeschlossene technische Quellenprüfungen; noch keine automatischen Preise. Wiederherstellung nur in separate Datei, nie in die aktive Datenbank. Max. 4 MiB pro Paket.</p>'
    for kind,label in [('personal','Persönliche Daten'),('sync','Abgleichsdaten')]:
        hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="kind" value="{kind}">'
        body+=f'<h3>{label}</h3><form method="post" action="/package-export">{hidden}<button>JSON herunterladen</button></form>'
        body+=f'<form method="post" action="/package-preview" enctype="multipart/form-data">{hidden}<label>JSON-Datei<input type="file" name="file" accept=".json" required></label><button>Wiederherstellung prüfen</button></form>'
    return body+'</details>'


def settings_panel(db,token,path):
    rows,invalid,invalid_count=diagnostic_rows(db)
    body='<h2>Einstellungen</h2><details open><summary>Betriebsstatus und Quellen</summary><p>Keine aktiven Live-Preisadapter. Verbindungstest nur auf ausdrücklichen Klick: feste öffentliche Hosts, DNS/TLS, HTTP HEAD ausschließlich am Referenzhost example.com. Keine Wunschdaten werden übertragen. Eine Prüfung gleichzeitig, mindestens 60 Sekunden Ruhezeit je Quelle.</p>'
    if invalid_count:
        body+=f'<p>{invalid_count} ungültige historische Quellenprüfungen. Keine neuen Verbindungstests, bis der Altbestand geprüft wurde. Vollsicherung weiterhin möglich.</p>'
    body+='<div class="table-wrap"><table><thead><tr><th>Quelle</th><th>Rolle / Zugriff</th><th>Letzter Versuch</th><th>Letzter Verbindungserfolg</th><th>Test</th></tr></thead><tbody>'
    for sid,source in SOURCES.items():
        row=rows.get(sid)
        status='Historischer Datensatz ungültig' if sid in invalid else STATUSES.get(row['status'],'Unbekannt') if row else 'Nicht getestet'
        stamp=lambda v: datetime.fromtimestamp(v,timezone.utc).strftime('%d.%m.%Y %H:%M:%S UTC') if v is not None else '–'
        label=source_link(source.url,source.name) if source.url else esc(source.name)
        if source.alias:
            label+=' · '+source_link(source.alias,'Alias')
        body+=f'<tr><td>{label}</td><td>{esc(source.role)}<br><small>{esc(source.access)}</small></td><td>{esc(status)}'
        if row:
            body+=f'<br><small>{stamp(row["started_at"])} · {row["duration_ms"] if row["duration_ms"] is not None else "–"} ms'
            if row['http_status'] is not None:
                body+=f' · HTTP {row["http_status"]}'
            body+=f'<br>Frühestens erneut: {stamp(row["next_at"])}</small>'
        body+=f'</td><td>{stamp(row["last_success"]) if row else "–"}</td><td>'
        if invalid_count and source.mode!='none':
            body+='Altbestand prüfen'
        elif source.mode!='none':
            body+=f'<form method="post" action="/source-check"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="source_id" value="{sid}"><button>{"HTTP" if source.mode=="http" else "DNS/TLS"} prüfen</button></form>'
        else:
            body+='Nicht freigegeben'
        body+='</td></tr>'
    body+='</tbody></table></div><p>Verbindungserfolg ist kein Beleg für Listenimport, Preisgenauigkeit oder Nutzungsrechte. Gesicherte oder importierte Ergebnisse sind historische Prüfungen, keine aktuelle Bestätigung für dieses Gerät.</p></details>'
    body+=f'<details><summary>Lokale HTML-Extraktionsprobe</summary><p>Nur freigegebene lokale Produktseiten-Auszüge ohne private Daten einfügen. Keine Netzabfrage, kein Speichern, kein bestätigter Preis.</p><form method="post" action="/source-sample"><input type="hidden" name="csrf" value="{token}"><label>HTML<textarea name="sample" required maxlength="50000"></textarea></label><button>Extraktion prüfen</button></form></details>'
    body+=f'<details><summary>Persönliche Sichtungsfrist</summary><form method="post" action="/review-days"><input type="hidden" name="csrf" value="{token}"><label>Tage seit letzter persönlicher Sichtung<input type="number" name="days" min="1" max="3650" required value="{reminders.get_review_days(db)}"></label><button>Sichtungsfrist speichern</button></form><p>Keine automatische Benachrichtigung; ungesichtete Vorhaben bleiben sichtbar.</p></details>'
    return body+backup_panel(path,token)+package_panel(token)
