# 11 Design

- `app/privacy/serializer.py`: pure `public_view(identity, relation) -> PublicIdentity`. Builds output by constructing new objects field by field from an allowlist (`PUBLIC_ATTRIBUTE_FIELDS = {category,label,value}`), never by deleting from a full dump.
- `app/privacy/relation.py`: `relation(viewer_id, owner_id) -> self|connection|public` (connection check wired in spec 10; until then returns `self` or `public`).
- `app/privacy/export.py` and `delete.py`: account export and hard delete (DB rows, then storage objects; report counts).
- RLS policies written in each migration; a test connects as a non-owner role and asserts zero rows.
- A static check (`tools/untold-mcp` tool `check_public_routes` and a hook) greps public routers for forbidden imports.

## Testing
- Property (Hypothesis): random identities × relations → output attributes ⊆ allowed visibility; no evidence key; no rejected; no `user_id`; output keys ⊆ allowlist.
- Integration: cross-user 404 for every owner route (parametrized from the OpenAPI schema); non-owner DB role sees zero rows.
- Integration: export contents equal stored data; delete leaves zero rows and storage objects.
- Unit: log capture shows no body content for extraction routes.
