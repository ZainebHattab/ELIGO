from __future__ import annotations

from django.db.models.signals import post_delete
from django.dispatch import receiver

from .knowledge import remove_knowledge_source_data
from .models import KnowledgeSource


@receiver(post_delete, sender=KnowledgeSource)
def delete_chunks_and_file(sender, instance: KnowledgeSource, **kwargs) -> None:
    remove_knowledge_source_data(instance)
