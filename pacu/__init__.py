"""PACU Stage 4 integration layer (D10).

Thin glue between the three components and the Streamlit prototype (``app/``):
- ``handoff``: Component 1 prediction and the Component 1 -> 2 handoff (P-1, P-2);
- ``runner``: one runner's saved state, the demo clock and the weekly loop (Component 3 replay);
- ``labels``: plain names for rule IDs and note codes shown in the UI.

No planning or adjustment logic lives here: every plan comes from Component 2 and every
change from Component 3.
"""
