import re
from datetime import date, datetime

_NUM = re.compile(r"\d+")
_DATE_SEPARATED = re.compile(r"^\s*(\d{1,4})[./_-](\d{1,2})[./_-](\d{1,4})\s*$")

def _timestamp_key(value):
    # GOG exports YYYYMMDDHHMM[SS], sometimes followed by '(release-56)'.
    # Validate every field: a long numeric build is not automatically a date.
    match = re.match(r'^\s*(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})?(?=$|[\s(])', str(value or ''))
    if not match:return None
    parts = tuple(int(x or 0) for x in match.groups())
    if not 1980 <= parts[0] <= 2100:return None
    try:datetime(*parts)
    except ValueError:return None
    return parts

def _calendar_date_like(value):
    """True for obvious calendar dates accidentally exported as a version.

    Hydra/source metadata sometimes leaks DDMMYYYY/YYMMYYYY-style publication
    dates into the version slot.  Treating 23032020 as a numeric version makes it
    outrank a real build such as 440.853.  Only reject values that form an actual
    plausible calendar date; ordinary large build numbers remain comparable.
    """
    raw=str(value or '').strip()
    if not raw:return False
    if _timestamp_key(raw) is not None:return True
    candidates=[]
    if raw.isdigit() and len(raw)==8:
        # DDMMYYYY and YYYYMMDD are both common feed mistakes.
        candidates.extend([(int(raw[4:8]),int(raw[2:4]),int(raw[0:2])),
                           (int(raw[0:4]),int(raw[4:6]),int(raw[6:8]))])
    else:
        m=_DATE_SEPARATED.match(raw)
        if m:
            a,b,c=(int(x) for x in m.groups())
            if len(m.group(1))==4:candidates.append((a,b,c))
            if len(m.group(3))==4:candidates.append((c,b,a))
    for y,m,d in candidates:
        if not (1980 <= y <= 2100):continue
        try:date(y,m,d);return True
        except ValueError:pass
    return False

def version_key(value):
    """Return a conservative numeric key for game release versions.

    We intentionally compare only versions that contain digits.  This handles
    1.0 -> 1.1, 1.10 > 1.9 and release strings such as "build 23222834" while
    refusing to invent an ordering for labels such as "latest".
    """
    if _calendar_date_like(value):return None
    nums = [int(x) for x in _NUM.findall(str(value or ''))]
    return tuple(nums) if nums else None

_PRE_RELEASE=re.compile(r'(?i)(?:^|[\s._-])(alpha|beta|pre(?:view|release)?|rc|early[\s._-]?access|demo)(?:[\s._-]*\d+)?\b')


def _calendar_key(value):
    """Calendar fields for a date/timestamp version, else None."""
    raw=str(value or '').strip()
    timestamp = _timestamp_key(raw)
    if timestamp is not None:return timestamp
    if not _calendar_date_like(raw):return None
    if raw.isdigit() and len(raw)==8:
        for y,m,d in ((int(raw[0:4]),int(raw[4:6]),int(raw[6:8])),(int(raw[4:8]),int(raw[2:4]),int(raw[0:2]))):
            try:date(y,m,d);return (y,m,d)
            except ValueError:pass
        return None
    mm=_DATE_SEPARATED.match(raw)
    if not mm:return None
    a,b,c=(int(x) for x in mm.groups())
    for y,m,d in (((a,b,c),) if len(mm.group(1))==4 else ((c,b,a),)):
        try:date(y,m,d);return (y,m,d)
        except ValueError:pass
    return None


_OTHER_NAMES = re.compile(r'\s+/\s+')


def _first_name(value):
    """A release may name its version, then other names for it after « / » (« 483.970 (menu) / build 26422872 (SteamDB) »):
    only the first one is the version. A date written with slashes (2024/10/02) has no spaces around them and stays whole."""
    raw = str(value or '')
    return _OTHER_NAMES.split(raw, 1)[0] if _OTHER_NAMES.search(raw) else value


def compare_versions(a,b):
    a,b=_first_name(a),_first_name(b)
    # Steam Build IDs and dotted publisher versions are distinct number spaces.
    # A larger Steam build number is not evidence that 461.691 is outdated.
    build=lambda v: bool(re.match(r'^\s*(?:build|bld)\s*[:#v-]?\s*\d',str(v or ''),re.I))
    dotted=lambda v: bool(re.search(r'\d+\.\d+',str(v or '')))
    if (build(a) and dotted(b)) or (build(b) and dotted(a)):return None
    # Two calendar versions (2024.10.02 vs 2024.9.30) are ordered as dates;
    # a calendar value is still never compared with a real version number.
    ca,cb=_calendar_key(a),_calendar_key(b)
    if ca is not None and cb is not None:
        ca, cb = ca + (0,) * (6-len(ca)), cb + (0,) * (6-len(cb))
        return (ca>cb)-(ca<cb)
    ma,mb=_PRE_RELEASE.search(str(a or '')),_PRE_RELEASE.search(str(b or ''))
    # The pre-release number (« RC2 ») is not part of the release number itself.
    ka=version_key(_PRE_RELEASE.sub(' ',str(a or '')) if ma else a)
    kb=version_key(_PRE_RELEASE.sub(' ',str(b or '')) if mb else b)
    if ka is None or kb is None:return None
    n=max(len(ka),len(kb));aa=ka+(0,)*(n-len(ka));bb=kb+(0,)*(n-len(kb))
    if aa==bb and (ma or mb):
        # 1.0.0-beta < 1.0.0 < … (the final release is newer; an earlier version said « equal »,
        # or ranked « 1.0.0 RC2 » above 1.0.0 because the 2 joined the version number).
        if bool(ma)!=bool(mb):return -1 if ma else 1
        order={'alpha':0,'early':1,'demo':1,'beta':2,'pre':3,'preview':3,'prerelease':3,'rc':4}
        ra=order.get(ma.group(1).casefold().split()[0].split('-')[0].split('_')[0].split('.')[0],2)
        rb=order.get(mb.group(1).casefold().split()[0].split('-')[0].split('_')[0].split('.')[0],2)
        if ra!=rb:return (ra>rb)-(ra<rb)
        na=[int(x) for x in re.findall(r'\d+',ma.group(0))];nb=[int(x) for x in re.findall(r'\d+',mb.group(0))]
        return (na>nb)-(na<nb)
    return (aa>bb)-(aa<bb)

def newer(candidate, installed):
    c=compare_versions(candidate,installed)
    return c is not None and c>0

def newest_source(sources, installed_version=''):
    """Return the newest trustworthy release.

    Ordinary semantic/build versions always outrank calendar-like values when a
    feed mixes both families: a date in the version field is commonly metadata
    leakage (the original Forza/23032020 bug).  Calendar versions are ranked only
    when the candidate set itself is calendar-based.
    """
    normal=[];calendar=[]
    for s in sources or []:
        v=str(s.get('version') or '').strip()
        if not v:continue
        k=version_key(v); cal=_calendar_key(v)
        if k is None and cal is None:continue
        if installed_version:
            c=compare_versions(v,installed_version)
            if c is None or c <= 0:continue
        row=(str(s.get('upload_date') or ''),s)
        (calendar if cal is not None else normal).append(row)
    rows=normal or calendar
    if not rows:return None
    import functools
    def cmp(x,y):
        vx=str(x[1].get('version') or '');vy=str(y[1].get('version') or '')
        c=compare_versions(vx,vy)
        return (c if c is not None else 0) or ((x[0]>y[0])-(x[0]<y[0]))
    rows.sort(key=functools.cmp_to_key(cmp),reverse=True)
    return rows[0][1]

