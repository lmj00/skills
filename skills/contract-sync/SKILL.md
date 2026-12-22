---
name: contract-sync
description: Check an API change for mismatches between the specification, server, and clients. Use when updating generated clients, coordinating a frontend and backend handoff, or investigating contract drift across repositories.
---

# Check an API contract across the server and its clients

First confirm that both sides refer to **the same behavior at the same revision**. If your permissions differ across repositories, change only the parts you are authorized to edit.

1. Identify the project's authoritative specification and target revision. Compare approved documentation, server declarations, live responses, generated types, and UI behavior as separate sources of evidence. If they disagree, establish which one governs the contract before choosing a fix. File timestamps alone cannot settle this.
2. Trace one changed behavior from request construction through response handling. If the running server's version is unknown, leave its response unattributed to the current branch.
3. Record only relevant differences. Check the method and path, authentication and permissions, missing fields versus explicit nulls, units and time zones, sorting and pagination boundaries, status codes, and error bodies as needed.
4. Prioritize changes that break existing clients. For generated files, find the source schema and the project's generation command. If you cannot regenerate them, leave them intact and record the required version and outstanding checks.
5. Reuse a minimal request and response on both sides. Verify the normal case and one boundary case the change could break. Report mock tests and live integration results separately.

## Example

The server returns `200 {"items":[]}` for an empty list, but the UI shows its empty state only for `204`. If the contract guarantees `200`, add a UI test with an empty array and verify the rendered list. Accept both responses only if the contract allows both.

For the handoff, record `behavior | source and version | observed difference | owner | verification result`. Share the agreed interface and example as soon as they are stable, even if implementation is still in progress. List open questions separately.
