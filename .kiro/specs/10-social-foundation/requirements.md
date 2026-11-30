# 10 Social foundation (P2)

Minimal, identity-first social features. Build only after the P0 and P1 journey works.

## Requirements
1. The user SHALL discover published profiles by shared public attributes (category + normalized label), shown as "You both: <attribute>".
2. The user SHALL send, accept and decline connection requests; both parties see state accurately.
3. Accepted connections SHALL see attributes with `connections` visibility, in addition to public ones.
4. The user SHALL block another user; blocked users cannot view `connections` data, send requests, or appear in discovery.
5. Discovery SHALL use only public attributes of other users and SHALL NOT reveal how the match was computed beyond the shared attributes.
6. The user SHALL be able to remove a connection; connection-level visibility ends immediately.
7. No chat, feeds or comments in this spec. Controls for them SHALL NOT be rendered.

## Acceptance criteria
- Connection state machine fully tested.
- A `connections`-visibility attribute is invisible to non-connections and blocked users (property test via spec 11).
- Discovery excludes the viewer, blocked users and unpublished profiles.
