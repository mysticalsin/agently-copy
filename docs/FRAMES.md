# Recording comparisons

[All examples](EXAMPLES.md) · [Source ledger](REFERENCE.md) · [Four full-window PNG comparisons and rail timing](COMPARISONS.md)

The table pairs 92 native frames across all eleven user recordings with screenshots from the running build. Click a key to see the synthetic rendering. The original recordings, decoded frames, blends and difference maps stay private.

## Method and scope

- The source is Agently 0.1.65 on macOS. The comparison is Linux Chromium 156.0.8078.79 with Graphite at default size. Both use 1728 × 1084 logical points at 2×. P, L and X use 1728 × 1117 at 2× with the additional top area. No cropping, alignment, masking or rescaling was applied before scoring. Public screenshots use one pixel per point.
- FFmpeg selects one frame at the given time in seconds and decodes to RGB24. The region is (left, top, right, bottom) in points, excluding the right and bottom edges. Window and region MAE average absolute per-channel error from 0 to 255. The last two columns reflect the share of region pixels with at least one channel differing by 16 or 64 levels. The same [comparison code](../tools/compare.py) also records private 50% overlays and 4× difference maps.
- These scores include compression, color conversion, fonts, clock, cursor, text, dates and imagery. Large areas of solid fill lower the mean. A small error on a nearly empty panel says little about the correctness of a control. The frames do not establish end-to-end operation or a percentage of parity. The timestamps identify reference states. Reproduced states are triggered through local interactions, without replaying the original timeline.

## Findings

- Four more Settings frames cover the pinned headers, idle notch controls, size sliders and calendar row. Pinned headers are included in the window score, above the regional bounds. The recorded menus show the Mac settings, while T-notch-preview and T-notch-options use the build’s idle-hidden display option. The calendar action downloads a file locally. Adjusting title width, header position and row spacing moved Connected agents from 7.469 to 6.833, Connections from 8.322 to 7.665 and Plans and keys from 8.070 to 7.810.
- The two most common neutral fills in the reference S content column measure 26 and 32 in each RGB channel. Decoded T-notifications shows 24 and 29. The app retains the PNG values in Graphite. Scoring uses the decoded RGB without tone corrections.

- Matching the recorded order of all 83 sources, arranging variable-height cards in pairs, adjusting gutters and reproducing the HubSpot hover moved K-source-dialog from 8.680 to 5.335. Regional error was 5.556–5.925 across the four later scroll positions. Badges use original symbols. Provider access remains disconnected.

- Matching the 64, 70 and 90 point rows and section gaps moved T-agent-dock from 8.114 to 6.230 and T-devices from 8.897 to 8.706. T-privacy moved from 9.895 to 7.883 after accounting for used browsers and section alignment. The local host cannot reproduce Mac permissions or sign-ins. N-empty changed from 8.241 to 4.615 with adjusted placement and wrapping.

- Matching Marketplace card heights and spacing reduced regional error from 14.892 to 7.914 for M-browse and from 12.045 to 6.487 for M-specialists. N-card moved from 9.181 to 5.890, N-sign-in from 9.534 to 6.026 and A-model from 9.227 to 6.955. The expanded view uses 14 simulated configuration names, a hover on row nine and 32 point rows. The expanded and searched regions still have high errors (11.213 and 9.263) and the search background has a different conversation. Labels, symbols, sign-in availability and model choices still differ.
- Correcting the sheet header, label wrapping, scroll gutter and account rows reduced P-opencode from 12.474 to 8.984, P-chatgpt from 9.618 to 7.217 and P-key from 9.901 to 8.651. The free model description and Ollama row now occupy 130 and 71 points. The signed-out screen does not establish how a successful connection works. No credentials were created or submitted.
- Eight loading samples in R and A cover pending panels. The test harness holds a real API read open. The measurements only address the captured phase. Focus, animated opacity and time to usable content are separate checks.
- X captures two exchanges and a conditional follow-up. Matching the day separator gap and keeping the stop target clear of the text line moved V-closed from 4.872 to 4.267. In X, replacing the single plan with two different synthetic requests gives the observed three- and four-line user bubbles. The last line of the conditional reply begins at y = 877 (reference 878). X-thinking window MAE moved from 7.702 to 7.370 while its regional MAE increased from 11.213 to 11.548. The responses, explicit Review file action, provider and times differ. There is no reference outcome for approval, denial or persistence. F, W and the U outcomes are excluded from this table because there are no matching native recording frames.

