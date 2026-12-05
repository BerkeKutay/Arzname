"""The status a document carries while it moves through the pipeline (CLAUDE.md section 5).

new -> downloaded -> parsed -> extracted -> verified, and "needs manual review" from any
unfinished step. The pipeline can crash and continue from the stored status.
"""

from enum import StrEnum


class Durum(StrEnum):
    YENI = "yeni"
    INDIRILDI = "indirildi"
    AYRISTIRILDI = "ayristirildi"
    CIKARILDI = "cikarildi"
    DOGRULANDI = "dogrulandi"
    ELLE_BAKILACAK = "elle_bakilacak"


_ORDER = (Durum.YENI, Durum.INDIRILDI, Durum.AYRISTIRILDI, Durum.CIKARILDI, Durum.DOGRULANDI)


def can_move(source: Durum, target: Durum) -> bool:
    """One step forward, or to manual review from any step that is not finished."""
    if source in (Durum.DOGRULANDI, Durum.ELLE_BAKILACAK):
        return False
    if target is Durum.ELLE_BAKILACAK:
        return True
    return target in _ORDER and _ORDER.index(target) == _ORDER.index(source) + 1
