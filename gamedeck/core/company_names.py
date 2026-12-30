"""Company names cut at their « / » or their comma: « IO Interactive A/S » reached the catalogue as « IO Interactive A » and
« S », « KOEI TECMO GAMES CO., LTD. » as « KOEI TECMO GAMES CO » and « LTD »."""
import re


_FORM = re.compile(r'(?:ltd|limited|inc|incorporated|llc|corp|corporation|gmbh|plc)\.?', re.I)   # a company's legal form alone is no company


def _fold(name):
    return ''.join(re.findall(r'[^\W_]+', str(name))).casefold()


def whole_companies(names):
    """The names, each cut « … A » left out when the company is named beside it, or made whole again when its « S »
    follows. A name that ends with « A » for another reason stays."""
    rows = [name for name in names or [] if isinstance(name, str) and not _FORM.fullmatch(name.strip())]
    known = {_fold(name) for name in rows}
    out, skip = [], False
    for position, name in enumerate(rows):
        if skip:
            skip = False
            continue
        if name.endswith(' A') and len(name) > 3:
            skip = position + 1 < len(rows) and rows[position + 1].strip() == 'S'
            if _fold(name[:-2]) in known or _fold(name + '/S') in known:
                continue
            if skip:
                name += '/S'
        out.append(name)
    return out


__all__ = ['whole_companies']
