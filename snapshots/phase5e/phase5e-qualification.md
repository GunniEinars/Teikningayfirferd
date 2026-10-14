# Greiningargæði — prófunarskýrsla (Phase 5E)

- Hamur: **deterministic**
- Útgáfa: 1.1.0
- Keyrslutími: 0.30 s
- Réttar niðurstöður (TP): 10
- Rangar niðurstöður (FP): 0
- Vantar (FN): 0
- Nákvæmni (precision): 1.0
- Endurkall (recall): 1.0
- Sönnunarstaðsetningar: 0.9523809523809524
- Meðferðarþekja (processing coverage): 1.0

| Tilvik | Hæfni | Staða | TP | FP | FN |
| --- | --- | --- | --- | --- | --- |
| c1_drawing_number | drawing_number_extraction | pass | 0 | 0 | 0 |
| c2_titleblock_metadata | title_block_metadata_extraction | pass | 0 | 0 | 0 |
| c3_identity_mismatch | drawing_identity_accuracy | pass | 1 | 0 | 0 |
| c4_duplicate_identity | legitimate_repeated_identifiers | pass | 1 | 0 | 0 |
| c5_marker_conflict | contradiction_detection | pass | 1 | 0 | 0 |
| c6_repeated_section_clean | legitimate_repeated_identifiers | pass | 0 | 0 | 0 |
| c7_clean_set | clean_drawings | pass | 0 | 0 | 0 |
| c8_dimensions_abstain | dimension_extraction | abstained | 0 | 0 | 0 |
| c9_units_abstain | equivalent_unit_values | abstained | 0 | 0 | 0 |
| c10_datum_abstain | incompatible_datum_comparison | abstained | 0 | 0 | 0 |
| c11_plan_multiple_sections_clean | plan_to_section_relationship | pass | 0 | 0 | 0 |
| c12_missing_same_series | reference_and_relationship_detection | pass | 1 | 0 | 0 |
| c13_malformed_truncated | reference_and_relationship_detection | pass | 1 | 0 | 0 |
| c14_external_reference_clean | false_positives_and_missed | pass | 0 | 0 | 0 |
| c15_duplicate_and_ambiguous | contradiction_detection | pass | 2 | 0 | 0 |
| c16_set_convention_violation | drawing_identity_accuracy | pass | 1 | 0 | 0 |
| c17_repeated_marker_same_target_clean | legitimate_repeated_identifiers | pass | 0 | 0 | 0 |
| c18_section_marker_conflict | contradiction_detection | pass | 1 | 0 | 0 |
| c19_reciprocal_marker_mismatch | plan_to_section_relationship | pass | 1 | 0 | 0 |
| c20_reciprocal_marker_clean | false_positives_and_missed | pass | 0 | 0 | 0 |
| c21_detail_series_identity | drawing_number_extraction | pass | 0 | 0 | 0 |
| c22_revision_metadata | title_block_metadata_extraction | pass | 0 | 0 | 0 |
| c23_dimension_annotations_abstain | dimension_extraction | abstained | 0 | 0 | 0 |
| c24_comparable_pair_deferred_abstain | comparable_pair_classification | abstained | 0 | 0 | 0 |

## Hæfni (deterministic)

| Hæfni | Tilvik | Staðin | Aðgerðarleysi | þarf líkan |
| --- | --- | --- | --- | --- |
| drawing_number_extraction | 2 | 2 | 0 | nei |
| title_block_metadata_extraction | 2 | 2 | 0 | nei |
| drawing_identity_accuracy | 2 | 2 | 0 | nei |
| reference_and_relationship_detection | 2 | 2 | 0 | nei |
| plan_to_section_relationship | 2 | 2 | 0 | nei |
| dimension_extraction | 2 | 0 | 2 | já |
| dimensional_contradiction | 0 | 0 | 0 | nei |
| equivalent_unit_values | 1 | 0 | 1 | já |
| incompatible_datum_comparison | 1 | 0 | 1 | já |
| comparable_pair_classification | 1 | 0 | 1 | já |
| contradiction_detection | 3 | 3 | 0 | nei |
| legitimate_repeated_identifiers | 3 | 3 | 0 | nei |
| clean_drawings | 1 | 1 | 0 | nei |
| false_positives_and_missed | 2 | 2 | 0 | nei |
| evidence_location_correctness | 0 | 0 | 0 | nei |
| unsupported_ai_claims | 0 | 0 | 0 | já |
| honest_abstention_and_coverage | 0 | 0 | 0 | nei |

## Takmarkanir

- Þessi prófun keyrir eingöngu ákvarðanabundna (Phase 1–3) greiningu; hún sendir ekkert til líkans og notar enga API-lykla.
- Sniðmátasafnið er lítið og tilbúið; þessi tölur sanna ekki almenna nákvæmni á raunverulegum verkfræðiteikningum.
- Hæfnir sem ákvarðanabundna vélin framkvæmir ekki (málsetning, einingajöfnuður, viðmiðunarsamanburður, samanburður sniða) eru metnar sem heiðarleg aðgerðarleysi, ekki árangur.
- Myndgreining (DeepSeek) er ekki keyrð hér; hún krefst sérstaks, afmarkaðs leyfis og er aðskilin frá þessari keyrslu.
- Engar fullyrðingar um tímasparnað eru gerðar.