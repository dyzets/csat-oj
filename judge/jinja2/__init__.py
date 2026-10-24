import itertools
import json
from urllib.parse import quote

from django.conf import settings
from django.template.defaultfilters import filesizeformat
from django.templatetags.static import static as django_static
from jinja2 import pass_context
from jinja2.ext import Extension
from markupsafe import Markup
from mptt.utils import get_cached_trees
from statici18n.templatetags.statici18n import inlinei18n

from judge.highlight_code import highlight_code
from judge.user_translations import gettext
from judge.utils.public_courses import public_courses
from . import (camo, datetime, filesize, format, gravatar, language, markdown, rating, reference, render, social,
               spaceless, submission, timedelta)
from . import registry

registry.function('str', str)
registry.filter('str', str)
registry.filter('json', json.dumps)
registry.filter('highlight', highlight_code)
registry.filter('urlquote', quote)
registry.filter('roundfloat', round)
registry.function('ordinal', lambda n: '%d%s' % (n, 'tsnrhtdd'[(n // 10 % 10 != 1) * (n % 10 < 4) * n % 10::4]))
registry.function('inlinei18n', inlinei18n)
registry.function('mptt_tree', get_cached_trees)
registry.function('user_trans', gettext)
registry.function('csat_courses', public_courses)
registry.function('csat_welcome_enabled', lambda: settings.CSAT_WELCOME_ENABLED)


@registry.function
def counter(start=1):
    return itertools.count(start).__next__


@registry.function
@pass_context
def select_css_theme(context, light, dark):
    # One link carrying both URLs, so the navbar switch can swap it live along with the main
    # stylesheet; 'auto' ships the light one and the head script corrects it before the first paint.
    theme = context.get('SITE_THEME_NAME', 'auto')
    version = context.get('STYLE_VERSION', '')
    light_url = f'{django_static(light)}?v={version}'
    dark_url = f'{django_static(dark)}?v={version}'
    href = dark_url if theme == 'dark' else light_url
    return Markup(
        f'<link rel="stylesheet" class="theme-css" href="{href}" '
        f'data-light="{light_url}" data-dark="{dark_url}">',
    )


class DMOJExtension(Extension):
    def __init__(self, env):
        super(DMOJExtension, self).__init__(env)
        env.globals.update(registry.globals)
        env.filters.update(registry.filters)
        env.tests.update(registry.tests)

        env.filters['filesizeformat'] = filesizeformat
