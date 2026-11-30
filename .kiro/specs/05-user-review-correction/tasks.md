# 05 Tasks

- [ ] 5.1 Migration `0005` + RLS. Tests: integration owner-only.
- [ ] 5.2 Review state machine service + history. Tests: unit + property (action sequences).
- [ ] 5.3 Review, edit, add, delete endpoints with public-confirm rule. Tests: integration.
- [ ] 5.4 Evidence endpoint (owner-only). Tests: integration cross-user.
- [ ] 5.5 Wipe endpoint. Tests: integration (all user rows gone).
- [ ] 5.6 Web review screen incl. contradiction resolution and evidence drawer. Tests: component + E2E.
- [x] 5.0 First slice: per-source `discoveries`, confirm/edit/reject with provenance, review screen `/app/review/[extractionId]`. Tests: integration (ownership, transitions), property, component, E2E. Contradiction resolution, visibility, custom attributes, history table and wipe remain 5.1-5.6.