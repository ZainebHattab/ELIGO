from django.test import TestCase

from accounts.models import User

from .models import ChatMessage, KnowledgeSource


class AssistantModelTests(TestCase):
    def test_chat_messages_are_ordered_oldest_first_and_default_to_found(self):
        user = User.objects.create_user(email="student@demo.eligo", password="x")
        first = ChatMessage.objects.create(user=user, question="q1", answer="a1")
        second = ChatMessage.objects.create(user=user, question="q2", answer="a2")
        self.assertEqual(list(user.chat_messages.all()), [first, second])
        self.assertTrue(first.found)
        self.assertEqual(first.citations, [])

    def test_new_knowledge_source_is_pending_with_an_index_id(self):
        source = KnowledgeSource.objects.create(title="Guide", file="knowledge_sources/guide.pdf")
        self.assertEqual(source.status, "pending")
        self.assertEqual(source.index_id, f"upload-{source.pk}")