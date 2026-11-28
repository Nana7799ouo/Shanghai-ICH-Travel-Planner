# Complete user experience / 完整用户体验

Download the complete repository and finish the installation, AI index and service setup in [README.md](README.md). Run `run.py --setup-assessment` to create the accounts below, start `run.py` and open **http://127.0.0.1:5174**. Choose **English** for assessment. Labels follow the selected Chinese/English UI language.

| Session | Username | Password |
| --- | --- | --- |
| Guest | `assessment_guest` | `ICH-Guest-2026!` |
| Administrator, in a separate browser profile/private window | `assessment_admin` | `ICH-Admin-2026!` |

The three core features are **connected resource discovery**, **source-based guidance and an editable itinerary**, and **saved-plan service assistance**. This guide follows them through one complete journey using your local installation.

## Scenario

A visitor staying at Jin Jiang Tower (上海新锦江大酒店, hotel ID `JJ1089`, No. 161 Changle Road) wants to understand Shanghai craft heritage and plan a manageable visit to the Shanghai Museum of Arts and Crafts (上海工艺美术博物馆). The decision is which venue to visit, why it fits the visitor's interests, how to arrange the day, and what still needs confirmation. Check current venue information before selecting an activity.

## 1. Enter and establish an account

Open `/`, explore the introductory page, then log in at `/login` as `assessment_guest` with `ICH-Guest-2026!`. Expected: navigation and profile are available; a fresh installation's saved plans are empty. You can also test registration using a new username, a password of at least eight characters, a display name and a synthetic phone-format value. Registration signs in a normal guest account.

## 2. Find a hotel and suitable heritage venue

Open `/hotels`, search 新锦江 / Jin Jiang Tower and select hotel `JJ1089`, No. 161 Changle Road. Select future check-in/check-out dates and adults before querying room rates. Inspect the price source, query time and conditions. If upstream access fails, the UI should report the condition rather than invent a rate.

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

You can also explore `/quick-trip` for a quicker preference-driven route and `/experiences` for themed exploration. Continue to service assistance below to complete the third core feature.

## 6. Request assistance and review the result

From a saved plan, submit a service-assistance request for a detail that needs confirmation (for example admission or accessibility). In a second browser session sign in as `assessment_admin` with `ICH-Admin-2026!`. Open `/admin/service-assistance`, inspect the request and record a clearly identified demonstration response. Return to the guest's plan and inspect the returned checklist/status.

Expected: the request and staff-entered response are attached to the plan. This demonstrates an internal workflow only. No real hotel, venue or booking service has been contacted; do not label a demonstration response as externally verified. A normal user must not gain admin access.

## 7. Optional remote-sharing reproduction

Follow [NGROK_SETUP.md](NGROK_SETUP.md) to build the frontend, run `run.py --share` and forward port 18781 using your own ngrok account. Repeat the same journey through your forwarding URL on a phone or another browser. It uses the same local data and accounts. The team's former sharing URL is not an assessment dependency.

## Completion criteria

The assessor has signed in (or tested registration), found suitable resources, inspected cultural sources, created and explicitly saved a proposal, reopened/revised it, and inspected an assistance request/response. Note any blocked step and its actual dependency/error. The journey helps make a travel decision; it does not complete a purchase or booking.

For an independent check, ask someone outside the team to follow this document from the downloaded ZIP and record date, environment, steps completed and any questions they still needed to ask. This release does not claim that independent check has already happened.
