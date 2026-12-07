"""Every page named in a role's menu must exist, or the sidebar crashes with a KeyError."""
from restaurant.models import employee_classes
from ui.pages import PAGES


def test_every_role_page_has_a_screen():
    for role_class in employee_classes.values():
        for name in role_class.pages:
            assert name in PAGES, f"{role_class.__name__} lists '{name}', which is not in PAGES"
