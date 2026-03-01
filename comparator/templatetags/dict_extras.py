from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Access a dictionary value by key, supporting keys with special characters."""
    return dictionary.get(key, '')
