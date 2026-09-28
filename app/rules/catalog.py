def removal_rejection(has_active_loan: bool, has_active_session: bool) -> str | None:
    """CAT-04: removal is rejected if any copy is on loan, or (for a grimoire) it is in
    an active session. A book never has an active session and a grimoire never has a
    loan, so both flags are checked unconditionally rather than branching on kind."""
    if has_active_loan:
        return "Cannot remove an item that has a copy on loan"
    if has_active_session:
        return "Cannot remove a grimoire that is in an active session"
    return None
