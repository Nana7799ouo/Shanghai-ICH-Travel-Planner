# Complete user experience / 完整用户体验

This is a repeatable assessment walkthrough, not a record of external user testing. First complete the installation, AI index and service setup in README.md. Use a normal user and a separate administrator account for the last step. Labels follow the selected Chinese/English UI language.

## Scenario

A visitor staying at Jin Jiang Tower (锦江饭店) wants to understand Shanghai craft heritage and plan a manageable visit to the Shanghai Museum of Arts and Crafts (上海工艺美术博物馆). The decision is which venue to visit, why it fits the visitor's interests, how to arrange the day, and what still needs confirmation. Do not assume a historical workshop is running today.

## 1. Enter and establish an account

Open `/`, explore the introductory page, then register at `/login`. Use a new username, a local password of at least eight characters, a display name and a synthetic phone-format value if assessing locally. Registration signs you in. Switch language if desired. Expected: navigation and profile are available; a new user's saved plans are empty.

## 2. Find a hotel and suitable heritage venue

Open `/hotels`, search 锦江饭店 / Jin Jiang Tower and inspect the hotel details. Select future check-in/check-out dates and adults before querying room rates. Inspect the price source, query time and conditions. If upstream access fails, the UI should report the condition rather than invent a rate.

Open `/venues`. Choose a craft-related category, adjust district/keyword filters and search 上海工艺美术博物馆. Inspect its current stored address, visitor information, map position and cultural classification. Pan/zoom the map and open available details. Expected: filters change the listed resources and map view; unknown admission/booking information remains explicit. This supports choosing a plausible venue instead of choosing from an unverified event list.

## 3. Understand the culture with inspectable evidence

Open the venue's cultural-guide action or `/guide`, select the same venue and ask:

> What can I learn about traditional crafts here? Explain the cultural context and distinguish documented visitor information from anything that needs confirmation.

Chinese equivalent: “这里有哪些传统工艺值得了解？请结合来源介绍，并说明哪些是文化背景、哪些到访条件需要另外确认。”

Read the streamed response, expand/open source citations and ask a follow-up. Expected: venue-specific evidence and related-project background are distinguished; missing evidence or unavailable services are reported. Check source dates before treating any workshop or operating schedule as current.

## 4. Turn preferences into a plan

Open `/planner`. Select the hotel, a future date/stay, two adults, craft interests, a half-day time budget and a reasonable radius. State that the museum is preferred where the UI supports free-text preferences. Submit and answer any missing-field follow-up. Exact recommendations depend on evidence, opening constraints, live routes and availability; the museum is a preference, not a promised output.

Review the proposal: sequence, suggested durations, transport, cultural rationale, sources, estimated/unknown costs and items to confirm. With complete service setup it should produce a proposal when evidence and constraints allow. If a tight budget or missing route makes the request infeasible, revise the constraints and retry; do not interpret a refusal as a reservation failure.

Explicitly confirm/save the proposal. The final save action follows the current proposal version. Expected: it appears in `/plans` (My Plans / 我的策划); an unconfirmed draft is not equivalent to a saved plan.

## 5. Resume, revise and compare

Open the saved plan, refresh the page and reopen it. Use the revision action, for example “Reduce walking and allow more rest time,” review the new result, then confirm it. Inspect available version history and reopen the earlier version. Expected: persistent plan records can be read after refresh, and revisions preserve earlier versions rather than silently replacing them.

You can also explore `/quick-trip` for a quicker preference-driven route and `/experiences` for themed exploration. The main three-feature assessment path above remains resources → cultural guide → planner.

## 6. Request assistance and review the result

From a saved plan, submit a service-assistance request for a detail that needs confirmation (for example admission or accessibility). In a second browser session sign in as the locally bootstrapped administrator. Open `/admin/service-assistance`, inspect the request and record a clearly identified demonstration response. Return to the user's plan and inspect the returned checklist/status.

Expected: the request and staff-entered response are attached to the plan. This demonstrates an internal workflow only. No real hotel, venue or booking service has been contacted; do not label a demonstration response as externally verified. A normal user must not gain admin access.

## Completion criteria

The assessor has registered, found suitable resources, inspected cultural sources, created and explicitly saved a proposal, reopened/revised it, and inspected an assistance request/response. Note any blocked step and its actual dependency/error. The journey helps make a travel decision; it does not complete a purchase or booking.

For an independent check, ask someone outside the team to follow this document from the downloaded ZIP and record date, environment, steps completed and any questions they still needed to ask. This release does not claim that independent check has already happened.
