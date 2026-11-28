"""Local-only experimental web UI and URL/CSV import. No outbound requests."""
import argparse
import csv
import re
import secrets
import sqlite3
import shutil
import threading
import time
from contextlib import closing
from datetime import datetime, timezone
from web_http import BoundedHTTPServer, LocalHTTPHandler, FormRequestError, MAX_BODY, MAX_QUERY_FIELDS, MAX_CONNECTIONS, MAX_IMPORT_BODY
from pathlib import Path
from web_get import handle_get
from web_post import handle_post, IMPORT_PAGE
from web_state import ServerState
from urllib.parse import parse_qs, urlsplit, urlencode

from store_v2 import update_wish
from web_schema import open_web_db
from source_registry import SOURCES, check_source, sample_summary
from web_common import esc, price_input, price_text, options, page, money, source_link, signed_money, INTENTS, RESEARCH
from web_prices import price_panel, variant_manage_page, offer_manage_page, price_history_page, observation_changes_page
from web_purchases import purchase_record_table, purchase_history_panel, purchase_history_page, purchase_changes_page
from web_planning import planning_panel, planning_page, planning_summary_page, budget_page
from web_settings import backup_panel, package_panel, settings_panel
from web_organization import org_options, organization_panel, organization_manager, group_panel, bulk_org_selection, bulk_org_form, bulk_org_preview_page
from web_import import browser_export_panel, import_form, preview_page, journal_panel, import_detail, result_page
from web_wishes import wish_form, decision_panel, correction_form, correction_history, WISH_COLUMNS, selected_columns, columns_panel, saved_views_panel, wish_page_details, wish_table, wish_table_rows
from wish_store import add_wish
from field_validation import BASE_TEXT_LIMITS, checked_text, stripped_text
from source_links import checked_url, plan_import, import_rows, import_conflict
from list_import import parse_list, read_upload, ImportInputError
from portal_links import product_key, key_label
from browser_export import bookmarklet
from collections import Counter
from itertools import groupby
import import_journal as journal
import source_corrections as corrections
import managed_backups as backups
import data_packages as packages
import organization as org
import review_reminders as reminders
import saved_views as views
import purchase_planning as planning
import personal_budgets as budgets
import purchase_history as purchases
from wish_lifecycle import list_wishes, decide, set_priority, STATES, PRIORITIES, ACTIONS
from manual_prices import add_alternative, add_offer, record, overview, history, CONDITIONS, AVAILABILITY, reached_targets, change_observation, observation_changes, OFFER_STATES, offer_changes, offer_revision, change_offer_state, replace_offer, variant_revision, variant_changes, change_variant, replace_variant

LIMIT = 100


def parse_import(raw, mode, source):
    # Keep the existing test/CLI-facing helper compatible.
    return parse_list(raw,mode,source)[0]


def make_server(path,port=0,*,max_connections=MAX_CONNECTIONS):
    state=ServerState(path)

    class Handler(LocalHTTPHandler):
        def guarded(self,action):
            try:
                self.check_request_boundary()
            except FormRequestError as error:
                self.close_connection=True
                return self.reply(str(error),error.status)
            return action()

        def do_GET(self):
            return self.guarded(lambda: handle_get(self,state.path,state.token))

        def do_POST(self):
            return self.guarded(lambda: handle_post(self,state))

    return BoundedHTTPServer(('127.0.0.1',port),Handler,max_connections=max_connections)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',type=Path,default=Path('data/web-preview.sqlite'))
    p.add_argument('--port',type=int,default=8788)
    args=p.parse_args()
    args.db.parent.mkdir(parents=True,exist_ok=True)
    with closing(open_web_db(args.db)):
        pass
    with make_server(args.db,args.port) as server:
        print(f'Bestpreis-Validator: http://127.0.0.1:{server.server_port}',flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__=='__main__':
    main()
