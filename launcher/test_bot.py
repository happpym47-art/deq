"""Локальные тесты; не отправляют запросов и не используют токен."""
import unittest
from bot import parse_config, response_for, APIError, run
from unittest.mock import patch

URL = "https://preview.invalid/"
TOKEN = "100000:" + "x" * 25

def fixture(uid=231, msg="/start", chat_type="private"):
    return {"update_id":42,"message":{"from":{"id":uid},"chat":{"id":uid,"type":chat_type},"text":msg}}

class Launcher(unittest.TestCase):
    def test_https(self):
        self.assertEqual(parse_config({"BOT_TOKEN":TOKEN,"MINI_APP_URL":URL,"OWNER_USER_ID":"231"}), (TOKEN, URL, 231))
        for bad in ("http://host", "https://localhost", "https://a:b@host.tld/", "https://host/#x", "file:///local"):
            with self.assertRaises(ValueError):
                parse_config({"BOT_TOKEN":TOKEN,"MINI_APP_URL":bad})

    def test_commands(self):
        for command in ("/start", "/app", "/help"):
            reply=response_for(fixture(msg=command),URL,231)
            self.assertEqual(reply["reply_markup"]["inline_keyboard"][0][0]["web_app"]["url"],URL)

    def test_reject_ordinary_group_and_wrong_user(self):
        self.assertIsNone(response_for(fixture(msg="hi"),URL))
        self.assertIsNone(response_for(fixture(chat_type="group"),URL))
        self.assertIsNone(response_for(fixture(uid=200),URL,231))

    def test_poller(self):
        with patch("bot.api_call", side_effect=[[fixture()],{},APIError(401)]) as call:
            self.assertEqual(run(TOKEN,URL,231),1)
            self.assertEqual(call.call_args_list[1].args[1],"sendMessage")
            self.assertEqual(call.call_args_list[2].args[2]["offset"],43)

if __name__ == "__main__":
    unittest.main()
