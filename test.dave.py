import unittest
import sys
import os

# Make app importable
sys.path.insert(0, os.path.dirname(__file__))

from app import (
    detect_lang,
    human_reply,
    calc_total,
    plans_text,
    format_booking,
    get_user_bookings,
    PLANS,
    UPGRADE_COST,
    data
)

class TestLanguageDetection(unittest.TestCase):
    def test_english(self):
        self.assertEqual(detect_lang("Hello how are you"), "English")

    def test_pidgin(self):
        self.assertEqual(detect_lang("How far, wetin dey?"), "Pidgin")
        self.assertEqual(detect_lang("Abeg help me"), "Pidgin")
        self.assertEqual(detect_lang("Wahala no dey"), "Pidgin")

    def test_spanish(self):
        self.assertEqual(detect_lang("Hola quiero reservar"), "Spanish")
        self.assertEqual(detect_lang("Gracias amigo"), "Spanish")

    def test_french(self):
        self.assertEqual(detect_lang("Bonjour merci"), "French")

    def test_yoruba(self):
        self.assertEqual(detect_lang("Bawo, mo fe book"), "Yoruba")

    def test_igbo(self):
        self.assertEqual(detect_lang("Ndewo, kedu?"), "Igbo")

    def test_hausa(self):
        self.assertEqual(detect_lang("Sannu, ina kwana"), "Hausa")

    def test_arabic(self):
        self.assertEqual(detect_lang("Salam shukran"), "Arabic")

    def test_chinese(self):
        self.assertEqual(detect_lang("Ni hao"), "Chinese")

    def test_portuguese(self):
        self.assertEqual(detect_lang("Olá obrigado"), "Portuguese")

class TestHumanReplies(unittest.TestCase):
    def test_price_question_english(self):
        r = human_reply("How much is braids?", "English", "Glow")
        self.assertIn("price", r.lower())

    def test_price_question_pidgin(self):
        r = human_reply("Wetin be price?", "Pidgin", "Glow")
        self.assertTrue(len(r) > 10)

    def test_hours_question(self):
        r = human_reply("Are you open?", "English", "Glow")
        self.assertIn("open", r.lower())

    def test_location_question(self):
        r = human_reply("Where are you?", "English", "Glow")
        self.assertTrue("Glow" in r or "📍" in r or "location" in r.lower())

    def test_thank_you(self):
        r = human_reply("Thank you so much", "English", "Glow")
        self.assertIn("welcome", r.lower())

    def test_bye(self):
        r = human_reply("Bye, see you", "English", "Glow")
        self.assertIn("bye", r.lower())

    def test_help(self):
        r = human_reply("help me", "English", "Glow")
        self.assertIn("BOOK", r)

    def test_menu(self):
        r = human_reply("Show me menu", "English", "Glow")
        self.assertIn("SERVICES", r)

    def test_default_reply_not_empty(self):
        r = human_reply("asdfghjkl", "English", "Glow")
        self.assertTrue(len(r) > 5)

    def test_spanish_reply(self):
        r = human_reply("Hola", "Spanish", "Glow")
        self.assertTrue(len(r) > 5)

class TestPlans(unittest.TestCase):
    def test_ng_starter_weekly(self):
        self.assertEqual(PLANS["NG"]["STARTER"]["weekly"], 4000)

    def test_ng_vip_weekly(self):
        self.assertEqual(PLANS["NG"]["VIP"]["weekly"], 20000)

    def test_us_vip_weekly(self):
        self.assertEqual(PLANS["US"]["VIP"]["weekly"], 20)

    def test_ng_vip_annual(self):
        self.assertEqual(PLANS["NG"]["VIP"]["annual"], 200000)

    def test_us_vip_annual(self):
        self.assertEqual(PLANS["US"]["VIP"]["annual"], 200)

    def test_annual_is_10x_weekly(self):
        for country in ["NG", "US"]:
            for plan in ["STARTER", "PRO", "PREMIUM", "VIP"]:
                weekly = PLANS[country][plan]["weekly"]
                annual = PLANS[country][plan]["annual"]
                self.assertEqual(annual, weekly * 10)

    def test_calc_total_ng_vip_weekly(self):
        cur, setup, old, price, total = calc_total("NG", "VIP", "WEEKLY")
        self.assertEqual(cur, "₦")
        self.assertEqual(setup, 10000)
        self.assertEqual(price, 20000)
        self.assertEqual(total, 30000)

    def test_calc_total_ng_vip_annual(self):
        cur, setup, old, price, total = calc_total("NG", "VIP", "ANNUAL")
        self.assertEqual(price, 200000)
        self.assertEqual(total, 210000)

    def test_calc_total_us_starter_weekly(self):
        cur, setup, old, price, total = calc_total("US", "STARTER", "WEEKLY")
        self.assertEqual(cur, "$")
        self.assertEqual(total, 30)

    def test_upgrade_cost_ng(self):
        self.assertEqual(UPGRADE_COST["NG"][("PREMIUM", "VIP")], 7000)
        self.assertEqual(UPGRADE_COST["NG"][("STARTER", "VIP")], 16000)

    def test_upgrade_cost_us(self):
        self.assertEqual(UPGRADE_COST["US"][("PREMIUM", "VIP")], 8)

    def test_plans_text_contains_vip(self):
        txt = plans_text("NG")
        self.assertIn("VIP", txt)
        self.assertIn("₦", txt)
        txt_us = plans_text("US")
        self.assertIn("VIP", txt_us)
        self.assertIn("$", txt_us)

class TestBookings(unittest.TestCase):
    def test_format_booking(self):
        b = {
            "name": "Ada",
            "service": "Braids",
            "day": "Saturday",
            "time": "2pm",
            "shop": "Glow",
            "phone": "123",
            "status": "CONFIRMED"
        }
        out = format_booking(b)
        self.assertIn("Ada", out)
        self.assertIn("Braids", out)
        self.assertIn("Saturday", out)
        self.assertIn("2pm", out)

    def test_get_user_bookings_filters_cancelled(self):
        # Save original
        orig = list(data["bookings"])
        try:
            data["bookings"] = [
                {"phone": "111", "status": "CONFIRMED", "service": "Braids"},
                {"phone": "111", "status": "CANCELLED", "service": "Nails"},
                {"phone": "222", "status": "CONFIRMED", "service": "Wigs"}
            ]
            mine = get_user_bookings("111")
            self.assertEqual(len(mine), 1)
            self.assertEqual(mine[0]["service"], "Braids")
        finally:
            data["bookings"] = orig

class TestDataIntegrity(unittest.TestCase):
    def test_data_has_all_keys(self):
        for key in ["customers", "bookings", "shops", "payments", "feedbacks", "blocked"]:
            self.assertIn(key, data)

    def test_all_plans_exist(self):
        for country in ["NG", "US"]:
            for plan in ["STARTER", "PRO", "PREMIUM", "VIP"]:
                self.assertIn(plan, PLANS[country])

class TestEdgeCases(unittest.TestCase):
    def test_empty_text_language(self):
        self.assertEqual(detect_lang(""), "English")

    def test_human_reply_empty(self):
        r = human_reply("", "English", "Glow")
        self.assertTrue(len(r) > 0)

    def test_human_reply_long_text(self):
        long_text = "Hello " * 100
        r = human_reply(long_text, "English", "Glow")
        self.assertTrue(len(r) > 0)

if __name__ == "__main__":
    unittest.main(verbosity=2)
