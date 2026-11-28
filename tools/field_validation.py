"""Scalar storage boundaries shared by writers and data packages.

Validate before SQLite affinity can coerce values. Text limits count Unicode
code points, not UTF-8 bytes; package byte/row limits are separate.
"""
MAX_INT = 2**63-1
MAX_TIMESTAMP = 253402300799
BASE_TEXT_LIMITS = {'title':2048,'notes':10000,'manufacturer':200,
                    'model':200,'description':200,'name':200,'url':2048,'source':100}


def valid_int(value, low=0, high=MAX_INT):
    return type(value) is int and low <= value <= high


def checked_text(value, limit, *, allow_blank=False):
    if (not isinstance(value,str) or len(value)>limit or '\x00' in value
            or (not allow_blank and not value.strip())):
        raise ValueError('invalid text')
    # Reject unpaired surrogates before binding to SQLite.
    value.encode('utf-8')
    return value


def stripped_text(value, limit):
    if not isinstance(value,str):
        raise ValueError('invalid text')
    return checked_text(value.strip(),limit)
