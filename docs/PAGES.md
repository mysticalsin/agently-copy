# Documents and page chat

From an agent conversation, send `/page Agenda | Friday workshop. Bring notebooks.` and review the page. Follow the output link, or find it in Artifacts → Pages. In the preview, choose **Page chat**. You can also make a page yourself from the More menu in Artifacts.

The [desktop guide](https://agently.dev/guides/pages) describes the page workflow. The screen design, local commands, approval steps and resizing behavior here are local implementations. The reference recordings do not include an open page or the outcome of an agent edit.

[![Synthetic page and discussion](examples/U-page-chat.png)](EXAMPLES.md)

## Ask for a change

Use the editor for direct changes. In Page chat the edit menu fills in a command for you. Messages only go to the local server unless you select an enabled model served on this machine.

| Message | Local behavior |
| --- | --- |
| `/replace Friday \| Saturday` | Replace a single exact occurrence. Missing or ambiguous text stops the edit. |
| `/append Meet in the east hall.` | Add a paragraph at the end. |
| `/revise New document` | Replace the entire page. Review the full proposal before approving. |
| `/shorten` | Keep the first sentence in each prose paragraph using English punctuation rules. Retain lists, headings and fenced blocks. |
| `/move-first Revenue` | Move a uniquely named Markdown section before its siblings without detaching its subordinate headings. |
| `Shorter, and put revenue first` | Move a section named Revenue and shorten the prose. This is a specific supported phrase. |
| `/summary` or `/actions` | Extract passages from the current page. Plain questions with Local tools rank excerpts by overlap. |
| `/rewrite Make this a board memo` | Requires a configured local model. Review its complete response as a replacement. A model reply cannot approve its own edit. |

You can also propose changes immediately after a page result in the original personal chat. A different, intervening turn or a change to the page can make that context unusable. Open the specific page again in that case.

- **Review** compares the new text with the document beside it. On small screens, switch between the page and the discussion. Show all opens a long proposal. Scroll to the end before approving it. Edit adjusts the replacement and starts a fresh decision. No declines. A stale card cannot change a newer page.
- **Undo** restores the previous version and keeps the agent’s changes in Earlier versions. The page retains its original maker and job link through subsequent edits. The latest edit attribution clears after manual revision, sharing change or restore.
- **Export** offers Markdown, plain text, PDF and Word. Rich elements such as charts and diagrams export as their source text. The viewer renders a limited set of declarative blocks. It does not execute scripts.
- **Resize** by dragging the separator or focusing it and using the arrow keys. Hold Shift for four-pixel increments. Home and End choose the saved width limits. A narrow reader can constrain the displayed width.

## Access and limits

Each page chat is private to the page owner. It retains its assigned agent when reopened. When starting a chat the agent who made the page is preferred. Linus can take an unassigned page or a page whose original maker is unavailable. An explicit restriction to a different agent is respected. A bound conversation with an archived maker stays with that agent and requires restoration to continue.

The original request appears only for an eligible personal conversation while the page keeps its original private audience. Changing the audience clears the link to that turn in the page conversation. Sharing exposes the current page and its downloads to other workspace members. It does not give them the owner's chat, private job, earlier versions or page editor. Returning to Just me hides the page from other readers after refresh. Previously downloaded copies can persist.

Page jobs reject separate attachments, delegation, schedules, mail and custom tool calls. The page is already their input. Shared-room pages stay in their original room. Agent changes require explicit approval even with Just do it. Read only prevents edits. Local proposals support up to 50,000 characters. Model rewrites support an original page up to 25,000 characters. Connected model results can be incomplete. The review includes the entire proposed text.

## Verify

```sh
python3 -m unittest tests.test_page_edits tests.test_page_chat_ui tests.test_files_ui
```

The browser checks cover page creation, opening the original request, resizing, proposed edits, server restart, applying the change, Undo, restore, failed reads, slides, stale decisions and a second local principal losing access. Provider tests inject a function at the model boundary. No external service or model is contacted.

## Read an uploaded file

Open Artifacts → More → Upload files. Use the left and right arrow keys to switch files when the focus is outside a text field. Inside a document use Page Up and Page Down or the previous and next controls. Text shows the saved extraction if there is one. Download retrieves the original bytes. A rename preserves the detected format on new uploads.

| Upload | What you can read locally |
| --- | --- |
| [PDF](examples/U-pdf.png) | Individual pages, zoom and selectable extracted text. The raster has no links, active scripts, forms or annotation controls. A Pages archive needs an embedded PDF preview. |
| [XLSX](examples/U-grid.png), CSV and TSV | Read-only grid, visible sheet navigation, [row filtering](examples/U-grid-filter.png) and literal formula text. Hidden sheet, row and column flags in the workbook are respected. Formatting, recalculation and charts are unavailable. Filtering applies to displayed rows only. |
| [DOCX](examples/U-word.png) | Paragraphs, selected heading, list and quote styles and tables. Text layout is approximate. |
| [PPTX](examples/U-deck.png) | Slide order, [text boxes](examples/U-placed.png), [tables and speaker notes](examples/U-speaker.png). Tables and inherited text positions use a stacked layout. Hidden slides appear as a count and a notice only. No animations, theme, drawings or images. |
| Other files | Browser media players for supported codecs, inert UTF-8 text, simple ODT extraction or download. Convert older binary Office files before import. |

A reader checks access and revision again after formatting. It never executes a document, follows a document link or requests remote typefaces. Treat unknown files with care, especially when you download an original and open it elsewhere. A local helper uses pypdfium2 and Pillow to rasterize one page in memory under a timeout. A subprocess with resource limits is **not a sandbox**. Use only trusted documents. XML support uses lxml. Failure to open a format leaves the original available.

Grid limits are 2,000 rows, 64 columns, 16,000 displayed cells, 2,000 characters per cell and 250,000 characters in total. The reader can shorten very long text or tables. Extraction and preview limits differ. Previews of an already imported file do not recalculate the text that was saved when it first entered the library. Brain imports still require review. Screen designs here are local choices, since the supplied captures show the library filters and empty views.

```sh
python3 -m unittest tests.test_document_preview tests.test_document_preview_ui tests.test_library
```
