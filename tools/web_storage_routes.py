"""Package and backup POST routes, dispatched only after Host and CSRF checks."""
import secrets
import shutil
import sqlite3
import time
from contextlib import closing
import data_packages as packages
import managed_backups as backups
from source_registry import SOURCES
from web_schema import open_web_db
from web_common import esc

PACKAGE_ROUTES=frozenset(('/package-export','/package-preview','/package-confirm','/package-cancel'))
BACKUP_ROUTES=frozenset(('/backup-create','/backup-download','/backup-restore','/backup-test','/backup-forget'))


def handle_package(self,state,f):
    path,token=state.path,state.token
    package_lock,staged_package=state.package_lock,state.staged_package
    if not package_lock.acquire(blocking=False):
        return self.reply('Andere Paketaktion läuft bereits.',409)
    try:
        if staged_package and staged_package['deadline']<=time.monotonic():
            staged_package.clear()
        if self.path=='/package-export':
            with closing(open_web_db(path)) as db:
                raw=packages.export(db,f['kind'])
            self.send_response(200)
            self.send_header('Content-Type','application/json')
            self.send_header('Content-Disposition',f'attachment; filename="bestpreis-{f["kind"]}.json"')
            self.send_header('Content-Length',str(len(raw)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'none'; frame-ancestors 'none'")
            self.end_headers()
            try:
                self.wfile.write(raw)
            except OSError:
                pass
            return
        if self.path=='/package-preview':
            staged_package.clear()
            data=packages.decode(f['raw'],f['kind'])
            with closing(open_web_db(path)) as db:
                result=packages.preview(db,data)
            key=secrets.token_urlsafe(24)
            staged_package.update(key=key,data=data,deadline=time.monotonic()+600,result=result)
            personal=data['kind']=='personal'
            desc='Persönliche Daten in einer neuen leeren Datenbank; keine Abgleichsdaten.' if personal else 'Aktuellen Bestand kopieren und ausschließlich fehlende historische Quellenprüfungen ergänzen. Vorhandene Prüfungen bleiben erhalten.'
            body=f'<h2>Paketvorschau</h2><p>{desc}</p><p>{result["rows"]} Datensätze · {result["existing"]} bereits vorhandene Quellen (werden nicht überschrieben).</p><p>Aktive Datenbank bleibt unverändert. Die Vorschau gilt 10 Minuten.</p>'
            if result['conflicts']:
                body+='<p>Vorhandene Quellen: '+esc(', '.join(SOURCES[s].name for s in result['conflicts']))+'</p>'
            for table,rows in data['tables'].items():
                body+=f'<p>{esc(table)}: {len(rows)}</p>'
            hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="key" value="{key}">'
            return self.reply(body+f'<form method="post" action="/package-confirm">{hidden}<button>Neue Wiederherstellungskopie erstellen</button></form><form method="post" action="/package-cancel">{hidden}<button>Abbrechen</button></form>')
        if not staged_package or staged_package['deadline']<=time.monotonic() or not secrets.compare_digest(f.get('key','').encode('utf-8'),staged_package['key'].encode('ascii')):
            if staged_package and staged_package['deadline']<=time.monotonic():
                staged_package.clear()
            return self.reply('Paketvorschau abgelaufen oder bereits verwendet.',409)
        data=staged_package['data']
        if self.path=='/package-cancel':
            staged_package.clear()
            return self.reply('Paketimport abgebrochen. <a href="/settings">Einstellungen</a>')
        # Sync conflicts may have changed since preview; require fresh preview.
        with closing(open_web_db(path)) as db:
            if packages.preview(db,data)!=staged_package['result']:
                staged_package.clear()
                return self.reply('Bestand geändert. Paket erneut prüfen.',409)
        name=packages.restore(path,data,expected=staged_package['result'])
        staged_package.clear()
        return self.reply(f'<h2>Paket in separate Datei wiederhergestellt</h2><p>{esc(name)}. Aktive Datenbank unverändert. <a href="/settings">Einstellungen</a></p>')
    except backups.BusyError:
        return self.reply('Andere Sicherungsaktion läuft bereits.',409)
    except (OSError,ValueError,sqlite3.Error,KeyError,TypeError,RecursionError):
        staged_package.clear()
        return self.reply('Ungültiges, zu großes oder nicht unterstütztes Datenpaket; Wiederherstellung abgebrochen.',400)
    finally:
        package_lock.release()


def handle_backup(self,path,f):
    # No user-supplied filesystem path; selected IDs are validated in the manager.
    try:
        if self.path=='/backup-create':
            name=backups.create_backup(path)
            return self.reply(f'<h2>Sicherung erstellt</h2><p>{esc(name)}</p><a href="/settings">Einstellungen</a>')
        if self.path=='/backup-download':
            with backups.download(path,f['name']) as (stream,size):
                self.send_response(200)
                self.send_header('Content-Type','application/octet-stream')
                self.send_header('Content-Disposition',f'attachment; filename="{f["name"]}"')
                self.send_header('Content-Length',str(size))
                self.send_header('Cache-Control','no-store')
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Content-Security-Policy',"default-src 'none'; frame-ancestors 'none'")
                self.send_header('Referrer-Policy','no-referrer')
                self.end_headers()
                try:
                    shutil.copyfileobj(stream,self.wfile,length=65536)
                except OSError:
                    pass  # Interrupted download; never change the backup.
            return
        if self.path=='/backup-restore':
            name=backups.restore_copy(path,f['name'])
            return self.reply(f'<h2>Wiederhergestellte Kopie erstellt</h2><p>{esc(name)}. Aktive Datenbank unverändert.</p><a href="/settings">Einstellungen</a>')
        if self.path=='/backup-test':
            ok=backups.test_restore(path,f['name'])
            return self.reply('<h2>Wiederherstellungstest '+('bestanden' if ok else 'fehlgeschlagen')+'</h2><p>Aktive Datenbank unverändert.</p><a href="/settings">Einstellungen</a>',200 if ok else 400)
        if f.get('confirm')!='1':
            raise ValueError('confirmation missing')
        backups.forget(path,f['name'])
        return self.redirect('/settings')
    except backups.BusyError:
        return self.reply('Andere Sicherungsaktion läuft bereits.',409)
    except (OSError,ValueError,sqlite3.Error,KeyError):
        return self.reply('Sicherungsaktion abgebrochen. Bitte privaten Ordner, Dateilimit, freien Speicher und gewählte Datei prüfen. <a href="/settings">Einstellungen</a>',400)
