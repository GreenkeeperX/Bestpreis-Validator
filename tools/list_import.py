"""Bounded local list import; never fetch or execute imported content."""
import csv
import io
import json
import re
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import PurePath

from source_links import checked_url
from portal_links import PORTALS, portal_url

LIMIT = 2000
MAX_FILE = 1000000
FORM_FIELDS = {'csrf','source','mode','target_id','target_revision','file'}


class ImportInputError(ValueError):
    """Only fixed, non-private messages may be rendered in HTTP responses."""


def read_upload(content_type, body):
    if not content_type or len(content_type)>250 or '\r' in content_type or '\n' in content_type:
        raise ImportInputError('Ungültiger Datei-Upload.')
    msg=BytesParser(policy=policy.default).parsebytes(
        b'Content-Type: '+content_type.encode('ascii')+b'\r\nMIME-Version: 1.0\r\n\r\n'+body)
    if msg.defects or msg.get_content_type()!='multipart/form-data' or not msg.is_multipart():
        raise ImportInputError('Ungültiger Datei-Upload.')
    fields={}
    data=None
    suffix=None
    for part in msg.iter_parts():
        if part.defects or part.is_multipart() or part.get_content_disposition()!='form-data' or part.get('Content-Transfer-Encoding') is not None:
            raise ImportInputError('Ungültiger Datei-Upload.')
        name=part.get_param('name',header='content-disposition')
        if name not in FORM_FIELDS or name in fields or (name=='file' and data is not None):
            raise ImportInputError('Unbekannte oder doppelte Upload-Felder.')
        payload=part.get_payload(decode=True)
        if payload is None:
            raise ImportInputError('Ungültiger Datei-Upload.')
        if name=='file':
            filename=part.get_filename()
            if not filename or not 0<len(payload)<=MAX_FILE:
                raise ImportInputError('Datei fehlt oder überschreitet 1.000.000 Bytes.')
            suffix=PurePath(filename).suffix.lower()
            data=payload
        else:
            if part.get_filename() is not None or len(payload)>1024:
                raise ImportInputError('Ungültiges Upload-Feld.')
            fields[name]=payload.decode('utf-8')
    if data is None or suffix not in ('.txt','.csv','.json','.html','.htm'):
        raise ImportInputError('Erlaubte Dateien: TXT, CSV, JSON, HTML/HTM.')
    if not {'csrf','source','mode'} <= fields.keys() or ('target_id' in fields)!=('target_revision' in fields):
        raise ImportInputError('Upload-Felder fehlen.')
    formats={'.txt':'urls','.csv':'csv','.json':'json','.html':'bookmarks','.htm':'bookmarks'}
    mode=fields['mode']
    if suffix in ('.html','.htm') and mode.startswith('portal_') and mode[7:] in PORTALS:
        pass
    elif mode in ('auto',formats[suffix]):
        fields['mode']=formats[suffix]
    else:
        raise ImportInputError('Dateiendung und gewähltes Format passen nicht zusammen.')
    fields['raw']=data.decode('utf-8-sig')
    return fields


class Bookmarks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows=[]
        self.current=None
        self.inert=[]
        self.declared=False

    def handle_decl(self, decl):
        if decl.upper()=='DOCTYPE NETSCAPE-BOOKMARK-FILE-1':
            self.declared=True

    def handle_starttag(self, tag, attrs):
        if tag in ('script','style','template','noscript'):
            self.inert.append(tag)
        if self.inert or tag!='a':
            return
        if self.current is not None:
            raise ImportInputError('Ungültige Lesezeichenstruktur.')
        urls=[v for k,v in attrs if k=='href']
        self.current=(urls[0] if len(urls)==1 else None,[])

    def handle_data(self, data):
        if self.current is not None and not self.inert:
            self.current[1].append(data)

    def handle_endtag(self, tag):
        if self.inert:
            if tag==self.inert[-1]:
                self.inert.pop()
            return
        if tag=='a' and self.current is not None:
            url,title=self.current
            self.rows.append((url,''.join(title)))
            self.current=None
            if len(self.rows)>LIMIT:
                raise ImportInputError('Höchstens 2.000 Listeneinträge pro Import; Datei zuvor aufteilen.')


