from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from programs.models import FundingScheme, Program

from .models import ChatMessage
from .services import MAX_QUESTION_LENGTH, AssistantUnavailable, ask

User = get_user_model()

FOUND = {
    "answer": "The deadline is in January.",
    "citations": [{"source": "SH call 2026/27 (checked 2026-11-10)", "page": 15, "url": "https://example.org/sh"}],
    "found": True,
}
NOT_FOUND = {"answer": "I don't have enough information in the indexed sources to answer this yet.", "citations": [], "found": False}


def make_program(slug="prg-1"):
    scheme, _ = FundingScheme.objects.get_or_create(
        slug="daad",
        defaults=dict(name="DAAD", operator="Op", type="scholarship", tracks=["master"],
                      source_url="https://example.org", date_checked=date(2026, 11, 1)),
    )
    return Program.objects.create(
        slug=slug, name=slug, country="DE", opportunity_type="scholarship", scheme=scheme,
        track="master", degree_level_offered="master", source_url="https://example.org", date_checked=date(2026, 11, 1),
    )


@patch("assistant.services.answer_question")
class AskServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="pw-12345-x")

    def test_found_answer_is_stored_with_its_citations(self, mock_answer):
        mock_answer.return_value = FOUND
        message = ask(self.user, "When is the deadline?")
        self.assertEqual(message.answer, FOUND["answer"])
        self.assertEqual(message.citations, FOUND["citations"])
        self.assertTrue(message.found)
        self.assertEqual(ChatMessage.objects.filter(user=self.user).count(), 1)

    def test_i_dont_know_is_a_normal_stored_answer(self, mock_answer):
        mock_answer.return_value = NOT_FOUND
        message = ask(self.user, "What is the meaning of life?")
        self.assertFalse(message.found)
        self.assertEqual(message.citations, [])

    def test_program_pk_is_passed_to_the_ai_and_stored(self, mock_answer):
        mock_answer.return_value = FOUND
        program = make_program()
        message = ask(self.user, "Documents?", program)
        mock_answer.assert_called_once_with("Documents?", program.pk)
        self.assertEqual(message.program, program)

    def test_no_program_passes_none(self, mock_answer):
        mock_answer.return_value = FOUND
        ask(self.user, "Documents?")
        mock_answer.assert_called_once_with("Documents?", None)

    def test_ai_failure_raises_and_stores_nothing(self, mock_answer):
        mock_answer.side_effect = RuntimeError("Gemini down")
        with self.assertLogs("assistant.services", level="ERROR"):
            with self.assertRaises(AssistantUnavailable):
                ask(self.user, "Deadline?")
        self.assertEqual(ChatMessage.objects.count(), 0)

    def test_empty_question_is_refused_without_calling_the_ai(self, mock_answer):
        for bad in ("", "   ", None):
            with self.assertRaises(ValueError):
                ask(self.user, bad)
        mock_answer.assert_not_called()

    def test_question_is_stripped_and_truncated(self, mock_answer):
        mock_answer.return_value = FOUND
        message = ask(self.user, "  " + "x" * (MAX_QUESTION_LENGTH + 50) + "  ")
        self.assertEqual(len(message.question), MAX_QUESTION_LENGTH)


@patch("assistant.services.answer_question")
class ChatViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="pw-12345-x")
        self.other = User.objects.create_user(email="b@example.com", password="pw-12345-x")
        self.url = reverse("chat")

    def test_anonymous_user_is_sent_to_login(self, mock_answer):
        self.assertRedirects(self.client.get(self.url), f"{reverse('login')}?next={self.url}")
        self.assertRedirects(self.client.post(self.url, {"question": "x"}), f"{reverse('login')}?next={self.url}")
        mock_answer.assert_not_called()

    def test_get_shows_the_empty_state(self, mock_answer):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.url), "No question yet")

    def test_post_stores_and_shows_answer_and_clickable_citation(self, mock_answer):
        mock_answer.return_value = FOUND
        self.client.force_login(self.user)
        response = self.client.post(self.url, {"question": "When is the deadline?"})
        self.assertContains(response, "The deadline is in January.")
        self.assertContains(response, 'href="https://example.org/sh"')
        self.assertContains(response, "p. 15")
        self.assertEqual(ChatMessage.objects.filter(user=self.user).count(), 1)

    def test_i_dont_know_state_is_shown(self, mock_answer):
        mock_answer.return_value = NOT_FOUND
        self.client.force_login(self.user)
        self.assertContains(self.client.post(self.url, {"question": "Off topic"}), "I don't know based on the available sources.")

    def test_empty_post_shows_an_error_and_stores_nothing(self, mock_answer):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {"question": "   "})
        self.assertContains(response, "Please type a question.")
        self.assertEqual(ChatMessage.objects.count(), 0)
        mock_answer.assert_not_called()

    def test_ai_failure_shows_unavailable_keeps_the_question_and_stores_nothing(self, mock_answer):
        mock_answer.side_effect = RuntimeError("Gemini down")
        self.client.force_login(self.user)
        with self.assertLogs("assistant.services", level="ERROR"):
            response = self.client.post(self.url, {"question": "Deadline?"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "temporarily unavailable")
        self.assertContains(response, "Deadline?")
        self.assertEqual(ChatMessage.objects.count(), 0)

    def test_history_is_private(self, mock_answer):
        ChatMessage.objects.create(user=self.other, question="Secret question", answer="a")
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get(self.url), "Secret question")

    def test_program_filter_limits_history_and_is_passed_to_the_ai(self, mock_answer):
        mock_answer.return_value = FOUND
        program = make_program()
        ChatMessage.objects.create(user=self.user, question="General one", answer="a")
        ChatMessage.objects.create(user=self.user, program=program, question="About program", answer="a")
        self.client.force_login(self.user)
        response = self.client.get(self.url, {"program": program.pk})
        self.assertContains(response, "About program")
        self.assertNotContains(response, "General one")
        self.client.post(self.url, {"question": "Documents?", "program": program.pk})
        mock_answer.assert_called_once_with("Documents?", program.pk)

    def test_unknown_program_is_404_and_junk_program_is_ignored(self, mock_answer):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url, {"program": 9999}).status_code, 404)
        self.assertEqual(self.client.get(self.url, {"program": "abc"}).status_code, 200)