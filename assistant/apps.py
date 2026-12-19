from django.apps import AppConfig


class AssistantConfig(AppConfig):
    name = 'assistant'

    def ready(self) -> None:
        from . import signals  # noqa: F401  (connects the post_delete receiver)
