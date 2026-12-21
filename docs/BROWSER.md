# Browser

[Public reading](examples/U-browse-live.png) · [Take over](examples/U-browse-take.png) · [Receipt](examples/U-browse-receipt.png) · [Reference and limits](PARITY.md#browser)

## Scope

B, V and R show the entry point and inactive panel. The [Mac Browser guide](https://agently.dev/guides/agent-browser) describes agent control, takeover and sign-in. The U examples show the local implementation with a disposable website. No recording establishes the active control layout or timing on macOS.

This application reads public text. It has no browser engine for site scripts, personal sign-ins, form submission, screenshots, downloads, authentication challenges or file uploads. There are no sign-in controls. A 401 or 403 response cannot establish why a site refused a request.

## Use

1. Websites are off by default. For an operator who has permission to read a specific public site, the server option is `--site-origin https://example.invalid`. Replace the example with an authorized origin. Only use dedicated, public, read-only sites with trustworthy DNS. The entire origin is allowed. HTTP is restricted to a loopback fixture. Keep private services and data outside the reader.
2. In a private agent you own, use Edit → What it can use → Browser. A room owner can also ask its enabled lead directly. In a room, everyone with access can see the request, result and receipt. Only the requester controls the run. The process holding the dispatcher lock must be running as that requester.
3. Choose **+ → Read public pages…** and list up to six different HTML or text addresses on the same enabled origin. Add an optional phrase. Review the proposed message before pressing Enter. The command form is `/browse https://example.invalid/one https://example.invalid/two | delivery`.
4. Open the Browser from chat or from the right rail. It works with the panel closed. **Take over** pauses before accepting further results. Type a public address or open an earlier source. **Hand back** resumes with the pending address. **Continue here** asks before substituting a different public page from the same site. Previously read pages are preserved. **Go on without** records an omission. **Stop** also works when paused.
5. Open the receipt to verify the page titles, addresses, reads and omissions. The reader returns up to 620 characters per page, centered near the first case-insensitive match if one was requested. Search is local. Read full page makes a fresh request, so the result can change. Add to Brain requires a separate review.

## Persistence and access

- History of manually opened pages is held per agent or room in this window, with up to 25 entries. It is cleared on reload, workspace change or explicit removal. The privacy list contains the lead and browsers used here. Clearing one history leaves other windows, chat receipts and saved sources intact.
- A run stores its explicit addresses, control state, bounded excerpts, failures and timing in its chat. Shared room history follows membership. The worker rechecks the operator, tool selection, agent versions and origin before each request and before incorporating the response. There is one active read plan per target. Agents cannot use a chat attachment, handoff, schedule, delegate, model response or a link found on a page to request another address.
- The server fetches the origin's `/robots.txt` and the selected public addresses. It sends no cookies, sign-in data, search phrase or chat context. Redirects and URL parameters are excluded. A page excluded by access rules, indexing directives or HTTP 401/403 stops for a decision. A batch with no usable page fails. Other HTTP errors stop the run and allow retry from the beginning.
- A request already sent may finish after a stop or takeover. Its result is discarded. A paused handoff survives restart. An interrupted in-flight request fails and requires review before retry. Returning control rechecks the site rules. Every replacement is recorded.

## Verification

`python3 -m unittest -v tests.test_browsing tests.test_browsing_ui tests.test_web_ui tests.test_sites` exercises only local fixtures. The tests include late replies, revocation, ownership in shared rooms, timing limits, restart, HTTP refusals, keyboard navigation, a narrow viewport and two browser windows.
