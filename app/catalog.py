"""Factual labels and associations from docs/REFERENCE.md, with original summaries."""

import csv
from .store import ROOT

AREAS = ["Business", "Customers", "People", "Voice", "Playbooks", "Learnings"]
KINDS = ["Pages", "Images", "Video", "Audio", "Documents", "Text and code"]
FACES = [
    "orbit", "calendar", "search", "pen", "shield", "megaphone", "tag", "receipt",
    "calculator", "clipboard", "badge", "heart", "inbox", "chart", "bug", "camera",
    "bank", "bubble", "cup", "page", "plane", "star",
]


def specialist(name, group, face, title, purpose, apps="", task="brief"):
    return dict(name=name, group=group, face=face, title=title, purpose=purpose,
                apps=apps.split(",") if apps else [], task=task)


LEAD = specialist("Linus", "Operations", "orbit", "Chief of staff",
                  "Organizes your work, searches the Brain and delegates to your agents.")
SPECIALISTS = [
    specialist("Meeting prep", "Operations", "calendar", "Meeting planner",
               "Collects background and questions for your next conversation.",
               "Google Calendar,Gmail,HubSpot"),
    specialist("Research partner", "Sales and growth", "search", "Research analyst",
               "Researches open questions in the files and knowledge you share, then assembles a brief with sources for review."),
    specialist("Company writer", "Making things", "pen", "Writer",
               "Drafts in your company’s voice using the examples and knowledge you’ve shared.", task="draft"),
    specialist("Security review", "Engineering and data", "shield", "Questionnaire specialist",
               "Finds approved company answers for customer questionnaires.", "Notion,Gmail"),
    specialist("Launch desk", "Sales and growth", "megaphone", "Launch planner",
               "Organizes release notes and announcement drafts.", "Slack,Notion", "draft"),
    specialist("Pricing desk", "Sales and growth", "tag", "Pricing analyst",
               "Checks discounts and prices against the agreed terms.", "HubSpot"),
    specialist("Collections", "Money", "receipt", "Collections specialist",
               "Prepares reminders for invoices that are past due.", "Stripe,Gmail", "draft"),
    specialist("Bookkeeper", "Money", "calculator", "Bookkeeper",
               "Organizes payments and adjustments for the monthly close.", "Stripe"),
    specialist("Ops runner", "Operations", "clipboard", "Operations coordinator",
               "Extracts follow-ups from meeting notes.", "Linear,Slack", "actions"),
    specialist("Recruiter", "People and support", "badge", "Recruiting coordinator",
               "Organizes interview notes and candidate follow-ups.", "Gmail,Google Calendar"),
    specialist("Customer success", "People and support", "heart", "Account partner",
               "Reviews account history and flags risks to a renewal.", "HubSpot,Gmail"),
    specialist("Inbox triage", "People and support", "inbox", "Inbox assistant",
               "Groups mail by urgency and prepares replies.", "Gmail", "actions"),
    specialist("Weekly numbers", "Engineering and data", "chart", "Reporting analyst",
               "Reviews weekly revenue and customer changes.", "Stripe,Gmail"),
    specialist("Bug triage", "Engineering and data", "bug", "Issue coordinator",
               "Turns issue reports into prioritized next steps.", "Linear,Slack", "actions"),
    specialist("Social", "Making things", "camera", "Social editor",
               "Outlines the week’s posts and drafts captions.", "Slack", "draft"),
]


def team(name, purpose, roles, faces, apps):
    members = []
    for role, face in zip(roles.split(","), faces.split(","), strict=True):
        known = next((s for s in SPECIALISTS if s["name"] == role), None)
        members.append(known or specialist(role, name, face, role,
                                            f"Handles {role.lower()} work for {name}.", apps))
    return dict(name=name, purpose=purpose, agents=members, apps=apps.split(","))


