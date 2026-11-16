"""PDF comparison text in English (EV-15B-3b).

Comparison readings, side labels, duplicate-submission and grid text,
location, basis and the detail rows. Comparison wording is CLAIM-BEARING:
an advisory/type-level indication stays an indication in English (never
'confirmed', 'proves' or 'error' where the Icelandic says 'possible',
'indication' or 'not a confirmed design error').

Generated from the shared presentation contracts (Icelandic and English) for the
label sections, and written by hand for the sentences the report builds itself.
The Icelandic label templates are the shared contract's values character for
character; ``report_pdf`` still renders Icelandic labels from
``presentation_is`` (unchanged) and renders English from this catalogue.
"""
from __future__ import annotations

import re

from .core import MsgFactory, define

# -- label vocabulary mirrored from the shared presentation contract ---------
LABELS: dict[str, dict[str, MsgFactory]] = {
    'state': {
        'comparable_different': define('rcmp.state.comparable_different', is_='Mögulegur munur — krefst yfirferðar', en='Possible difference — requires review'),
        'comparable_equal': define('rcmp.state.comparable_equal', is_='Samanburði lokið — gildi samsvara', en='Comparison complete — values correspond'),
        'conflicting_source_observations': define('rcmp.state.conflicting_source_observations', is_='Misræmi í upprunagögnum — krefst yfirferðar', en='Inconsistency in source data — requires review'),
        'incomplete_or_failed': define('rcmp.state.incomplete_or_failed', is_='Ófullnægjandi eða mistókst — mat ekki lokið', en='Insufficient or failed — evaluation not complete'),
        'insufficient_evidence': define('rcmp.state.insufficient_evidence', is_='Sönnun ekki næg — mat ekki lokið', en='Evidence insufficient — evaluation not complete'),
        'model_claim_unsupported': define('rcmp.state.model_claim_unsupported', is_='Ekki sambærilegt — fullyrðing líkans studd ekki', en='Not comparable — model claim not supported'),
        'model_verdict_conflicts_with_evidence': define('rcmp.state.model_verdict_conflicts_with_evidence', is_='Niðurstaða líkans stangast á við sönnun — krefst yfirferðar', en='Model result conflicts with evidence — requires review'),
        'not_comparable': define('rcmp.state.not_comparable', is_='Ekki sambærilegt — samanburði hafnað', en='Not comparable — comparison refused'),
        'unknown': define('rcmp.state.unknown', is_='Niðurstaða óskilgreind', en='Result undefined'),
    },
    'outcome': {
        'comparable_different': define('rcmp.outcome.comparable_different', is_='Mögulegur munur', en='Possible difference'),
        'comparable_equal': define('rcmp.outcome.comparable_equal', is_='Samsvarandi gildi', en='Corresponding values'),
        'consistent': define('rcmp.outcome.consistent', is_='Samhljóða', en='Consistent'),
        'contradiction': define('rcmp.outcome.contradiction', is_='Mögulegt misræmi', en='Possible inconsistency'),
        'different': define('rcmp.outcome.different', is_='Mögulegur munur', en='Possible difference'),
        'different_comparable': define('rcmp.outcome.different_comparable', is_='Mögulegur munur', en='Possible difference'),
        'equal': define('rcmp.outcome.equal', is_='Samsvarar', en='Corresponds'),
        'equal_comparable': define('rcmp.outcome.equal_comparable', is_='Samsvarandi gildi', en='Corresponding values'),
        'evaluation_error': define('rcmp.outcome.evaluation_error', is_='Villa í mati', en='Evaluation error'),
        'insufficient': define('rcmp.outcome.insufficient', is_='Ófullnægjandi gögn', en='Insufficient data'),
        'insufficient_evidence': define('rcmp.outcome.insufficient_evidence', is_='Ófullnægjandi gögn', en='Insufficient data'),
        'model_claim_unsupported': define('rcmp.outcome.model_claim_unsupported', is_='Fullyrðing líkans studd ekki', en='Model claim not supported'),
        'not_comparable': define('rcmp.outcome.not_comparable', is_='Ekki sambærilegt', en='Not comparable'),
        'source_conflict': define('rcmp.outcome.source_conflict', is_='Misræmi í upprunagögnum', en='Inconsistency in source data'),
        'unable_to_evaluate': define('rcmp.outcome.unable_to_evaluate', is_='Ekki hægt að meta', en='Cannot be evaluated'),
        'unknown': define('rcmp.outcome.unknown', is_='Óskilgreint', en='Undefined'),
        'unresolved': define('rcmp.outcome.unresolved', is_='Óleyst', en='Unresolved'),
        'unsupported': define('rcmp.outcome.unsupported', is_='Studd ekki', en='Not supported'),
    },
    'authority': {
        'ai_supported_candidate': define('rcmp.authority.ai_supported_candidate', is_='Stuðningur gervigreindar — krefst yfirferðar', en='AI assistance — requires review'),
        'deterministic_rule': define('rcmp.authority.deterministic_rule', is_='Vélræn regla', en='Mechanical rule'),
        'no_source_evidence': define('rcmp.authority.no_source_evidence', is_='Engin heimild skráð', en='No source recorded'),
        'ocr_corroborated_candidate': define('rcmp.authority.ocr_corroborated_candidate', is_='Staðbundin OCR studd af rúmfræði og mælikvarða — krefst yfirferðar', en='Local OCR supported by geometry and scale — requires review'),
        'unspecified': define('rcmp.authority.unspecified', is_='Ótilgreind heimild', en='Unspecified authority'),
        'verified_native': define('rcmp.authority.verified_native', is_='Staðfest staðbundin textagreining', en='Confirmed local text analysis'),
    },
    'value': {
        'ai_supported_candidate': define('rcmp.value.ai_supported_candidate', is_='stuðningur gervigreindar', en='AI assistance'),
        'comparable_different': define('rcmp.value.comparable_different', is_='mögulegur munur', en='possible difference'),
        'comparable_equal': define('rcmp.value.comparable_equal', is_='samsvarandi gildi', en='corresponding values'),
        'computed': define('rcmp.value.computed', is_='reiknað', en='computed'),
        'datum': define('rcmp.value.datum', is_='viðmið skráð', en='datum recorded'),
        'declared': define('rcmp.value.declared', is_='tilgreint', en='declared'),
        'derived': define('rcmp.value.derived', is_='leitt', en='derived'),
        'different': define('rcmp.value.different', is_='mögulegur munur', en='possible difference'),
        'dimension_annotation': define('rcmp.value.dimension_annotation', is_='víddarmerking', en='dimension annotation'),
        'equal_comparable': define('rcmp.value.equal_comparable', is_='samsvarandi gildi', en='corresponding values'),
        'explicit': define('rcmp.value.explicit', is_='skráð', en='recorded'),
        'inferred': define('rcmp.value.inferred', is_='leitt', en='inferred'),
        'insufficient': define('rcmp.value.insufficient', is_='ófullnægjandi gögn', en='insufficient data'),
        'level_notation_metres': define('rcmp.value.level_notation_metres', is_='hæðarritun í metrum', en='level notation in metres'),
        'measured': define('rcmp.value.measured', is_='mælt', en='measured'),
        'measured_extent_along_annotation_axis': define('rcmp.value.measured_extent_along_annotation_axis', is_='mælt bil með merkingu', en='measured extent along annotation'),
        'measurement': define('rcmp.value.measurement', is_='mæling', en='measurement'),
        'model_localized_crop': define('rcmp.value.model_localized_crop', is_='staðbundið líkansskot', en='local model crop'),
        'native_tagged_dimension_chain': define('rcmp.value.native_tagged_dimension_chain', is_='merkt víddarkeðja úr upprunatexta', en='tagged dimension chain from source text'),
        'native_text_annotation': define('rcmp.value.native_text_annotation', is_='staðbundin textamerking', en='local text annotation'),
        'native_text_axis_span': define('rcmp.value.native_text_axis_span', is_='staðbundið bil á ás', en='local span on axis'),
        'native_text_level_annotation': define('rcmp.value.native_text_level_annotation', is_='staðbundin hæðarmerking', en='local level annotation'),
        'native_text_measurement': define('rcmp.value.native_text_measurement', is_='staðbundin mæling', en='local measurement'),
        'native_text_specification': define('rcmp.value.native_text_specification', is_='staðbundin textaskýring', en='local text specification'),
        'native_text_specification_note': define('rcmp.value.native_text_specification_note', is_='staðbundin textaskýring', en='local text specification'),
        'not_applicable': define('rcmp.value.not_applicable', is_='á ekki við', en='not applicable'),
        'not_comparable': define('rcmp.value.not_comparable', is_='ekki sambærilegt', en='not comparable'),
        'printed_mm_declaration': define('rcmp.value.printed_mm_declaration', is_='prentuð mm-yfirlýsing', en='printed mm declaration'),
        'referenced_target': define('rcmp.value.referenced_target', is_='tilgreint mark', en='specified target'),
        'same_document': define('rcmp.value.same_document', is_='sama skjal', en='same document'),
        'same_sheet': define('rcmp.value.same_sheet', is_='sama blað', en='same sheet'),
        'sheet_scale': define('rcmp.value.sheet_scale', is_='mælikvarði blaðs', en='sheet scale'),
        'span_length': define('rcmp.value.span_length', is_='bil að lengd', en='span length'),
        'unresolved': define('rcmp.value.unresolved', is_='óleyst', en='unresolved'),
        'verified_native': define('rcmp.value.verified_native', is_='staðfest staðbundið', en='confirmed locally'),
    },
    'ctype': {
        'dimension_consistency': define('rcmp.ctype.dimension_consistency', is_='Samræmi víddarmerkinga', en='Dimension annotation consistency'),
        'drawing_view_identifier': define('rcmp.ctype.drawing_view_identifier', is_='Auðkenni teikningasýnar', en='Drawing view identifier'),
        'elevation_level': define('rcmp.ctype.elevation_level', is_='Hæðarstig', en='Elevation level'),
        'numeric_measurement': define('rcmp.ctype.numeric_measurement', is_='Töluleg mæling', en='Numeric measurement'),
        'reference_target': define('rcmp.ctype.reference_target', is_='Tilvísun í mark', en='Reference target'),
        'section_detail_identifier': define('rcmp.ctype.section_detail_identifier', is_='Auðkenni sniðs eða deilis', en='Section or detail identifier'),
        'visual_observation': define('rcmp.ctype.visual_observation', is_='Sjónræn athugun', en='Visual observation'),
    },
    'direction': {
        'horizontal': define('rcmp.direction.horizontal', is_='lárétt', en='horizontal'),
        'level': define('rcmp.direction.level', is_='hæðarstig', en='level'),
        'none': define('rcmp.direction.none', is_='engin', en='none'),
        'not_applicable': define('rcmp.direction.not_applicable', is_='á ekki við', en='not applicable'),
        'unknown': define('rcmp.direction.unknown', is_='Óþekkt stefna', en='Unknown direction'),
        'vertical': define('rcmp.direction.vertical', is_='lóðrétt', en='vertical'),
    },
    'property': {
        'area': define('rcmp.property.area', is_='Flatarmál', en='Area'),
        'beam_depth': define('rcmp.property.beam_depth', is_='Dýpt bita', en='Beam depth'),
        'beam_width': define('rcmp.property.beam_width', is_='Breidd bita', en='Beam width'),
        'column_dimension': define('rcmp.property.column_dimension', is_='Súluvídd', en='Column dimension'),
        'concrete_cover': define('rcmp.property.concrete_cover', is_='Steypuhula', en='Concrete cover'),
        'count': define('rcmp.property.count', is_='Fjöldi', en='Count'),
        'cross_section_depth': define('rcmp.property.cross_section_depth', is_='Þverdýpt', en='Cross-section depth'),
        'cross_section_width': define('rcmp.property.cross_section_width', is_='Þverbreidd', en='Cross-section width'),
        'depth': define('rcmp.property.depth', is_='Dýpt', en='Depth'),
        'diameter': define('rcmp.property.diameter', is_='Þvermál', en='Diameter'),
        'dimension': define('rcmp.property.dimension', is_='Mál', en='Dimension'),
        'drawing_number': define('rcmp.property.drawing_number', is_='Teikninganúmer', en='Drawing number'),
        'duct_dimension': define('rcmp.property.duct_dimension', is_='Mál á rás', en='Duct dimension'),
        'elevation': define('rcmp.property.elevation', is_='Hæð', en='Elevation'),
        'floor_to_floor_height': define('rcmp.property.floor_to_floor_height', is_='Hæð milli hæða', en='Floor-to-floor height'),
        'footing_thickness': define('rcmp.property.footing_thickness', is_='Þykkt fótstöðu', en='Footing thickness'),
        'height': define('rcmp.property.height', is_='Hæð', en='Height'),
        'insulation_thickness': define('rcmp.property.insulation_thickness', is_='Þykkt einangrunar', en='Insulation thickness'),
        'length': define('rcmp.property.length', is_='Lengd', en='Length'),
        'level': define('rcmp.property.level', is_='Hæðarstig', en='Level'),
        'measured_extent_along_annotation_axis': define('rcmp.property.measured_extent_along_annotation_axis', is_='Mælt bil með merkingu', en='Measured extent along annotation'),
        'measurement': define('rcmp.property.measurement', is_='Mæling', en='Measurement'),
        'member_transverse_extent': define('rcmp.property.member_transverse_extent', is_='Málsett þverbreidd við prentað prófílsmerki', en='Dimensioned transverse width at a printed profile mark'),
        'pipe_diameter': define('rcmp.property.pipe_diameter', is_='Þvermál pípu', en='Pipe diameter'),
        'radius': define('rcmp.property.radius', is_='Radíus', en='Radius'),
        'referenced_target': define('rcmp.property.referenced_target', is_='Tilgreint mark', en='Specified target'),
        'reinforcement_cover': define('rcmp.property.reinforcement_cover', is_='Hula járna', en='Reinforcement cover'),
        'room_height': define('rcmp.property.room_height', is_='Hæð rýmis', en='Room height'),
        'slab_thickness': define('rcmp.property.slab_thickness', is_='Plötuþykkt', en='Slab thickness'),
        'span_length': define('rcmp.property.span_length', is_='Bil að lengd', en='Span length'),
        'thickness': define('rcmp.property.thickness', is_='Þykkt', en='Thickness'),
        'top_level': define('rcmp.property.top_level', is_='Efsta hæð', en='Top level'),
        'volume': define('rcmp.property.volume', is_='Rúmmál', en='Volume'),
        'wall_thickness': define('rcmp.property.wall_thickness', is_='Veggþykkt', en='Wall thickness'),
        'weight': define('rcmp.property.weight', is_='Þyngd', en='Weight'),
        'width': define('rcmp.property.width', is_='Breidd', en='Width'),
    },
    'note': {
        'conflictingSource': define('rcmp.note.conflictingsource', is_='Upprunagögnin gefa misvísandi mynd af sama viðfangi. Niðurstaðan er varðveitt sem ábending um misræmi í gögnum og krefst yfirferðar verkfræðings; hún er ekki staðfest hönnunarvilla.', en='The source data gives a conflicting picture of the same subject. The result is preserved as an advisory note about an inconsistency in data and requires engineering review; it is not a confirmed design error.'),
        'different': define('rcmp.note.different', is_='Mæligildin víkja frá hvoru öðru samkvæmt skráðum samanburðarforsendum. Þetta er vélræn ábending um mögulegt misræmi, ekki staðfest verkfræðileg villa, og krefst yfirferðar verkfræðings.', en='The measurements deviate from each other under the recorded comparison conditions. This is a mechanical advisory note about a possible inconsistency, not a confirmed engineering error, and requires engineering review.'),
        'differentIdentifier': define('rcmp.note.differentidentifier', is_='Skráð auðkenni eða tilvísanir víkja frá hvoru öðru samkvæmt skráðum samanburðarforsendum. Þetta er vélræn ábending um mögulegt misræmi, ekki staðfest villa, og krefst yfirferðar verkfræðings.', en='The recorded identifiers or references deviate from each other under the recorded comparison conditions. This is a mechanical advisory note about a possible inconsistency, not a confirmed error, and requires engineering review.'),
        'equal': define('rcmp.note.equal', is_='Mæligildi þessara samanburðarhæfu eiginleika samsvara samkvæmt staðfestum samanburðarforsendum. Niðurstaðan staðfestir samræmi tilgreindra mæligilda milli heimilda, en ekki réttmæti hönnunarinnar í heild.', en='The measurements of these comparable properties correspond under the confirmed comparison conditions. The result confirms agreement of the specified measurements between sources, but not the validity of the design as a whole.'),
        'equalIdentifier': define('rcmp.note.equalidentifier', is_='Skráð auðkenni eða tilvísun samsvarar samkvæmt staðfestum samanburðarforsendum. Það staðfestir ekki hönnunina í heild.', en='The recorded identifier or reference corresponds under the confirmed comparison conditions. It does not confirm the design as a whole.'),
        'incomplete': define('rcmp.note.incomplete', is_='Ekki liggja næg gögn til að ljúka matinu. Niðurstaðan er ekki jákvæð staðfesting á samræmi.', en='There is not enough data to complete the evaluation. The result is not a positive confirmation of agreement.'),
        'incompleteFailed': define('rcmp.note.incompletefailed', is_='Vinnsla var ófullnægjandi eða mistókst. Ekki er hægt að meta hvort gildin samsvara; niðurstaðan er ekki jákvæð staðfesting.', en='Processing was insufficient or failed. It cannot be evaluated whether the values correspond; the result is not a positive confirmation.'),
        'modelClaim': define('rcmp.note.modelclaim', is_='Líkan fullyrti niðurstöðu sem uppfyllti ekki skilyrði vélrænnar sönnunar. Fullyrðingin er varðveitt sem athugun en er ekki samþykktur samanburður.', en='A model asserted a result that did not meet the conditions of mechanical proof. The claim is preserved as an observation but is not an admitted comparison.'),
        'modelConflict': define('rcmp.note.modelconflict', is_='Niðurstaða líkans og vélræn sönnun stangast á. Hvor tveggja er varðveitt og málið krefst yfirferðar verkfræðings; þetta er ekki staðfest hönnunarvilla.', en='The model result and the mechanical proof conflict. Both are preserved and the matter requires engineering review; this is not a confirmed design error.'),
        'notComparable': define('rcmp.note.notcomparable', is_='Samanburður var ekki heimilaður vegna skilyrða um einingu, viðmið, auðkenni eða samanburðarsemantík. Það er hvorki samhljómur né staðfest ósamræmi.', en='A comparison was not permitted because of conditions on unit, datum, identity or comparison semantics. This is neither agreement nor confirmed inconsistency.'),
        'unknown': define('rcmp.note.unknown', is_='Niðurstaðan er ekki skilgreind í þessari útgáfu. Hún er ekki túlkuð sem samhljómur eða staðfest ósamræmi.', en='The result is not defined in this release. It is not interpreted as agreement or confirmed inconsistency.'),
        'unresolved': define('rcmp.note.unresolved', is_='Nauðsynleg gögn eða tenging liggja ekki fyrir, þannig að ekki er hægt að meta hvort gildin samsvara. Þetta er ekki jákvæð staðfesting.', en='The required data or association is not available, so it cannot be evaluated whether the values correspond. This is not a positive confirmation.'),
    },
    'groupnote': {
        'different': define('rcmp.groupnote.different', is_='Skráð gildi víkja frá hvoru öðru eða upprunagögnin gefa misvísandi mynd. Þetta er vélræn ábending sem krefst yfirferðar, ekki staðfest hönnunarvilla.', en='The recorded values deviate from each other, or the source data gives a conflicting picture. This is a mechanical advisory note requiring review, not a confirmed design error.'),
        'equal': define('rcmp.groupnote.equal', is_='Samanburði lokið með skráðum gildum sem samsvara samkvæmt staðfestum samanburðarforsendum. Það staðfestir ekki hönnunina í heild.', en='Comparison complete with recorded values that correspond under the confirmed comparison conditions. It does not confirm the design as a whole.'),
        'incomplete': define('rcmp.groupnote.incomplete', is_='Sönnun ekki næg eða vinnsla mistókst; mati er ekki lokið og niðurstaðan er ekki jákvæð staðfesting.', en='Evidence insufficient or processing failed; the evaluation is not complete and the result is not a positive confirmation.'),
        'notComparable': define('rcmp.groupnote.notcomparable', is_='Samanburður var ekki heimilaður vegna skilyrða um einingu, viðmið, auðkenni eða samanburðarsemantík. Það er hvorki samhljómur né staðfest ósamræmi.', en='A comparison was not permitted because of conditions on unit, datum, identity or comparison semantics. This is neither agreement nor confirmed inconsistency.'),
        'unknown': define('rcmp.groupnote.unknown', is_='Niðurstaðan er ekki skilgreind í þessari útgáfu. Hún er ekki túlkuð sem samhljómur eða staðfest ósamræmi.', en='The result is not defined in this release. It is not interpreted as agreement or confirmed inconsistency.'),
        'unresolved': define('rcmp.groupnote.unresolved', is_='Niðurstaða líkans og vélræn sönnun stangast á eða tenging liggur ekki fyrir; krefst yfirferðar verkfræðings.', en='The model result and the mechanical proof conflict, or the association is not available; requires engineering review.'),
    },
    'human': {
        'heading': define('rcmp.human.heading', is_='Takmarkanir og yfirferð verkfræðings', en='Limitations and engineering review'),
        'statement': define('rcmp.human.statement', is_='Niðurstaðan staðfestir samræmi tilgreindra skráðra gilda milli heimilda, en ekki réttmæti hönnunarinnar í heild.', en='The result confirms agreement of the specified recorded values between sources, but not the validity of the design as a whole.'),
    },
    'fallback': {
        'dimension': define('rcmp.fallback.dimension', is_='Nánari vélræn skýring er varðveitt í tæknilegri skráningu verkefnisins.', en="A more detailed mechanical explanation is preserved in the project's technical record."),
        'marker_detail_prefix': define('rcmp.fallback.marker_detail_prefix', is_='gerð', en='type'),
        'reason': define('rcmp.fallback.reason', is_='Nánari vélræn skýring er varðveitt í tæknilegri skráningu verkefnisins.', en="A more detailed mechanical explanation is preserved in the project's technical record."),
        'technical': define('rcmp.fallback.technical', is_='Tæknileg skráning', en='Technical record'),
        'unknown': define('rcmp.fallback.unknown', is_='Óþekkt', en='Unknown'),
        'unknown_comparison_type': define('rcmp.fallback.unknown_comparison_type', is_='Óþekkt samanburðartegund', en='Unknown comparison type'),
        'unknown_element': define('rcmp.fallback.unknown_element', is_='Óþekkt eining', en='Unknown element'),
        'unknown_property': define('rcmp.fallback.unknown_property', is_='Óþekktur eiginleiki', en='Unknown property'),
    },
}

