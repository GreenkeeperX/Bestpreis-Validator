"""POST dispatcher: Host, form and CSRF validation before any domain action."""
import csv
import sqlite3
from contextlib import closing
from web_http import FormRequestError
from web_schema import open_web_db
from web_storage_routes import PACKAGE_ROUTES, BACKUP_ROUTES, handle_package, handle_backup
from web_mutations import MUTATION_ROUTES, IMPORT_PAGE
from web_common import esc
from list_import import ImportInputError
import data_packages as packages


if set(MUTATION_ROUTES) & (PACKAGE_ROUTES | BACKUP_ROUTES) or PACKAGE_ROUTES & BACKUP_ROUTES:
    raise RuntimeError('duplicate POST route across groups')


def handle_post(self,server_state,*,authorize=None):
    path,token=server_state.path,server_state.token
    if not self.allowed():
        return self.reply('Ungültiger Host',403)
    try:
        f,fields=self.read_post_form(token,package_limit=packages.MAX_BYTES+16384)
        # Admission boundary: body/CSRF validation alone cannot authorize a
        # session revoked or expired while the client was sending the form.
        # Once admitted, the action may finish atomically even after logout.
        if authorize is not None and not authorize():
            self.auth_state=None
            return self.reply('Anmeldung erforderlich.',401)
        if self.path in PACKAGE_ROUTES:
            return handle_package(self,server_state,f)
        if self.path in BACKUP_ROUTES:
            return handle_backup(self,path,f)
        with closing(open_web_db(path)) as db:
            action=MUTATION_ROUTES.get(self.path)
            if action is not None:
                return action(self,db,server_state,f,fields)
        return self.reply('Nicht gefunden',404)
    except FormRequestError as error:
        return self.reply(str(error),error.status)
    except ImportInputError as error:
        return self.reply(esc(error),400)
    except (ValueError,KeyError,UnicodeError,csv.Error,sqlite3.Error,RecursionError,OverflowError):
        return self.reply('Eingabe ungültig oder Bearbeitungskonflikt. Bitte erneut prüfen.',400)
