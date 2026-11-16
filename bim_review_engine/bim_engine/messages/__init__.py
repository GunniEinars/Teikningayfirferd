"""Bilingual message catalogue (EV-15B). See ``core`` and docs/EV-15B_BILINGUAL_ENGINE_TEXT_DESIGN.md.

Every catalogue module is imported STATICALLY below, so that (a) any process that renders a
stored message (the review-contract, report and assistant commands run as separate processes)
has every key registered, and (b) the frozen engine bundle contains the modules. Adding a
``cat_*.py`` file without listing it here fails ``tests/test_ev15b0_catalogue_integrity.py``.
"""
from .core import (  # noqa: F401
    CATALOG_VERSION,
    DEFAULT_LOCALE,
    LOCALES,
    MessageError,
    Msg,
    MsgFactory,
    define,
    from_json,
    join,
    known,
    locale_pair,
    normalize_locale,
    registry_keys,
    remember,
    template_pair,
    text_sha256,
    untranslated,
)
from .store import EnglishResolver, flush_pending, lookup  # noqa: F401

# -- catalogue modules (register their keys on import) -------------------------
from . import glossary  # noqa: F401,E402
from . import cat_native_comparison  # noqa: F401,E402
from . import cat_rules  # noqa: F401,E402
from . import cat_level_consistency  # noqa: F401,E402
from . import cat_duplicate_dimension  # noqa: F401,E402
from . import cat_skill_dimension  # noqa: F401,E402
from . import cat_project_property  # noqa: F401,E402
from . import cat_opening_property  # noqa: F401,E402
from . import cat_opening_schedule  # noqa: F401,E402
from . import cat_foundation  # noqa: F401,E402
from . import cat_dimension_chain  # noqa: F401,E402
from . import cat_chain_member  # noqa: F401,E402
from . import cat_bulk_review  # noqa: F401,E402
from . import cat_drawing_set_review  # noqa: F401,E402
from . import cat_v2_materialization  # noqa: F401,E402
from . import cat_coverage  # noqa: F401,E402
from . import cat_contract  # noqa: F401,E402
from . import cat_evidence  # noqa: F401,E402
from . import cat_metadata  # noqa: F401,E402
from . import cat_adaptive  # noqa: F401,E402
from . import cat_report_limitations  # noqa: F401,E402
from . import cat_report_status  # noqa: F401,E402
from . import cat_report_comparison  # noqa: F401,E402
from . import cat_report_body  # noqa: F401,E402
from . import cat_report_cover  # noqa: F401,E402
from . import cat_report_findings  # noqa: F401,E402
from . import cat_report_presentation  # noqa: F401,E402
from . import cat_report_ai  # noqa: F401,E402
from . import cat_report_management  # noqa: F401,E402
from . import cat_assistant_core  # noqa: F401,E402
from . import cat_assistant_overview  # noqa: F401,E402
from . import cat_assistant_coverage  # noqa: F401,E402
from . import cat_assistant_findings  # noqa: F401,E402
from . import cat_assistant_comparisons  # noqa: F401,E402
from . import cat_assistant_context  # noqa: F401,E402

CATALOGUE_MODULES = (
    "glossary",
    "cat_native_comparison",
    "cat_rules",
    "cat_level_consistency",
    "cat_duplicate_dimension",
    "cat_skill_dimension",
    "cat_project_property",
    "cat_opening_property",
    "cat_opening_schedule",
    "cat_foundation",
    "cat_dimension_chain",
    "cat_chain_member",
    "cat_bulk_review",
    "cat_drawing_set_review",
    "cat_v2_materialization",
    "cat_coverage",
    "cat_contract",
    "cat_evidence",
    "cat_metadata",
    "cat_adaptive",
    "cat_report_limitations",
    "cat_report_status",
    "cat_report_comparison",
    "cat_report_body",
    "cat_report_cover",
    "cat_report_findings",
    "cat_report_presentation",
    "cat_report_ai",
    "cat_report_management",
    "cat_assistant_core",
    "cat_assistant_overview",
    "cat_assistant_coverage",
    "cat_assistant_findings",
    "cat_assistant_comparisons",
    "cat_assistant_context",
)
