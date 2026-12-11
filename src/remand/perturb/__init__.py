"""Perturbation builders: E7 (decisive-record depth) and E8 (abstain twins).

Each builder reads a compiled parent bundle and writes a new bundle directory (new mission id,
new opaque case_id, new manifest with a `mission_spec.perturbation` block). Parent bundles are
never modified. No API calls.
"""