HUMAN_REVIEW_HEADING = LABELS["human"]["heading"]
TECHNICAL = LABELS["fallback"]["technical"]
REASON_FALLBACK = LABELS["fallback"]["reason"]

# -- recorded engine reasons (exact matches) --------------------------------
REASON_KEYS: dict[str, MsgFactory] = {
    # consistent explicit unit
    'consistent explicit unit': define('rcmp.reason.001', is_='samræmd og skýr eining', en='consistent and explicit unit'),
    # deterministic comparison was not available or not conclusive
    'deterministic comparison was not available or not conclusive': define('rcmp.reason.002', is_='Vélrænn samanburður var ekki tiltækur eða leiddi ekki til niðurstöðu.', en='Mechanical comparison was not available or did not lead to a result.'),
    # deterministic comparison: the same element/property/direction resolves to equal values und
    'deterministic comparison: the same element/property/direction resolves to equal values under a compatible unit basis (and datum basis where applicable)': define('rcmp.reason.003', is_='Vélrænn samanburður staðfesti að sama eining, eiginleiki og stefna gefa sama gildi á samanlegum einingargrunni (og viðmiðsgrunni þar sem við á).', en='The mechanical comparison confirmed that the same element, property and direction give the same value on a comparable unit basis (and datum basis where applicable).'),
    # explicit revision on both sides
    'explicit revision on both sides': define('rcmp.reason.004', is_='skýr útgáfa á báðum hliðum', en='explicit revision on both sides'),
    # explicit unit basis on every matched property
    'explicit unit basis on every matched property': define('rcmp.reason.005', is_='skýr einingargrunnur fyrir hvern samsvaraðan eiginleika', en='explicit unit basis on every matched property'),
    # independent source property observation
    'independent source property observation': define('rcmp.reason.006', is_='sjálfstæð eiginleikaathugun úr uppruna', en='independent property observation from the source'),
    # independently supported property observation on at least one side
    'independently supported property observation on at least one side': define('rcmp.reason.007', is_='sjálfstætt studd eiginleikaathugun á að minnsta kosti annarri hlið', en='independently supported property observation on at least one side'),
    # matching explicit type-level subject signature
    'matching explicit type-level subject signature': define('rcmp.reason.008', is_='samsvarandi skýr viðfangsfyrirskrift á tegundastigi', en='matching explicit type-level subject signature'),
    # model reported a definite verdict but did not examine both sides; deterministic evidence n
    'model reported a definite verdict but did not examine both sides; deterministic evidence not honoured': define('rcmp.reason.009', is_='Líkanið gaf afdráttarlausa niðurstöðu án þess að skoða báðar hliðar; vélræn sönnun var ekki virt.', en='The model gave a definite result without examining both sides; the mechanical proof was not honoured.'),
    # no resolved relationship edge permits this comparison; the pair is refused rather than tre
    'no resolved relationship edge permits this comparison; the pair is refused rather than treated as unrelated values': define('rcmp.reason.010', is_='Engin leyst tenging heimilar þennan samanburð; parinu er hafnað í stað þess að líta á gildin sem ótengd.', en='No resolved relationship edge permits this comparison; the pair is refused rather than treating the values as unrelated.'),
    # no_admitted_same_sheet_view_pairs
    'no_admitted_same_sheet_view_pairs': define('rcmp.reason.011', is_='Engin sambykkt sýnarpör á sömu teikningu fundust; ekkert samanburðarpar var skipulagt.', en='No admitted view pairs on the same drawing were found; no comparison pair was planned.'),
    # no_cross_drawing_subject_pair
    'no_cross_drawing_subject_pair': define('rcmp.reason.012', is_='Engin prentuð tilvísun tengdi sama gildisóháða verkfræðilega viðfang milli teikninga; enginn eiginleikasamanburður var heimilaður.', en='No printed reference linked the same value-independent engineering subject between drawings; no property comparison was admitted.'),
    # no_explicit_property_evidence
    'no_explicit_property_evidence': define('rcmp.reason.013', is_='Engin skýrt prentuð hæðarmerki eða steypuhulu-fyrirmæli fundust í frumtexta.', en='No declared printed level mark or concrete-cover instruction was found in the source text.'),
    # no_pages
    'no_pages': define('rcmp.reason.014', is_='Engar blaðsíður voru tiltækar.', en='No pages were available.'),
    # no_proven_explicit_revision_pair
    'no_proven_explicit_revision_pair': define('rcmp.reason.015', is_='Ekkert staðfest, skýrt útgáfupar fannst; enginn útgáfusamanburður var gerður.', en='No confirmed, explicit revision pair was found; no revision comparison was made.'),
    # no_resolved_project_scope
    'no_resolved_project_scope': define('rcmp.reason.016', is_='Ekkert skýrt verkefnisvið kom í ljós; eiginleikar voru ekki bornir saman milli verkefna.', en='No declared project scope was established; properties were not compared between projects.'),
    # only a printed callout can establish a view-to-view reference
    'only a printed callout can establish a view-to-view reference': define('rcmp.reason.017', is_='Aðeins prentað kall getur stofnað sýn-til-sýnar tilvísun.', en='Only a printed callout can establish a view-to-view reference.'),
    # project_property_identity_conflict
    'project_property_identity_conflict': define('rcmp.reason.018', is_='Blað ber annað prentað verkefnisnúmer en meirihluti sömu teikningarafðar; það var ekki blandað í samanburðinn.', en='The sheet carries a different printed project number than the majority of the same drawing series; it was not mixed into the comparison.'),
    # project_property_incompatible
    'project_property_incompatible': define('rcmp.reason.019', is_='Ekki var hægt að bera saman skýrða eiginleika vegna ósamræmis í einingu, viðmiði eða skilyrðum.', en='The declared properties could not be compared because of inconsistent unit, datum or conditions.'),
    # project_property_page_conflict
    'project_property_page_conflict': define('rcmp.reason.020', is_='Sama skýrta eiginleikamerkið er prentað með fleiri en eitt gildi á sama blaði.', en='The same declared property mark is printed with more than one value on the same sheet.'),
    # project_property_status:failed
    'project_property_status:failed': define('rcmp.reason.021', is_='Verkefnaskýrði eiginleikasamanburðurinn mistókst; engin niðurstaða er fullyrt.', en='The project-declared property comparison failed; no result is asserted.'),
    # property units are not identical and explicit on both sides
    'property units are not identical and explicit on both sides': define('rcmp.reason.022', is_='Einingar eiginleikanna eru ekki þær sömu og skýrar á báðum hliðum.', en='The property units are not identical and explicit on both sides.'),
    # revision compatibility
    'revision compatibility': define('rcmp.reason.023', is_='samræmi útgáfa', en='revision compatibility'),
    # revision identity is not explicit on both sides
    'revision identity is not explicit on both sides': define('rcmp.reason.024', is_='Útgáfuauðkenni er ekki skýrt á báðum hliðum.', en='Revision identity is not explicit on both sides.'),
    # source and target revisions differ; revision compatibility is not established
    'source and target revisions differ; revision compatibility is not established': define('rcmp.reason.025', is_='Útgáfur upprunans og marksins víkja frá hvorri annarri; útgáfusamræmi er ekki staðfest.', en='The source and target revisions differ; revision compatibility is not established.'),
    # source and target views do not carry the same explicit engineering subject/property signat
    'source and target views do not carry the same explicit engineering subject/property signature': define('rcmp.reason.026', is_='Upprunasýn og marksýn bera ekki sama skýrta verkfræðilega viðfangs- og eiginleikafyrirskrift.', en='The source and target views do not carry the same explicit engineering subject and property signature.'),
    # source engineering subject identity
    'source engineering subject identity': define('rcmp.reason.027', is_='auðkenni verkfræðilegs viðfangs í uppruna', en='source engineering subject identity'),
    # source view identity
    'source view identity': define('rcmp.reason.028', is_='auðkenni upprunasýnar', en='source view identity'),
    # source view is not resolved; no source engineering subject can be associated with the call
    'source view is not resolved; no source engineering subject can be associated with the callout': define('rcmp.reason.029', is_='Upprunasýn er ekki leyst; ekki er hægt að tengja verkfræðilegt viðfang við kallann.', en='The source view is not resolved; no engineering subject can be associated with the callout.'),
    # target view has no source-grounded engineering subject/property
    'target view has no source-grounded engineering subject/property': define('rcmp.reason.030', is_='Marksýn hefur ekkert verkfræðilegt viðfang eða eiginleika sem er studdur uppruna', en='The target view has no engineering subject or property supported by the source'),
    # target view is not resolved
    'target view is not resolved': define('rcmp.reason.031', is_='Marksýn er ekki leyst', en='Target view is not resolved'),
    # the callout is only a view reference; the source view does not independently identify an e
    'the callout is only a view reference; the source view does not independently identify an engineering subject/property, so no property comparison is admitted': define('rcmp.reason.032', is_='Kallinn er aðeins sýnartilvísun; upprunasýnin auðkennir ekki verkfræðilegt viðfang eða eiginleika sjálfstætt, þannig að eiginleikasamanburður er ekki heimilaður.', en='The callout is only a view reference; the source view does not independently identify an engineering subject or property, so no property comparison is admitted.'),
    # the callout resolves to its own source view; no cross-view relationship exists
    'the callout resolves to its own source view; no cross-view relationship exists': define('rcmp.reason.033', is_='Kallið vísar á eigin upprunasýn; engin tengsl milli sýna eru til.', en='The callout resolves to its own source view; no cross-view relationship exists.'),
    # the matched properties do not all have an explicit printed unit basis
    'the matched properties do not all have an explicit printed unit basis': define('rcmp.reason.034', is_='Samsvöruðu eiginleikarnir hafa ekki allir skýran prentaðan einingargrunn.', en='The matched properties do not all have an explicit printed unit basis.'),
    # the matched subject is not explicitly type-level; instance identity is not established
    'the matched subject is not explicitly type-level; instance identity is not established': define('rcmp.reason.035', is_='Samsvarað viðfang er ekki skýrt á tegundastigi; auðkenni einstaks hlutar er ekki staðfest.', en='The matched subject is not explicitly at type level; instance identity is not established.'),
    # the matching subject appears only as a printed note; at least one side lacks an independen
    'the matching subject appears only as a printed note; at least one side lacks an independently supported property observation': define('rcmp.reason.036', is_='Samsvarað viðfang birtist aðeins sem prentuð athugasemd; að minnsta kosti annarri hlið vantar sjálfstætt studda eiginleikaathugun.', en='The matching subject appears only as a printed note; at least one side lacks an independently supported property observation.'),
    # the printed drawing identifier matches multiple target drawings
    'the printed drawing identifier matches multiple target drawings': define('rcmp.reason.037', is_='Prentað teikningaauðkenni passar við fleiri en eina markteikningu.', en='The printed drawing identifier matches more than one target drawing.'),
    # the printed target drawing is not present in this collection
    'the printed target drawing is not present in this collection': define('rcmp.reason.038', is_='Prentuð markteikning er ekki í þessu safni.', en='The printed target drawing is not present in this collection.'),
    # the readings share an element/property slot but the deterministic rule refused them (incom
    'the readings share an element/property slot but the deterministic rule refused them (incompatible datum, unit or comparison semantics)': define('rcmp.reason.039', is_='Mælingarnar vísa á sama einingar- og eiginleikarammann, en vélræna reglan hafnaði samanburðinum vegna ósamræmis í viðmiði, einingu eða samanburðarskilyrðum.', en='The readings refer to the same element and property slot, but the mechanical rule refused the comparison because of inconsistent datum, unit or comparison conditions.'),
    # the source callout could not be assigned to a grounded source view without guessing
    'the source callout could not be assigned to a grounded source view without guessing': define('rcmp.reason.040', is_='Ekki var hægt að tengja kallið upprunasýn án ágiskunar.', en='The callout could not be assigned to a source view without guessing.'),
    # the source property is not independently supported; a matching target note is not source i
    'the source property is not independently supported; a matching target note is not source identity evidence': define('rcmp.reason.041', is_='Eiginleiki upprunans er ekki sjálfstætt studdur; samsvarandi athugasemd í markinu er ekki sönnun um auðkenni upprunans.', en='The source property is not independently supported; a matching note in the target is not evidence of the source identity.'),
    # the view relationship itself is not admitted
    'the view relationship itself is not admitted': define('rcmp.reason.042', is_='Tengsl sýnarinnar eru ekki heimiluð.', en='The view relationship itself is not admitted.'),
    # type-level identity scope on both sides
    'type-level identity scope on both sides': define('rcmp.reason.043', is_='auðkennisumfang á tegundastigi á báðum hliðum', en='type-level identity scope on both sides'),
    # unit mismatch
    'unit mismatch': define('rcmp.reason.044', is_='Einingarstemma ekki.', en='Units do not agree.'),
}

