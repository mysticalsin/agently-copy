"""Profile preferences, roster-aware shortcuts and visible activity."""

import re

from playwright.sync_api import expect

from tests.ui_base import BrowserCase


class ProfileUI(BrowserCase):
    def test_shortcut_follows_visible_roster(self):
        self.seed()
        p = self.p
        for name in ["Willow", "Brook"]:
            self.server.act(self.wid, "agent.hire", name=name, purpose="Study trails.")
        rows = p.locator(".roster-row")
        expect(rows).to_have_count(2)
        chat = p.locator(".conversation")
        p.keyboard.press("Control+2")
        expect(chat).to_have_accessible_name("Willow")
        p.keyboard.press("Control+3")
        expect(chat).to_have_accessible_name("Brook")
        chat.locator(".composer textarea").fill("/today")
        chat.locator(".composer textarea").press("Enter")
        expect(rows.first).to_contain_text("Brook")
        p.keyboard.press("Control+1")
        expect(chat).to_have_accessible_name("Linus")
        p.keyboard.press("Control+2")
        expect(chat).to_have_accessible_name("Brook")
        self.click("Filter agents")
        self.choose("Workspace")
        expect(rows).to_have_count(0)
        p.keyboard.press("Control+1")
        expect(chat).to_have_accessible_name("Linus")
        p.keyboard.press("Control+2")
        expect(chat).to_have_accessible_name("Linus")
        self.click("Filter agents")
        self.choose("A–Z")
        p.keyboard.press("Meta+3")
        expect(chat).to_have_accessible_name("Willow")
        p.keyboard.press("Control+Shift+2")
        expect(chat).to_have_accessible_name("Willow")

    def test_notch_shortcut_capture_validation_restore_and_switch(self):
        self.seed("settings/profile", notch=True)
        p = self.p
        self.click("Change", p.locator(".key-settings"))
        target = self.dialog.locator(".record-key")
        expect(target).to_be_focused()
        save = self.dialog.get_by_role("button", name="Save shortcut")
        p.keyboard.press("B")
        expect(save).to_be_disabled()
        p.keyboard.press("Control+k")
        expect(target).to_contain_text("already")
        expect(save).to_be_disabled()
        p.keyboard.press("Alt+Shift+u")
        expect(target).to_have_text("⌥ ⇧ U")
        p.keyboard.press("Escape")
        expect(self.dialog).to_have_count(0)
        trigger = p.get_by_role("button", name="Agent activity")
        expect(trigger).to_have_attribute("aria-keyshortcuts", "Alt+Space")
        self.click("Change", p.locator(".key-settings"))
        p.keyboard.press("Alt+Shift+u")
        save.click()
        expect(trigger).to_have_attribute("aria-keyshortcuts", "Alt+Shift+U")
        p.reload()
        expect(trigger).to_have_attribute("aria-keyshortcuts", "Alt+Shift+U")
        p.keyboard.press("Alt+Space")
        expect(trigger).to_have_attribute("aria-expanded", "false")
        p.keyboard.press("Alt+Shift+u")
        expect(trigger).to_have_attribute("aria-expanded", "true")
        p.keyboard.press("Escape")
        expect(trigger).to_have_attribute("aria-expanded", "false")
        p.keyboard.press("Control+/")
        expect(self.dialog).to_contain_text("⌥ ⇧ U")
        p.keyboard.press("Escape")
        toggle = p.get_by_role("switch", name="Notch shortcut")
        toggle.click()
        expect(toggle).to_have_attribute("aria-checked", "false")
        p.keyboard.press("Alt+Shift+u")
        expect(trigger).to_have_attribute("aria-expanded", "false")
        self.click("Use default")
        expect(p.locator(".key-settings kbd")).to_have_text("⌥ Space")
        toggle.click()
        expect(trigger).to_have_attribute("aria-keyshortcuts", "Alt+Space")

    def test_year_counts_boundaries_messages_and_reported_usage(self):
        self.seed("settings/profile")
        # Use a known local DST change in America/Los_Angeles. 07:00 UTC on
        # March 10 is midnight, only 23 hours after the preceding midnight.
        report = self.p.evaluate("""async () => {
          const {summarize,day}=await import('./activity-data.js')
          const {useZone}=await import('./time.js')
          useZone('America/Los_Angeles')
          const at=Date.parse('2025-03-10T11:00Z')
          const start=Date.parse('2025-03-09T08:00Z')
          const today=Date.parse('2025-03-10T07:00Z')
          const mine={owner:'a',prompt:'Hello',created:start,id:'test',agentName:'Reader'}
          const aggregate=summarize([
            {...mine,created:start-1},
            {...mine,answer:'A reply',answerAt:today},
            {...mine,created:today-1,usage:{prompt_eval_count:2,eval_count:8},usageAt:today},
            {...mine,created:at-364*day},
            {...mine,created:at-365*day},
            {...mine,created:at+1},
            {...mine,schedule:'once',usage:{prompt_eval_count:4,eval_count:0},usageAt:today},
            {...mine,retryOf:'x',usage:{prompt_eval_count:3},usageAt:today},
            {...mine,parentJob:'x'}, {...mine,toolCall:{name:'Read'}}, {...mine,proposal:{tool:'email'}},
            {...mine,owner:'b',usage:{prompt_eval_count:99,eval_count:22},usageAt:today}
          ],'a',at)
          const {days,messages,active,peak,tokens,counts,streak,incomplete}=aggregate
          const noToday=summarize([mine],'a',at)
          return {size:days.length,messages,active,streak,tokens,counts,incomplete,peak:peak.messages,
            recent:days.slice(-3).map(d=>d.messages),yesterday:noToday.streak}
        }""")
        self.assertEqual(report, dict(size=365, messages=5, active=4, streak=3, tokens=14, counts=2,
                                      incomplete=1, peak=2, recent=[1, 2, 1], yesterday=1))

    def test_empty_calendar_keyboard_and_return_to_live_run(self):
        self.seed("settings/profile")
        p = self.p
        days = p.locator("button.day-dot")
        expect(days).to_have_count(365)
        expect(p.locator(".activity-note")).to_contain_text("starts with a message")
        expect(p.locator(".activity-summary strong").last).to_have_text("—")
        days.last.focus()
        p.keyboard.press("ArrowLeft")
        expect(days.nth(357)).to_be_focused()
        p.keyboard.press("ArrowUp")
        expect(days.nth(356)).to_be_focused()
        p.keyboard.press("Home")
        expect(days.first).to_be_focused()
        p.keyboard.press("Enter")
        expect(self.dialog).to_contain_text("No recorded activity")
        p.keyboard.press("Escape")
        expect(days.first).to_be_focused()
        p.keyboard.press("End")
        expect(days.last).to_be_focused()
        t = self.entries("thread")[0]
        self.server.act(self.wid, "job.send", thread=t["id"], prompt="/today")
        today = p.locator("button.day-dot[aria-current=date]")
        expect(today).to_have_accessible_name(re.compile("1 message$"))
        expect(today).to_be_focused()
        expect(p.locator(".activity-dots button[tabindex='0']")).to_have_count(1)
        expect(p.locator(".activity-summary strong").first).to_have_text("1")
        today.press("Enter")
        expect(self.dialog.locator(".activity-event")).to_contain_text("/today")
        self.dialog.locator(".activity-event").click()
        expect(p.locator(".conversation .sent")).to_have_text("/today")
        expect(p.locator(".turn")).to_be_focused()
        # A worker completion or unrelated workspace poll must not strand focus on <body>.
        self.server.act(self.wid, "agent.hire", name="Reader", purpose="Review reports")
        expect(p.locator(".roster-row")).to_contain_text("Reader")
        expect(p.locator(".turn")).to_be_focused()
