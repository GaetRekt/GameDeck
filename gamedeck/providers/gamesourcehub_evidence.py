"""Optional, bounded presentation evidence accompanying a provider row."""
from .gsh_installer_hints import normalize_hints
from .gsh_presentation_evidence import presentation_evidence
from ..core.gsh_execution_context import project_execution


def source_evidence(item, artwork):
    hints=normalize_hints(item)
    meta=getattr(artwork,'metadata',{})
    return {**project_execution(item),**presentation_evidence(item),**({'installer_hints':hints} if hints else {}),**({'artwork_meta':meta} if meta else {})}
