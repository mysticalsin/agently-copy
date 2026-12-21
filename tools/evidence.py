"""Public gallery links. The source captures and their filenames stay out of Git."""

from .frames import SAMPLES


# Use stable feature identifiers instead of matching localized button text.
FEATURES = {
    "Frame": "H",
    "FindConsent": "U-find U-find-choice",
    "FindMinimum": "U-find-minimum",
    "FindReview": "U-find-list U-find-rules U-find-team",
    "FindHire": "U-find-hired",
    "FindAgain": "U-find-reminder",
    "FirstRun": "U-welcome U-create",
    "SetupModel": "U-first-model",
    "SetupWebsite": "U-first-site",
    "SetupApps": "U-first-apps U-first-follow",
    "Permissions": "U-first-device",
    "SetupAgents": "U-first-agents U-first-card",
    "Browser": "B R-browser U-browser-blocked",
    "Canvas": "C",
    "DayAgenda": "U-agenda",
    "ReviewLine": "U-overview-review",
    "OldKinds": "U-account",
    "OldNote": "U-note-flag U-note-check",
    "OldChoice": "U-note-updated U-note-history",
    "SiteScope": "U-site-form",
    "SitePlan": "U-site-progress U-site-report U-site-source",
    "SiteControls": "U-site-pause U-site-frequency U-site-disconnect",
    "PagePrivate": "U-page-open U-page-chat",
    "PageEdit": "U-page-tools U-page-review U-page-full",
    "PageUndo": "U-page-revised U-page-history U-page-undo",
    "PageScope": "U-page-share",
    "NoteSingle": "U-note-float U-note-replacement U-note-proposal",
    "NoteForget": "U-note-removal U-note-confirm",
    "ReviewFile": "U-unreadable",
    "ContactForget": "U-contact U-forget",
    "SharedReview": "U-review-person",
    "NeedsCompact": "U-compact",
    "NeedsAgent": "U-inbox",
    "NeedsMenu": "U-ranking",
    "ScheduleLanguage": "U-when",
    "ScheduleRow": "U-schedule-row",
    "ScheduleChange": "U-before-after",
    "ScheduleAway": "U-skipped",
    "ScheduleGaps": "U-gaps",
    "ScheduleShare": "U-share-schedule",
    "Customize": "C-customize",
    "Look": "S",
    "Overview": "M-brain",
    "Business": "K-business",
    "Customers": "K-customers",
    "Directory": "M-people",
    "Voice": "K-voice",
    "Playbooks": "K-playbooks",
    "MemoryForm": "K-add-memory",
    "WebForm": "K-add-webpage",
    "DocForm": "K-add-document",
    "ImageForm": "K-add-image",
    "Learnings": "K-learnings",
    "Review": "K-to-review",
    "Sources": "K-sources",
    "SourcePicker": "K-source-dialog",
    "Market": "M-browse",
    "AllTeams": "M-teams",
    "Hire": "M-agents M-specialists",
    "SkillList": "M-skills",
    "AppList": "M-apps",
    "YourAgents": "M-yours",
    "Kind": "M-kind",
    "Maker": "M-made-by",
    "View": "M-grid M-list",
    "RoomPrompt": "N-empty N-room N-participants",
    "HirePrompt": "N-hire N-preset",
    "OutsidePrompt": "N-outside N-card N-methods N-sign-in",
    "AboutAgent": "R-agent",
    "Computer": "R-computer",
    "Files": "R-files",
    "DraftEmpty": "R-drafts",
    "MailCompose": "U-mail-compose U-mail-chat",
    "MailReview": "U-mail-rail U-mail-review",
    "MailCanvas": "U-mail-canvas U-mail-defer",
    "MailReplace": "U-mail-replace",
    "MailExport": "U-mail-file",
    "Side": "R-side-chat",
    "Schedules": "R-schedules",
    "Memory": "R-memory",
    "SkillsRail": "R-skills",
    "AppsRail": "R-apps",
    "SchedulePrefill": "Q-prefill",
    "Tell": "Q-memory",
    "SideStart": "Q-side",
    "SideOpen": "Q-menu Q-page",
    "AgentSettings": "A-overview L-overview",
    "AgentPlace": "A-runs-on L-runs-on",
    "ModelSheet": "A-model A-expanded",
    "ModelFilter": "L-model",
    "Effort": "A-thinking L-thinking",
    "AgentPermission": "A-permission L-permission",
    "Usage": "L-usage",
    "Profile": "T-profile",
    "Notify": "T-notifications T-sounds",
    "Devices": "T-devices",
    "Privacy": "T-privacy",
    "Linus": "T-linus",
    "NotchSettings": "T-notch T-notch-on U-notch-card",
    "Plans": "T-plans-and-keys",
    "RunDefaults": "T-how-agents-run",
    "Connected": "T-connected-agents",
    "DockSettings": "T-agent-dock",
    "Billing": "T-billing",
    "Connections": "T-connections",
    "ExportScope": "U-export-request U-export-ready",
    "ExportRequest": "U-export-queued U-export-remove",
    "MCPShared": "U-shared-brain",
    "CustomName": "U-connect-tool",
    "CustomAuth": "U-tool-blocked",
    "CustomTools": "U-tools U-tool-rail",
    "CustomReview": "U-tool-input U-tool-review U-tool-receipt",
    "CustomFailure": "U-tool-error",
    "WorkspaceReport": "W-workspace W-invite W-delete",
    "PlanCheck": "P-opencode",
    "PlanKey": "P-key",
    "PlanAccounts": "P-chatgpt",
    "PlanInstall": "P-claude P-google P-grok",
    "DockChat": "F F-detail F-steps F-menu",
    "Queue": "V-queued",
    "Transitions": "V-open V-closed V-reopened V-computer V-files",
    "PlainConfirmation": "X-chat X-thinking X-followup",
    "Approval": "U-approval U-draft-approval",
    "Split": "U-split U-eight",
    "Import": "U-import",
    "ImportReview": "U-import-review U-import-hire U-import-summary",
    "AgentShare": "U-copy",
    "ReadAll": "U-show-all U-read-to-end",
    "Revise": "U-alternative",
    "ScheduleDecision": "U-schedule-question U-schedule-review U-schedule-card",
    "Receipt": "U-receipt U-result",
    "Preview": "U-preview",
    "Workflow": "U-workflow U-proposal",
    "WorkflowCards": "U-cards U-review U-check U-report",
    "RoomStatus": "U-denied U-feedback",
    "DockWindow": "U-window",
    "NoticePause": "T-pause",
    "SettingList": "U-search-setting",
    "Skeleton": ("R-computer-loading R-files-loading R-drafts-loading R-side-chat-loading "
                 "R-schedules-loading A-memory-loading A-skills-loading A-apps-loading"),
    "Offline": "U-offline U-reconnect",
}
BY_KEY = {k: feature for feature, keys in FEATURES.items() for k in keys.split()}


def evidence(key):
    """Positive evidence only. A local screenshot alone proves no reference state."""
    if key in {"H", "B", "C", "S"}:
        return "[PNG](COMPARISONS.md)"
    if key in SAMPLES:
        stamp, _ = SAMPLES[key]
        return f"[{key[0]} {stamp:.2f} s](FRAMES.md#{key.lower()})"
    if key in {"F", "F-detail"}:
        return "[Inline F](REFERENCE.md#follow-up-examples)"
    if key.startswith("W-"):
        return "[User report](REFERENCE.md#follow-up-examples)"
    if key == "T-sounds":
        return "T scroll"
    if key in {"T-notch", "T-notch-on"}:
        return "[T, different host](REFERENCE.md#settings-measurements)"
    return "Local only"


def row(key, caption):
    feature = BY_KEY[key]
    return (f"| {key} | [{caption}](examples/{key}.png) | {evidence(key)} | "
            f"[{feature}](PARITY.md#{feature.lower()}) |")