## Reproduce privately

Use private, absolute paths outside this repository for all inputs and outputs. Each letter denotes the corresponding clip in the ledger. A single clip also works. Use `--only R-files R-files-loading` for a subset. Reuse a previously decoded frame directory with `--frames "$OVERLAYS"` in place of all clip arguments. Only the printed measurements belong here.

```sh
python3 -m tools.gallery --private-only --native "$OUTPUT"
python3 -m tools.frames --renders "$OUTPUT" --private-output "$OVERLAYS" \
  --clip K="$K" --clip M="$M" --clip N="$N" --clip T="$T" \
  --clip P="$P" --clip A="$A" --clip L="$L" --clip R="$R" \
  --clip Q="$Q" --clip V="$V" --clip X="$X"
```

## Matched frames

| Key | Seconds | Region in points | Window MAE | Region MAE | Region ≥ 16 | Region ≥ 64 |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| <a name="k-business"></a>[K-business](examples/K-business.png) | 0.80 | (512, 80, 1512, 900) | 3.527 | 4.181 | 2.46% | 1.49% |
| <a name="k-customers"></a>[K-customers](examples/K-customers.png) | 2.60 | (512, 80, 1512, 900) | 4.024 | 5.330 | 3.82% | 2.10% |
| <a name="k-voice"></a>[K-voice](examples/K-voice.png) | 3.25 | (512, 80, 1512, 900) | 3.987 | 5.257 | 3.60% | 2.02% |
| <a name="k-playbooks"></a>[K-playbooks](examples/K-playbooks.png) | 4.10 | (512, 80, 1512, 900) | 4.067 | 5.432 | 3.83% | 2.18% |
| <a name="k-add-memory"></a>[K-add-memory](examples/K-add-memory.png) | 5.10 | (1140, 12, 1716, 1072) | 3.265 | 4.430 | 3.30% | 1.69% |
| <a name="k-add-webpage"></a>[K-add-webpage](examples/K-add-webpage.png) | 6.05 | (1140, 12, 1716, 1072) | 3.567 | 5.360 | 4.02% | 2.13% |
| <a name="k-add-document"></a>[K-add-document](examples/K-add-document.png) | 6.78 | (1140, 12, 1716, 1072) | 3.445 | 4.986 | 3.58% | 1.94% |
| <a name="k-add-image"></a>[K-add-image](examples/K-add-image.png) | 7.60 | (1140, 12, 1716, 1072) | 3.311 | 4.573 | 3.29% | 1.69% |
| <a name="k-learnings"></a>[K-learnings](examples/K-learnings.png) | 9.60 | (512, 80, 1512, 900) | 3.942 | 5.147 | 3.52% | 1.96% |
| <a name="k-to-review"></a>[K-to-review](examples/K-to-review.png) | 10.85 | (512, 80, 1512, 900) | 2.774 | 2.458 | 0.49% | 0.35% |
| <a name="k-sources"></a>[K-sources](examples/K-sources.png) | 12.10 | (512, 80, 1512, 900) | 3.140 | 3.301 | 1.23% | 0.88% |
| <a name="k-source-dialog"></a>[K-source-dialog](examples/K-source-dialog.png) | 12.85 | (480, 24, 1248, 1060) | 3.107 | 5.335 | 6.31% | 3.95% |
| <a name="k-apps-first"></a>[K-apps-first](examples/K-apps-first.png) | 14.10 | (480, 24, 1248, 1060) | 3.351 | 5.925 | 7.06% | 4.55% |
| <a name="k-apps-second"></a>[K-apps-second](examples/K-apps-second.png) | 15.10 | (480, 24, 1248, 1060) | 3.344 | 5.908 | 7.06% | 4.54% |
| <a name="k-apps-third"></a>[K-apps-third](examples/K-apps-third.png) | 15.85 | (480, 24, 1248, 1060) | 3.256 | 5.702 | 6.76% | 4.31% |
| <a name="k-apps-last"></a>[K-apps-last](examples/K-apps-last.png) | 16.85 | (480, 24, 1248, 1060) | 3.194 | 5.556 | 6.64% | 4.27% |
| <a name="m-browse"></a>[M-browse](examples/M-browse.png) | 0.80 | (335, 114, 1435, 1030) | 5.721 | 7.914 | 5.56% | 3.73% |
| <a name="m-specialists"></a>[M-specialists](examples/M-specialists.png) | 4.60 | (335, 120, 1435, 1030) | 4.695 | 6.487 | 4.13% | 2.76% |
| <a name="m-kind"></a>[M-kind](examples/M-kind.png) | 6.55 | (438, 120, 1460, 430) | 2.936 | 4.558 | 2.64% | 1.45% |
| <a name="m-made-by"></a>[M-made-by](examples/M-made-by.png) | 7.65 | (438, 120, 1460, 430) | 2.979 | 4.806 | 2.80% | 1.61% |
| <a name="m-list"></a>[M-list](examples/M-list.png) | 8.60 | (438, 120, 1460, 430) | 2.741 | 3.345 | 1.47% | 0.97% |
| <a name="m-grid"></a>[M-grid](examples/M-grid.png) | 9.65 | (438, 120, 1460, 430) | 2.736 | 3.387 | 1.53% | 0.98% |
| <a name="m-brain"></a>[M-brain](examples/M-brain.png) | 10.60 | (436, 72, 1586, 780) | 3.542 | 4.214 | 1.92% | 1.34% |
| <a name="m-people"></a>[M-people](examples/M-people.png) | 11.44 | (562, 78, 1462, 525) | 3.060 | 4.313 | 2.85% | 1.73% |
| <a name="n-room"></a>[N-room](examples/N-room.png) | 0.95 | (603, 354, 1125, 730) | 2.329 | 7.022 | 5.34% | 2.99% |
| <a name="n-participants"></a>[N-participants](examples/N-participants.png) | 1.95 | (603, 354, 1125, 730) | 2.202 | 5.876 | 3.95% | 1.98% |
| <a name="n-empty"></a>[N-empty](examples/N-empty.png) | 3.40 | (836, 460, 1180, 650) | 2.573 | 4.615 | 3.61% | 1.84% |
| <a name="n-hire"></a>[N-hire](examples/N-hire.png) | 4.72 | (573, 403, 1155, 681) | 2.154 | 6.211 | 4.65% | 2.42% |
| <a name="n-preset"></a>[N-preset](examples/N-preset.png) | 7.00 | (573, 442, 1155, 642) | 1.981 | 5.012 | 2.40% | 0.78% |
| <a name="n-outside"></a>[N-outside](examples/N-outside.png) | 15.30 | (64, 324, 470, 458) | 2.795 | 6.404 | 6.43% | 1.63% |
| <a name="n-card"></a>[N-card](examples/N-card.png) | 17.90 | (639, 205, 1089, 880) | 2.943 | 5.890 | 5.65% | 2.55% |
| <a name="n-methods"></a>[N-methods](examples/N-methods.png) | 18.93 | (639, 602, 1089, 854) | 3.086 | 7.427 | 5.58% | 2.07% |
| <a name="n-sign-in"></a>[N-sign-in](examples/N-sign-in.png) | 20.00 | (639, 205, 1089, 880) | 2.962 | 6.026 | 6.20% | 2.61% |
| <a name="t-notifications"></a>[T-notifications](examples/T-notifications.png) | 2.40 | (668, 96, 1348, 1054) | 4.651 | 7.813 | 6.15% | 3.34% |
| <a name="t-sounds"></a>[T-sounds](examples/T-sounds.png) | 3.55 | (668, 96, 1348, 1054) | 4.541 | 7.016 | 4.66% | 2.74% |
| <a name="t-devices"></a>[T-devices](examples/T-devices.png) | 4.60 | (668, 96, 1348, 1054) | 4.964 | 8.706 | 7.34% | 4.20% |
| <a name="t-privacy"></a>[T-privacy](examples/T-privacy.png) | 6.10 | (668, 96, 1348, 1054) | 4.827 | 7.883 | 6.32% | 3.75% |
| <a name="t-notch-preview"></a>[T-notch-preview](examples/T-notch-preview.png) | 7.35 | (668, 96, 1348, 1054) | 4.697 | 7.510 | 6.56% | 3.43% |
| <a name="t-notch-options"></a>[T-notch-options](examples/T-notch-options.png) | 8.55 | (668, 96, 1348, 1054) | 4.737 | 7.293 | 6.03% | 3.22% |
| <a name="t-plans-and-keys"></a>[T-plans-and-keys](examples/T-plans-and-keys.png) | 9.50 | (668, 96, 1348, 1054) | 4.804 | 7.810 | 5.25% | 3.61% |
| <a name="t-how-agents-run"></a>[T-how-agents-run](examples/T-how-agents-run.png) | 10.60 | (668, 96, 1348, 1054) | 4.801 | 7.804 | 5.92% | 3.66% |
| <a name="t-run-schedules"></a>[T-run-schedules](examples/T-run-schedules.png) | 11.58 | (668, 96, 1348, 1054) | 4.711 | 7.072 | 5.91% | 3.00% |
| <a name="t-connected-agents"></a>[T-connected-agents](examples/T-connected-agents.png) | 12.18 | (668, 96, 1348, 1054) | 4.466 | 6.833 | 4.87% | 2.92% |
| <a name="t-agent-dock"></a>[T-agent-dock](examples/T-agent-dock.png) | 13.00 | (668, 96, 1348, 1054) | 4.309 | 6.230 | 3.40% | 2.15% |
| <a name="t-connections"></a>[T-connections](examples/T-connections.png) | 14.00 | (668, 96, 1348, 1054) | 4.753 | 7.665 | 5.33% | 3.66% |
| <a name="p-opencode"></a>[P-opencode](examples/P-opencode.png) | 2.78 | (1268, 45, 1718, 1105) | 4.857 | 8.984 | 7.22% | 4.56% |
| <a name="p-key"></a>[P-key](examples/P-key.png) | 5.07 | (1268, 45, 1718, 1105) | 4.760 | 8.651 | 7.09% | 4.37% |
| <a name="p-chatgpt"></a>[P-chatgpt](examples/P-chatgpt.png) | 10.18 | (1268, 45, 1718, 1105) | 4.422 | 7.217 | 5.76% | 3.32% |
| <a name="p-claude"></a>[P-claude](examples/P-claude.png) | 12.53 | (1268, 45, 1718, 1105) | 3.967 | 5.415 | 3.82% | 2.07% |
| <a name="p-google"></a>[P-google](examples/P-google.png) | 14.68 | (1268, 45, 1718, 1105) | 3.997 | 5.515 | 3.90% | 2.14% |
| <a name="p-grok"></a>[P-grok](examples/P-grok.png) | 16.46 | (1268, 45, 1718, 1105) | 3.937 | 5.255 | 3.64% | 1.96% |
| <a name="a-overview"></a>[A-overview](examples/A-overview.png) | 10.82 | (1275, 40, 1656, 1054) | 4.359 | 3.332 | 2.85% | 1.89% |
| <a name="a-runs-on"></a>[A-runs-on](examples/A-runs-on.png) | 11.75 | (1275, 40, 1656, 1054) | 4.121 | 2.189 | 2.12% | 1.31% |
| <a name="a-model"></a>[A-model](examples/A-model.png) | 14.15 | (672, 150, 1058, 935) | 3.443 | 6.955 | 6.02% | 3.25% |
| <a name="a-expanded"></a>[A-expanded](examples/A-expanded.png) | 14.90 | (672, 150, 1058, 935) | 4.128 | 11.213 | 8.70% | 6.01% |
| <a name="a-thinking"></a>[A-thinking](examples/A-thinking.png) | 16.98 | (1275, 40, 1656, 1054) | 3.942 | 1.323 | 1.15% | 0.75% |
| <a name="a-permission"></a>[A-permission](examples/A-permission.png) | 19.85 | (1275, 40, 1656, 1054) | 4.294 | 3.028 | 3.55% | 1.23% |
| <a name="l-usage"></a>[L-usage](examples/L-usage.png) | 3.20 | (1275, 73, 1656, 1087) | 7.539 | 1.624 | 1.54% | 0.99% |
| <a name="l-overview"></a>[L-overview](examples/L-overview.png) | 7.35 | (1275, 73, 1656, 1087) | 7.896 | 3.395 | 2.92% | 1.92% |
| <a name="l-runs-on"></a>[L-runs-on](examples/L-runs-on.png) | 8.15 | (1275, 73, 1656, 1087) | 7.655 | 2.232 | 2.17% | 1.33% |
| <a name="l-model"></a>[L-model](examples/L-model.png) | 12.72 | (672, 150, 1058, 935) | 4.686 | 9.263 | 8.39% | 4.59% |
| <a name="l-thinking"></a>[L-thinking](examples/L-thinking.png) | 14.70 | (1275, 73, 1656, 1087) | 7.489 | 1.366 | 1.20% | 0.77% |
| <a name="l-permission"></a>[L-permission](examples/L-permission.png) | 17.20 | (1275, 73, 1656, 1087) | 7.826 | 3.049 | 3.56% | 1.23% |
| <a name="r-computer-loading"></a>[R-computer-loading](examples/R-computer-loading.png) | 2.08 | (1275, 40, 1656, 1054) | 3.766 | 0.452 | 0.12% | 0.10% |
| <a name="r-files-loading"></a>[R-files-loading](examples/R-files-loading.png) | 3.42 | (1275, 40, 1656, 1054) | 3.788 | 0.566 | 0.07% | 0.05% |
| <a name="r-drafts-loading"></a>[R-drafts-loading](examples/R-drafts-loading.png) | 4.96 | (1275, 40, 1656, 1054) | 3.828 | 0.756 | 0.08% | 0.05% |
| <a name="r-side-chat-loading"></a>[R-side-chat-loading](examples/R-side-chat-loading.png) | 5.82 | (1275, 40, 1656, 1054) | 3.793 | 0.590 | 0.14% | 0.11% |
| <a name="r-schedules-loading"></a>[R-schedules-loading](examples/R-schedules-loading.png) | 8.48 | (1275, 40, 1656, 1054) | 3.820 | 0.721 | 0.28% | 0.21% |
| <a name="a-memory-loading"></a>[A-memory-loading](examples/A-memory-loading.png) | 2.88 | (1275, 40, 1656, 1054) | 3.739 | 0.325 | 0.10% | 0.07% |
| <a name="a-skills-loading"></a>[A-skills-loading](examples/A-skills-loading.png) | 4.53 | (1275, 40, 1656, 1054) | 3.756 | 0.414 | 0.09% | 0.07% |
| <a name="a-apps-loading"></a>[A-apps-loading](examples/A-apps-loading.png) | 9.08 | (1275, 40, 1656, 1054) | 3.747 | 0.370 | 0.07% | 0.05% |
| <a name="r-browser"></a>[R-browser](examples/R-browser.png) | 1.65 | (1175, 40, 1656, 1054) | 5.033 | 5.648 | 1.84% | 1.11% |
| <a name="r-computer"></a>[R-computer](examples/R-computer.png) | 2.75 | (1275, 40, 1656, 1054) | 4.123 | 2.185 | 1.84% | 1.33% |
| <a name="r-files"></a>[R-files](examples/R-files.png) | 4.10 | (1275, 40, 1656, 1054) | 3.881 | 1.019 | 0.88% | 0.66% |
| <a name="r-drafts"></a>[R-drafts](examples/R-drafts.png) | 5.30 | (1275, 40, 1656, 1054) | 3.754 | 0.396 | 0.42% | 0.24% |
| <a name="r-side-chat"></a>[R-side-chat](examples/R-side-chat.png) | 6.93 | (1275, 40, 1656, 1054) | 4.059 | 1.878 | 1.71% | 1.19% |
| <a name="r-schedules"></a>[R-schedules](examples/R-schedules.png) | 9.00 | (1275, 40, 1656, 1054) | 3.873 | 0.981 | 0.77% | 0.57% |
| <a name="r-memory"></a>[R-memory](examples/R-memory.png) | 9.74 | (1275, 40, 1656, 1054) | 3.869 | 0.957 | 0.85% | 0.57% |
| <a name="r-skills"></a>[R-skills](examples/R-skills.png) | 10.78 | (1275, 40, 1656, 1054) | 3.899 | 1.095 | 0.98% | 0.68% |
| <a name="r-apps"></a>[R-apps](examples/R-apps.png) | 12.40 | (1275, 40, 1656, 1054) | 3.966 | 1.424 | 1.40% | 0.97% |
| <a name="q-prefill"></a>[Q-prefill](examples/Q-prefill.png) | 5.20 | (384, 900, 1238, 1050) | 3.943 | 6.440 | 2.54% | 1.42% |
| <a name="q-memory"></a>[Q-memory](examples/Q-memory.png) | 7.62 | (1275, 40, 1656, 1054) | 3.936 | 1.281 | 1.29% | 0.51% |
| <a name="q-side"></a>[Q-side](examples/Q-side.png) | 11.15 | (1275, 40, 1656, 1054) | 4.072 | 1.939 | 1.73% | 0.98% |
| <a name="q-menu"></a>[Q-menu](examples/Q-menu.png) | 12.10 | (1275, 40, 1656, 1054) | 4.463 | 3.845 | 4.59% | 1.37% |
| <a name="q-page"></a>[Q-page](examples/Q-page.png) | 14.50 | (296, 40, 1656, 1054) | 3.495 | 2.991 | 0.73% | 0.51% |
| <a name="v-open"></a>[V-open](examples/V-open.png) | 0.60 | (1175, 40, 1656, 1054) | 5.407 | 5.667 | 1.84% | 1.12% |
| <a name="v-closed"></a>[V-closed](examples/V-closed.png) | 1.80 | (296, 40, 1656, 1054) | 4.445 | 4.267 | 1.73% | 1.21% |
| <a name="v-reopened"></a>[V-reopened](examples/V-reopened.png) | 3.62 | (1175, 40, 1656, 1054) | 5.414 | 5.667 | 1.84% | 1.12% |
| <a name="v-computer"></a>[V-computer](examples/V-computer.png) | 4.68 | (1275, 40, 1656, 1054) | 4.498 | 2.207 | 1.86% | 1.34% |
| <a name="v-files"></a>[V-files](examples/V-files.png) | 5.66 | (1275, 40, 1656, 1054) | 4.259 | 1.041 | 0.90% | 0.68% |
| <a name="x-chat"></a>[X-chat](examples/X-chat.png) | 0.35 | (605, 708, 1315, 1078) | 7.325 | 12.905 | 7.31% | 5.36% |
| <a name="x-thinking"></a>[X-thinking](examples/X-thinking.png) | 5.80 | (605, 750, 1315, 1078) | 7.370 | 11.548 | 6.72% | 4.78% |
