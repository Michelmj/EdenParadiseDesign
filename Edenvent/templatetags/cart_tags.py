from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def cart_count(context):
    """How many different items are in the visitor's order (0 if none)."""
    request = context.get("request")
    if request is None or not hasattr(request, "session"):
        return 0
    return len(request.session.get("cart", []))


@register.simple_tag(takes_context=True)
def cart_flash(context):
    """The one-time 'Added ... to your order' text (empty if nothing was just added).
    It is removed as soon as it is read, so it only shows once."""
    request = context.get("request")
    if request is None or not hasattr(request, "session"):
        return ""
    return request.session.pop("cart_flash", "")
