# 10 Design

- Data (`0010_social.sql`): `connections(id, requester_id, addressee_id, status pending|accepted|declined, created_at, unique(least(...), greatest(...)))`, `blocks(blocker_id, blocked_id, created_at)`. RLS: participants only.
- Discovery query: join published profiles on equal `(category, attr_key)` among `public` attributes; exclude self and blocks in either direction; limit 20; order by shared count.
- API: `GET /api/discover`, `POST /api/connections`, `POST /api/connections/{id}/accept|decline`, `DELETE /api/connections/{id}`, `POST /api/blocks`, `DELETE /api/blocks/{user_id}`.
- Viewer relation (`self|connection|public`) is computed once in `privacy.relation(viewer, owner)` and passed to the serializer.

## Testing
- Unit: connection state machine, duplicate and self-request rejection.
- Property: for random graphs and visibilities, `view(viewer, owner)` ⊆ allowed by relation; blocked pairs see only nothing.
- Integration: request/accept/decline/remove, block removes connection, discovery filters.
