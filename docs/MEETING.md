# Prepare for a meeting

Meeting prep builds a private brief from a topic, optional participants and a goal. It can quote files you attach and link to matching approved Brain notes. The [first jobs guide](https://agently.dev/guides/first-jobs-for-your-agents) describes the role. The command, selection rules and layout below are local choices. The recordings show the Marketplace card. They do not establish how the native app selects sources or creates a brief.

## Try a renewal meeting

1. In **Marketplace → Agents**, search for **Meeting prep** and choose **Add agent**. Choose **Later**, then **Not now**. Leave Brain and Attachments enabled and choose **Finish setup**. Google Calendar, Gmail and HubSpot stay disconnected.
2. In the specialist’s chat, open **Memory → Tell it something**. Enter `Juniper agreement` as the title and `Juniper has 12 seats through March.` as the text. Save the note and close the panel.
3. Create a text file called `agenda.txt` with the two lines below. In **Add to message → Attach files**, select it. This saves a private upload in Artifacts. You can also choose an existing file through **From Artifacts**.

   ```text
   Status: trial complete.
   Risk: budget review pending.
   ```

4. Select **Use prompt** and complete the draft as shown below. You can also type `/meeting`, highlight **Prepare a meeting brief** with an arrow key and press Tab. Review the draft before sending it.

   ```text
   /meeting-prep Juniper | Ada and Bo | Agree on a renewal date
   ```

5. The [brief](examples/U-meeting.png) quotes the two agenda lines and the agreement. It asks which costs still need approval. Open **[1] Juniper agreement** to check the source or **Receipt** to see [the run steps and result](examples/U-meeting-receipt.png).

## What the brief uses

- The topic is required and can contain up to 160 characters. Participants and goal each allow 400. For a goal without participants, use `/meeting-prep Juniper | | Agree on a renewal date`. Sending just `/meeting-prep` opens a question. Choose **Answer** and supply the details.
- With Brain enabled, the specialist cites up to three approved notes it can access. Each significant topic word must appear in the title or excerpt. Search ignores common words, punctuation and single letters. A topic with no searchable words returns no notes.
- With Attachments enabled, the brief selects up to three lines per file using topic words and cues such as budget, risk and next steps. It keeps their original order and line numbers. If nothing matches, it quotes opening lines. Long lines are shortened to 300 characters. Use files with readable text.
- With both tools off, the brief uses only your message. Check missing names, dates and deal status yourself. The command uses local rules and never queries a calendar, CRM, inbox or model.
- Use a private chat with the specialist, or delegate a new request to it from another private chat. Rooms reject the local command before saving a job or setting the room goal, including when you mention or delegate to the specialist. The text stays in the draft.
- All agents reserve `/meeting-prep` for local use. Only the Meeting prep specialist runs it. To use a custom skill with the same name, choose **Add to message → Use a skill** and enter a plain message.
- Schedules, delegated to-dos and previous results supplied via **Hand off** are unsupported.

The chat retains the request, reply and receipt across restarts. The command creates no output file, invitation or message to participants.

Run `python3 -m unittest -v tests.test_meeting_brief tests.test_meeting_brief_ui` to check these flows. Run `python3 -m tools.gallery meeting` to regenerate both examples with synthetic data.
