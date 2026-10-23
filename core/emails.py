from django.template import Context, Engine, TemplateDoesNotExist, TemplateSyntaxError

from .models import Customer

# A separate engine with no template loaders and no tag libraries, so email text
# cannot {% include %}, {% extends %} or {% load %} anything. Autoescaping is off
# because these are plain-text emails.
_engine = Engine(autoescape=False)


def render_text(text: str, customer: Customer, user) -> str:
    """Fill template variables such as {{ customer.name }} in an email subject or body.

    Any signed-in user can type the text, so it only sees plain values, never model
    instances: a model would let the text walk to related records, such as other
    users and their password hashes.
    """
    context = {
        "customer": {"name": customer.name, "email": customer.email, "phone": customer.phone},
        "user": {
            "username": user.get_username(),
            "first_name": user.first_name,
            "last_name": user.last_name,
            "get_full_name": user.get_full_name(),
            "email": user.email,
        },
    }
    try:
        return _engine.from_string(text).render(Context(context))
    except TemplateDoesNotExist as error:
        raise TemplateSyntaxError("Email text cannot include other templates.") from error