TEAMS = [
    team("Sales team", "Find prospects, prepare for calls and put together quotes for review.",
         "Sales lead,Prospector,Meeting prep,Deal desk,Follow-up",
         "cup,search,calendar,page,plane", "HubSpot,Gmail,Google Calendar"),
    team("Content studio", "Plan the week, write posts in your voice and prepare responses.",
         "Content lead,Writer,Social,Community", "megaphone,pen,camera,bubble", "Notion,Slack"),
    team("Finance team", "Follow up on overdue bills, close the books and review the week.",
         "Finance lead,Ledger,Bookkeeper,Weekly numbers", "bank,receipt,calculator,chart", "Stripe,Gmail"),
    team("Customer support", "Sort incoming requests, draft answers and flag exceptions.",
         "Support,Triage,Answers,Escalations", "heart,inbox,bubble,star", "Slack,Gmail,Notion"),
    team("Recruiting", "Source and review candidates, then plan interviews.",
         "Hiring lead,Sourcer,Screener,Scheduler", "badge,search,clipboard,calendar", "Gmail,Google Calendar"),
    team("Investor updates", "Prepare a progress update and a list of recipients.",
         "Update editor,Metrics,Investor list", "pen,chart,page", "Stripe,Notion,Gmail"),
]

# Finance is the only team with schedule details in the reference guide.
for template in TEAMS:
    template["schedules"] = []
    if template["name"] == "Finance team":
        template["schedules"] = [
            dict(name="Monday’s numbers", role="Weekly numbers", at="08:00", days=[0],
                 prompt="/search revenue spend weekly numbers"),
            dict(name="Overdue invoices", role="Ledger", at="09:30", days=[0, 1, 2, 3, 4],
                 prompt="/search overdue invoices"),
        ]

SKILLS = {
    "Revenue report": "Organize revenue by source. Flag missing periods and compare the totals.",
    "Investor update": "Summarize progress, risks, key metrics and specific asks for investors.",
    "Pipeline review": "Group opportunities by stage and identify missing next steps.",
    "Cash position brief": "Separate paid, overdue, expected and disputed amounts.",
    "Calendar prep": "List topics, relevant context, attendees and unresolved questions.",
    "Customer health check": "Review account history, renewal terms and outstanding issues.",
    "LinkedIn post": "Draft a short public update in a conversational voice without posting.",
    "sales-outreach": "Write an introduction, a relevant question and a clear invitation to talk.",
    "content-marketing": "Prepare a content outline for the supplied audience.",
    "deep-research-digest": "Use source references, compare evidence and mark unanswered questions.",
    "competitor-analysis": "Compare products, positioning and terms using supplied evidence.",
    "inbox-triage": "Group correspondence by urgency and list required responses.",
    "x-post": "Write a concise social post. Keep it as a draft.",
    "x-article": "Draft a longer article with headings. Do not publish.",
    "refresh-active-page": "Review the supplied document and propose revisions.",
}

with (ROOT.parent / "docs" / "connector-index.tsv").open(encoding="utf-8") as source:
    APPS = [dict(name=r["App"], category=r["Category"], status=r["Listing"],
                 sourcePosition=int(r["Source position"]) if r["Listing"] == "listed" else 0,
                 icon=r["Icon"], tint=r["Tint"],
                 description=r["Control description"] if r["Listing"] == "listed" else "")
            for r in csv.DictReader(source, delimiter="\t")]

# An export reader may send only these identifiers, never text from a chat.
DISCOVERY_RULES = {
    "short": "Keep the answer concise.",
    "sources": "Cite the sources you use.",
    "bullets": "Present key points as a list.",
    "plain": "Use plain language.",
    "summary": "Begin with a short summary.",
    "table": "Present comparisons in a table.",
    "draft": "Keep this work in draft form for review.",
    "questions": "Ask for missing details before proceeding.",
}

CATALOG = dict(discoveryRules=DISCOVERY_RULES, agents=SPECIALISTS, teams=TEAMS, skills=SKILLS, apps=APPS,
               areas=AREAS, kinds=KINDS, faces=FACES)