def unique_object(pairs):
    result={}
    for k,v in pairs:
        if k in result:
            raise ImportInputError('Doppelte JSON-Felder sind nicht erlaubt.')
        result[k]=v
    return result


from field_validation import BASE_TEXT_LIMITS, checked_text


def parse_list(raw, mode, source):
    """Return validated rows and visible counters. Strict except unsupported bookmark links."""
    try:
        if not isinstance(source,str) or not isinstance(raw,str):
            raise ValueError('invalid input type')
        source=checked_text(source.strip(),BASE_TEXT_LIMITS['source'])
        if len(raw.encode('utf-8'))>MAX_FILE:
            raise ValueError('input size')
    except ValueError:
        raise ImportInputError('Quelle fehlt oder Eingabe überschreitet 1.000.000 Bytes.') from None
    raw=raw.lstrip('\ufeff')
    if mode=='csv':
        # Both German spreadsheet semicolon and standard comma delimiters.
        header=raw.splitlines()[0] if raw.splitlines() else ''
        delimiter=';' if ';' in header and ',' not in header else ','
        reader=csv.DictReader(io.StringIO(raw),delimiter=delimiter,strict=True)
        if not reader.fieldnames or set(reader.fieldnames) not in ({'url'},{'title','url'}) or len(reader.fieldnames)!=len(set(reader.fieldnames)):
            raise ImportInputError('CSV benötigt Kopfzeile url oder title,url (auch Semikolon).')
        rows=[]
        for r in reader:
            if None in r or r.get('url') is None or any(v is None for v in r.values()):
                raise ImportInputError('Ungültige CSV-Zeile.')
            rows.append((r['url'],r.get('title') or ''))
            if len(rows)>LIMIT:
                raise ImportInputError('Höchstens 2.000 Listeneinträge pro Import; Datei zuvor aufteilen.')
    elif mode=='urls':
        rows=[(line,'') for line in raw.splitlines() if line.strip()]
    elif mode=='json':
        try:
            parsed=json.loads(raw,object_pairs_hook=unique_object)
        except (json.JSONDecodeError,RecursionError):
            raise ImportInputError('Ungültiges JSON-Listenformat.') from None
        if not isinstance(parsed,list):
            raise ImportInputError('JSON benötigt eine Liste aus Objekten mit url und optional title.')
        rows=[]
        for r in parsed:
            if not isinstance(r,dict) or set(r) not in ({'url'},{'url','title'}) or any(not isinstance(v,str) for v in r.values()):
                raise ImportInputError('JSON benötigt eine Liste aus Objekten mit url und optional title.')
            rows.append((r['url'],r.get('title','')))
    elif mode=='bookmarks' or (mode.startswith('portal_') and mode[7:] in PORTALS):
        parser=Bookmarks()
        parser.feed(raw)
        parser.close()
        if (mode=='bookmarks' and not parser.declared) or parser.current is not None or parser.inert:
            raise ImportInputError('Ungültiger HTML-Ausschnitt oder Lesezeichenexport.')
        rows=parser.rows
    else:
        raise ImportInputError('Unbekanntes Importformat.')
    if not 1<=len(rows)<=LIMIT:
        raise ImportInputError('1 bis 2.000 Listeneinträge pro Import; größere Dateien zuvor aufteilen.')
    result=[]
    seen=set()
    rejected=duplicates=0
    for url,title in rows:
        if mode.startswith('portal_'):
            url=portal_url(url,mode[7:])
            if url is None:
                rejected+=1
                continue
        else:
            try:
                url=checked_url(url or '')
            except ValueError:
                if mode!='bookmarks':
                    raise ImportInputError('Ungültige HTTP(S)-URL; Import abgebrochen.') from None
                rejected+=1
                continue
        title=title.strip() or url
        try:
            checked_text(title,BASE_TEXT_LIMITS['title'])
        except ValueError:
            raise ImportInputError('Ungültiger oder zu langer Titel.') from None
        if url in seen:
            duplicates+=1
            continue
        result.append((url,title,source))
        seen.add(url)
    if not result:
        raise ImportInputError('Keine gültigen HTTP(S)-Links in der Liste.')
    return result, {'total':len(rows),'rejected':rejected,'duplicates':duplicates}
