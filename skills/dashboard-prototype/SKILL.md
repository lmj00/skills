---
name: dashboard-prototype
description: Design and test an interactive dashboard for monitoring live projects or background jobs. Use when users need to see progress, answer pending questions, or tell which tasks will resume automatically.
---

# Make the next action clear on the dashboard

A user should be able to tell **what is running, what needs an answer, and what can wait** without opening a detail view.

## Learn from reference products

When asked to research other products, check their interfaces and official documentation. For each useful interaction, record what you observed, which user steps it saves, and how to apply it in the prototype. Consolidate duplicate controls and preserve layouts the user already likes.

## Organize tasks and states

- Group items that users consider together. If each project has a coordinator, keep questions and answers next to that project. Make simultaneous requests visible without letting one obscure another.
- Distinguish tasks waiting for an answer, a resource, or an upstream result from tasks whose updates have stopped. Show the choices and their consequences for a pending decision. For other states, show the condition for resuming or the last observation time. Label states in text as well as color.
- Show a percentage only when the total is known. Display “8 results received” and “4 verified” as separate counts. Avoid inventing progress when no output has arrived.
- Surface the latest meaningful output. Open detailed logs and changes in place, then restore filters, selection, and scroll position when the user closes them.

## Build a working prototype

If live data is unavailable, label the demo clearly and provide play, pause, and reset controls. For example, one project waits for an answer while a second releases a resource and a third takes it. Changing the answer should change the execution order or outcome. Drive both the display and its controls from the same state.

In a browser, test two simultaneous requests, deferring and revisiting a decision, resuming a waiting task, expanding and closing a view, and a filter losing its last match. Check for clipping and keyboard access at the main viewport sizes. If both light and dark themes are available, verify contrast for body and status text in each. For a shareable single file, reopen it offline and state which live integrations remain unverified.
