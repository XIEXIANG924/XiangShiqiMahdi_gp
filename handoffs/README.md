# Engineering handoffs

Every contributor creates an English handoff for each deliverable phase from P0 through P4. Use the [template](TEMPLATE.md) and a file named `YYYY-MM-DD_PN_<topic>.md` in your own directory.

1. Run phase checks. Record successful output and any actual failures.
2. State interface changes, exact run commands, assumptions and unresolved issues.
3. Commit the handoff with the relevant changes, push your feature branch and link it in a PR.
4. Have one other member review the PR. The next owner reads the handoff before starting dependent work.
5. Update [status](STATUS.md) with the actual branch, commit and PR when available. Put unresolved issues in the shared issue tracker or handoff.

Keep raw trajectories, identifiers tied to actual records and local credentials out of handoffs. Personal messages can coordinate timing. The durable technical record is the repository.
