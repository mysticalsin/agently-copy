"""Inventory every listed source across the five resting positions in clip K."""

import unittest
from pathlib import Path

from playwright.sync_api import expect

from app.catalog import APPS
from tests.ui_base import BrowserCase

# Left then right. These are screen observations, independent of the public
# integration directory order and of the in-app sort.
ROWS = [
    ["HubSpot","Slack"],
    ["Outlook","Superhuman"],
    ["Gmail","Notion"],
    ["Google Calendar","Stripe"],
    ["Linear","Intercom"],
    ["Google Drive","GitHub"],
    ["X (Twitter)","LinkedIn"],
    ["Jira","Jira Data Center"],
    ["Confluence","Asana"],
    ["Attio","Dropbox"],
    ["Airtable","Gong"],
    ["Fireflies","Granola"],
    ["Freshdesk","Coda"],
    ["Ashby","Apollo"],
    ["ActiveCampaign","Klaviyo"],
    ["SendGrid","Instantly"],
    ["Kustomer","Mixpanel"],
    ["Amplitude","PostHog"],
    ["Metabase","Datadog"],
    ["Expensify","Make"],
    ["Cal.com","Shortcut"],
    ["Luma","Twilio"],
    ["Discourse","Chargebee"],
    ["WooCommerce","Recharge"],
    ["Greenhouse","HiBob"],
    ["Lattice","Teamtailor"],
    ["Workable","Salesforce"],
    ["Calendly","GitLab"],
    ["GitLab (self-managed)","Front"],
    ["Gorgias","Lever"],
    ["BambooHR","SHOPLINE"],
    ["Shopify","Copper"],
    ["PandaDoc","Brevo"],
    ["Braze","Customer.io"],
    ["Loops","Canny"],
    ["Plain","Crisp"],
    ["Pendo","Grafana"],
    ["Cloudflare","Vercel"],
    ["Supabase","incident.io"],
    ["Jotform","Telegram"],
    ["Paddle","Google Search Console"],
    ["Google Analytics"],
]
ORDER = [name for row in ROWS for name in row]


class SourceIndex(unittest.TestCase):
    def test_all_picker_apps_have_a_single_position_description_and_renderable_symbol(self):
        symbols = (Path(__file__).parents[1]/"web"/"symbols.svg").read_text()
        self.assertEqual(len({app["name"] for app in APPS}), 110)
        listed = sorted((a for a in APPS if a["status"] == "listed"), key=lambda a: a["sourcePosition"])
        self.assertEqual([a["name"] for a in listed], ORDER)
        self.assertEqual([a["sourcePosition"] for a in listed], list(range(1, 84)))
        self.assertFalse(any(a["sourcePosition"] for a in APPS if a["status"] == "coming"))
        self.assertEqual(len({a["description"] for a in listed}), 83)
        for app in listed:
            self.assertIn('id="'+app["icon"]+'"', symbols)
            self.assertRegex(app["tint"], "^#[0-9a-f]{6}$")
            self.assertTrue(app["description"])


class DirectoryPicker(BrowserCase):
    def test_source_positions_scroll_search_empty_and_disconnected_keyboard_detail(self):
        self.p = self.new_tab(width=1728, height=1084, scale=2)
        self.seed("brain/sources")
        self.click("Add a source")
        p = self.p
        search = self.dialog.get_by_role("searchbox")
        expect(search).to_be_focused()
        p.wait_for_function("()=>document.querySelector('dialog').getAnimations().length===0")
        self.assertEqual(self.dialog.bounding_box(), dict(x=480, y=24, width=768, height=1036))
        grid = p.locator(".source-choices")
        apps = grid.locator("section+section .pick-row")
        expect(apps).to_have_count(83)
        self.assertEqual(apps.locator("b").all_text_contents(), ORDER)
        for offset, key, y, height in [(0, "HubSpot", 366, 70), (453, "Apollo", 839, 70),
                                      (953, "Shortcut", 845, 70), (1553, "Lever", 891, 70),
                                      (2302, "Telegram", 842, 54)]:
            grid.evaluate("(el,y)=>el.scrollTop=y", offset)
            rect = grid.locator(f'[data-key="{key}"]').bounding_box()
            self.assertAlmostEqual(rect["y"], y, delta=1.5, msg=key)
            self.assertAlmostEqual(rect["height"], height, delta=1, msg=key)
        search.fill("No such service")
        expect(self.dialog.get_by_text("No sources found.")).to_be_visible()
        expect(self.dialog.get_by_role("status")).to_have_text("0 results")
        search.fill("Gmail")
        expect(self.dialog.get_by_role("status")).to_have_text("1 result")
        search.press("ArrowDown")
        row = grid.locator('[data-key="Gmail"]')
        expect(row).to_be_focused()
        row.press("Enter")
        expect(self.dialog).to_have_accessible_name("Gmail")
        expect(self.dialog).to_contain_text("Disconnected")
        self.assertFalse(self.entries("source"))