# -- recorded engine reasons (pattern matches) ------------------------------
REASON_PATTERNS: list[tuple[re.Pattern[str], MsgFactory]] = [
    (re.compile('^the assigned local view declaration (.+?) is used for this annotation$'), define('rcmp.reason_pattern.01', is_='Staðbundin sýnaryfirlýsing {value} er notuð fyrir þessa merkingu.', en='The assigned local view declaration {value} is used for this annotation.')),
    (re.compile('^the assigned page declaration (.+?) is used for this annotation$'), define('rcmp.reason_pattern.02', is_='Blöðyfirlýsing {value} er notuð fyrir þessa merkingu.', en='The page declaration {value} is used for this annotation.')),
    (re.compile("^no printed target view heading equals callout label '(.+?)'$"), define('rcmp.reason_pattern.03', is_='Engin prentuð marksýnarheiti samsvarar kallmerkinu „{value}“.', en='No printed target view heading equals the callout label “{value}”.')),
]


# -- report sentences -------------------------------------------------------
STATE_UNKNOWN_CODE = define('rcmp.state.unknown_code', is_='Óskilgreint: {value}', en='Undefined: {value}')
VALUE_PROJECT = define('rcmp.value.project', is_='verkefnisviðmið {value}', en='project datum {value}')
READING_UNIT = define('rcmp.reading.unit', is_='hrá {raw} · staðlað {norm} {unit}', en='raw {raw} · normalised {norm} {unit}')
READING_NO_UNIT = define('rcmp.reading.no_unit', is_='hrá {raw} · staðlað {norm}', en='raw {raw} · normalised {norm}')
SIDE_PAGE = define('rcmp.side.page', is_='bls. {page}', en='p. {page}')
SIDE_SUBMITTED = define('rcmp.side.submitted', is_=' · innsending {date}', en=' · submitted {date}')
SIDE_UNKNOWN_DRAWING = define('rcmp.side.unknown_drawing', is_='óþekkt teikning', en='unknown drawing')
DUP_SCALE_UNKNOWN = define('rcmp.dup.scale_unknown', is_='óþekktur', en='unknown')
DUP_JACCARD = define('rcmp.dup.jaccard', is_='Blaðbyggingarlíking {jaccard:.4f} (viðmið {floor:.2f}).', en='Page-structure similarity {jaccard:.4f} (threshold {floor:.2f}).')
DUP_JACCARD_MISSING = define('rcmp.dup.jaccard_missing', is_='Blaðbyggingarlíking er ekki skráð.', en='Page-structure similarity is not recorded.')
DUP_TEXT = define('rcmp.dup.text', is_='Tvítekin innsending sama teikningshluta. Verkefni, teikningaheiti og mælikvarði ({scale}) eru prentuð native-gögn; innsendingardagsetningar ({source_date} og {target_date}) og upprunaskrár eru ólíkar. {jaccard} Samsvörunin byggir á nákvæmlega sömu native málsetningarlínu og afmörkun, ekki á tölugildinu. {identity} Þetta er ekki staðfest hönnunarvilla.', en='Duplicate submission of the same drawing part. The project, drawing title and scale ({scale}) are printed native data; the submission dates ({source_date} and {target_date}) and source files differ. {jaccard} The match rests on exactly the same native dimension line and extent, not on the numeric value. {identity} This is not a confirmed design defect.')
DUP_IDENTITY_AUTHORITATIVE = define('rcmp.dup.identity_authoritative', is_='Prentað teikninganúmer {printed} er þegar staðfest native á báðum skjölum; samsvörunin er samt skráð sem tvítekin innsending og bætir ekki nýju teikninganúmeri.', en='The printed drawing number {printed} is already confirmed native on both documents; the match is still recorded as a duplicate submission and does not add a new drawing number.')
DUP_IDENTITY_UNCONFIRMED = define('rcmp.dup.identity_unconfirmed', is_='Prentað teikninganúmer er ekki staðfest; þetta er tvítekin innsending, ekki teikninganúmer.', en='The printed drawing number is not confirmed; this is a duplicate submission, not a drawing number.')
GRID_AXIS_MISSING = define('rcmp.grid.axis_missing', is_='óþekkt ásapör', en='unknown axis pair(s)')
GRID_ORIENTATION_H = define('rcmp.grid.orientation.h', is_='lárétt', en='horizontal')
GRID_ORIENTATION_V = define('rcmp.grid.orientation.v', is_='lóðrétt', en='vertical')
GRID_ORIENTATION_UNKNOWN = define('rcmp.grid.orientation.unknown', is_='óskráð stefna', en='orientation not recorded')
GRID_VALUE_MISSING = define('rcmp.grid.value_missing', is_='óskráð', en='not recorded')
GRID_TEXT = define('rcmp.grid.text', is_='Hnitnetssamsvörun tveggja blaða í sama staðfesta hnitneti. Ásapör {axis} ({orientation}); prentuð gildi {source_value} mm og {target_value} mm; mæld hnitlínubil {source_span} mm og {target_span} mm. Þetta er tegundarlegt samræmi innan staðfestrar hnitnetssamsvörunar, ekki staðfest líkamleg hnitlína og ekki verkfræðilegt samþykki.', en='Grid correspondence between two sheets in the same confirmed grid system. Axis pair {axis} ({orientation}); printed values {source_value} mm and {target_value} mm; measured grid-line spans {source_span} mm and {target_span} mm. This is type-level agreement within a confirmed grid correspondence, not a confirmed physical grid line and not engineering approval.')
LOC_NO_COORDS = define('rcmp.loc.no_coords', is_='engin hnit skráð', en='no coordinates recorded')
LOC_INVALID_COORDS = define('rcmp.loc.invalid_coords', is_='hnit ógilt', en='invalid coordinates')
LOC_STATUS_EXACT = define('rcmp.loc.status.exact', is_='nákvæm', en='exact')
LOC_STATUS_APPROXIMATE = define('rcmp.loc.status.approximate', is_='áætluð', en='approximate')
LOC_STATUS_SHEET_ONLY = define('rcmp.loc.status.sheet_only', is_='aðeins teikning', en='sheet only')
LOC_PDF_UNKNOWN = define('rcmp.loc.pdf_unknown', is_='PDF óþekkt', en='unknown PDF')
LOC_TEXT = define('rcmp.loc.text', is_='{drawing} · {pdf} · {page} · {coords} · staðsetning: {status}', en='{drawing} · {pdf} · {page} · {coords} · location: {status}')
BASIS_SIDE_SOURCE = define('rcmp.basis.side.source', is_='Frá', en='From')
BASIS_SIDE_TARGET = define('rcmp.basis.side.target', is_='Til', en='To')
BASIS_UNRECORDED = define('rcmp.basis.unrecorded', is_='óskráð', en='not recorded')
BASIS_DATUM_MISSING = define('rcmp.basis.datum_missing', is_='ekki skráð', en='not recorded')
BASIS_TEXT = define('rcmp.basis.text', is_='{label}: {basis} · eining: {unit} · viðmið: {datum}', en='{label}: {basis} · unit: {unit} · datum: {datum}')
ROW_COMPARISON = define('rcmp.row.comparison', is_='Samanburður', en='Comparison')
ROW_ELEMENT = define('rcmp.row.element', is_='Eining / þáttur', en='Element / property')
ROW_VALUES = define('rcmp.row.values', is_='Gildi', en='Values')
ROW_BASIS = define('rcmp.row.basis', is_='Grundvöllur og viðmið', en='Basis and datum')
ROW_DUPLICATE = define('rcmp.row.duplicate', is_='Tvítekin innsending', en='Duplicate submission')
ROW_GRID = define('rcmp.row.grid', is_='Hnitnetssamsvörun', en='Grid correspondence')
ROW_LOCATION_SOURCE = define('rcmp.row.location_source', is_='Staðsetning frá', en='Source location')
ROW_LOCATION_TARGET = define('rcmp.row.location_target', is_='Staðsetning til', en='Target location')
ROW_RESULT = define('rcmp.row.result', is_='Niðurstaða og heimild', en='Result and authority')
ROW_MECHANICAL = define('rcmp.row.mechanical', is_='Vélræn skýring', en='Mechanical explanation')
ROW_REASON = define('rcmp.row.reason', is_='Skráð skýring', en='Recorded explanation')
ROW_PROPERTY_LABEL = define('rcmp.row.property_label', is_='Skýring einingar', en='Property description')
ROW_DATA_STATUS = define('rcmp.row.data_status', is_='Staða gagnanna', en='Data status')
RESULT_TEXT = define('rcmp.result.text', is_='{state} · {outcome} · heimild: {authority}', en='{state} · {outcome} · authority: {authority}')
MECH_CONFLICTING_SOURCE = define('rcmp.mech.conflicting_source', is_='Upprunagögnin gefa misvísandi mynd af sama viðfangi.', en='The source data give a conflicting picture of the same subject.')
MECH_MODEL_CONFLICT = define('rcmp.mech.model_conflict', is_='Niðurstaða líkans og vélræn sönnun stangast á.', en='The model result and the mechanical proof conflict.')
MECH_INCOMPLETE = define('rcmp.mech.incomplete', is_='Vinnsla var ófullnægjandi eða mistókst.', en='Processing was incomplete or failed.')
MECH_INSUFFICIENT = define('rcmp.mech.insufficient', is_='Ekki liggja næg gögn til að meta samræmi.', en='There are not enough data to assess agreement.')
MECH_MODEL_CLAIM = define('rcmp.mech.model_claim', is_='Fullyrðing líkans uppfyllti ekki skilyrði vélrænnar sönnunar.', en='The model claim did not meet the conditions of mechanical proof.')
MECH_EQUAL_DIRECTION = define('rcmp.mech.equal_direction', is_='Sama eining, eiginleiki og stefna innan sambærilegs einingar- og viðmiðsgrunns.', en='The same element, property and direction within a comparable element and datum basis.')
MECH_EQUAL_MEASUREMENT = define('rcmp.mech.equal_measurement', is_='Sama eining og eiginleiki innan sambærilegs einingar- og viðmiðsgrunns.', en='The same element and property within a comparable element and datum basis.')
MECH_EQUAL_IDENTIFIER = define('rcmp.mech.equal_identifier', is_='Sama skráða auðkenni innan sambærilegs samanburðargrunns.', en='The same recorded identifier within a comparable comparison basis.')
MECH_DIFFERENT_MEASUREMENT = define('rcmp.mech.different_measurement', is_='Gildin eru ekki eins innan sambærilegs grunns; tillaga að misræmi.', en='The values are not the same within a comparable basis; a possible inconsistency.')
MECH_DIFFERENT_IDENTIFIER = define('rcmp.mech.different_identifier', is_='Skráð auðkenni víkja frá hvoru öðru innan samanburðargrunns; tillaga að misræmi.', en='The recorded identifiers differ within the comparison basis; a possible inconsistency.')
MECH_CANNOT_COMPARE = define('rcmp.mech.cannot_compare', is_='Ekki var hægt að bera saman með skráðum gögnum.', en='The comparison could not be made from the recorded data.')
CAVEAT_APPROXIMATE = define('rcmp.caveat.approximate', is_=' · Lesningin er að hluta líkanstudd ({sides}) og ekki staðfest með staðbundnum texta; hún krefst yfirferðar verkfræðings.', en=' · The reading is partly model-supported ({sides}) and not confirmed by local text; it requires engineering review.')
STATUS_STALE = define('rcmp.status.stale', is_='ÚRELDT — ekki staðfest í núverandi greiningu', en='STALE — not confirmed in the current analysis')
STATUS_STALE_WITH_REASON = define('rcmp.status.stale_with_reason', is_='{status} ({reason})', en='{status} ({reason})')
