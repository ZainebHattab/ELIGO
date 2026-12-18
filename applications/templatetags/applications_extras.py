from django import template

register = template.Library()


@register.inclusion_tag("applications/_deadline.html")
def deadline_badge(application, days_left=None):
    """Countdown badge: "12 days left", "Today", "Closed" or "Deadline unknown"."""
    days = application.days_left() if days_left is None else days_left
    return {"days": days, "deadline": application.deadline}


@register.filter
def percent(done, total):
    return round(100 * done / total) if total else 0
