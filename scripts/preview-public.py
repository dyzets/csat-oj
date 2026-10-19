"""Local visual fixture using the real Jinja templates, without a database.

Run after make_style.sh. This preview checks public layout and browser behavior;
it does not verify Django views, authentication or production data.
"""
import argparse
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

from jinja2 import ChainableUndefined, Environment, FileSystemLoader, nodes
from jinja2.ext import Extension
from markupsafe import Markup

ROOT = Path(__file__).resolve().parents[1]


class PreviewExtension(Extension):
    tags = {'compress', 'csrf_token', 'cache'}

    def parse(self, parser):
        token = next(parser.stream)
        if token.value == 'csrf_token':
            return nodes.Output([nodes.Const('')]).set_lineno(token.lineno)
        if token.value == 'cache':
            while parser.stream.current.type != 'block_end':
                next(parser.stream)
            return parser.parse_statements(['name:endcache'], drop_needle=True)
        next(parser.stream)  # js/css
        return parser.parse_statements(['name:endcompress'], drop_needle=True)


class Nav(SimpleNamespace):
    def is_leaf_node(self):
        return True

    def get_children(self):
        return []


URLS = {'home': '/', 'about': '/about/', 'roadmap': '/roadmap/', 'problem_list': '/problems/',
        'contest_list': '/contests/', 'exams_list': '/exams-list/', 'auth_login': '/accounts/login/',
        'registration_register': '/accounts/register/', 'set_language': '/i18n/setlang/',
        'set_theme': '/accounts/theme/', 'blog_modern_list': '/blogs/', 'admin:index': '/admin/',
        'user_page': '/user', 'user_edit_profile': '/edit/profile/', 'auth_logout': '/accounts/logout/',
        'misc_config': '/config/', 'notification_ajax': '/notifications/ajax/'}


def url(name, *args):
    if name == 'organization_home':
        return '/organization/' + args[0] + '/'
    if name.endswith('_organization'):
        return '/organization/' + args[0] + '/' + name.removesuffix('_list_organization') + 's/'
    return URLS.get(name, '/' + name.replace('_', '-') + '/')


def translate(text, **kwargs):
    return Markup(text) % kwargs if kwargs else Markup(text)


env = Environment(loader=FileSystemLoader(ROOT / 'templates'), autoescape=True,
                  undefined=ChainableUndefined, extensions=[PreviewExtension, 'jinja2.ext.i18n'])
env.install_gettext_callables(
    lambda value: value, lambda one, many, number: one if number == 1 else many, newstyle=True,
)
for name in ('escapejs', 'seconds', 'timedelta', 'item_title', 'truncatechars_html', 'markdown',
             'date', 'camo', 'reference', 'pprint', 'str', 'json', 'rating_class',
             'floatformat', 'kbsimpleformat'):
    env.filters.setdefault(name, lambda value, *args, **kwargs: value)
env.filters['htmltojs'] = lambda value: Markup(json.dumps(str(value)))
env.globals.update(url=url, static=lambda path: '/static/' + path, mptt_tree=lambda items: items,
                   inlinei18n=lambda language: Markup(
                       'window.gettext=s=>s;window.pgettext=(c,s)=>s;window.ngettext=(s,p,n)=>n===1?s:p;'),
                   _=translate, safe=Markup, render_django=lambda value, **kwargs: Markup(value),
                   relative_time=lambda value, **kwargs: str(value),
                   gravatar=lambda user, size: '/static/icons/favicon-32x32.png')


def render(path, show_all_blogs=False, role='guest', organization=False):
    routes = {'/': ('home.html', 'Trang chủ'), '/about/': ('public/about.html', 'Giới thiệu CSAT'),
              '/roadmap/': ('roadmap.html', 'Road map'),
              '/problem/preview': ('problem/problem.html', 'Tổng hai số — dữ liệu xem trước'),
              '/organization/preview/problems/': ('base.html', 'Bài tập tổ chức — dữ liệu xem trước')}
    if path not in routes:
        raise FileNotFoundError(path)
    template, title = routes[path]
    request = SimpleNamespace(user=SimpleNamespace(is_authenticated=role != 'guest', is_superuser=role == 'admin',
                                                   is_staff=role in ('staff', 'admin'), is_impersonate=False,
                                                   first_name='', username='preview', id=1, email=''),
                              path=path, in_contest=False, resolver_match=SimpleNamespace(view_name=template),
                              get_full_path=lambda: path,
                              build_absolute_uri=lambda *args: 'http://localhost:8767' + path)
    request.profile = SimpleNamespace(display_name='Học sinh CSAT')
    if organization:
        request.organization = SimpleNamespace(slug='preview', name='Câu lạc bộ Lập trình thi đấu CSAT',
                                               get_users_url=lambda: '/organization/preview/users/')
    navigation = [Nav(path='/problems/', label='Bài tập', key='problems'),
                  Nav(path='/contests/', label='Kỳ thi', key='contest'),
                  Nav(path='/exams-list/', label='Thư viện đề', key='exams'),
                  Nav(path='/users/', label='Thành viên', key='user')]
    extra = [dict(key='about', label='Giới thiệu', path='/about/'),
             dict(key='roadmap', label='Road map', path='/roadmap/'),
             dict(key='courses', label='Khóa học', path='https://portal.csatoj.vn/lo-trinh'),
             dict(key='portal', label='CSAT Portal', path='https://portal.csatoj.vn/')]
    context = dict(request=request, title=title, LANGUAGE_CODE='vi', SITE_NAME='CSATOJ',
                   SITE_LONG_NAME='CSAT Online Judge', SITE_THEME_NAME='light', LIGHT_STYLE_CSS='style.css',
                   DARK_STYLE_CSS='dark/style.css', STYLE_VERSION='preview', INLINE_JQUERY=True,
                   INLINE_FONTAWESOME=True, site=SimpleNamespace(domain='localhost:8767'), DMOJ_SCHEME='http',
                   misc_config={}, nav_bar=navigation, nav_tab=[], public_nav_links=extra, REGISTRATION_OPEN=True,
                   LOGIN_RETURN_PATH=path, posts=[], comments=[], new_problems=[], UNREAD_NOTIFICATION_COUNT=1,
                   page_obj=SimpleNamespace(has_other_pages=lambda: False))
    if path == '/':
        context.update(newsfeed_link='/?show_all_blogs=false', all_blogs_link='/?show_all_blogs=true',
                       show_all_blogs=show_all_blogs)
        context['posts'] = [SimpleNamespace(
            id=1, title='Cùng luyện tập trên CSAT Online Judge', slug='preview', visible=True,
            sticky=False, score=0, authors=SimpleNamespace(all=lambda: []), publish_on='18/10/2026',
            summary='<p>Bài đăng minh họa cho bản xem trước giao diện. Nội dung thật được lấy từ blog hiện có.</p>',
        )]
        context['post_comment_counts'] = {1: 0}
    if path == '/problem/preview':
        context.update(comment_lock=True, problem=SimpleNamespace(
            id=1, code='preview', points=10, time_limit=1, memory_limit=65536,
            authors=SimpleNamespace(all=lambda: []), types_list=['Cơ bản'], tags_list=[],
            is_subs_manageable_by=lambda user: False, is_editable_by=lambda user: False,
            description='<h3>Đề bài minh họa</h3><p>Cho hai số nguyên a và b. Hãy tính tổng a + b.</p>',
        ))
    return env.get_template(template).render(**context).encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path.startswith('/static/'):
                resource = (ROOT / 'resources' / path.removeprefix('/static/')).resolve()
                if not resource.is_relative_to((ROOT / 'resources').resolve()):
                    raise FileNotFoundError(path)
                data = resource.read_bytes()
                mime = mimetypes.guess_type(resource)[0] or 'application/octet-stream'
                if resource.suffix == '.js':
                    mime = 'text/javascript'
            else:
                query = parse_qs(urlsplit(self.path).query)
                show_all = query.get('show_all_blogs') == ['true']
                role = query.get('role', ['guest'])[0]
                data = render(path, show_all, role, path.startswith('/organization/'))
                mime = 'text/html; charset=utf-8'
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except FileNotFoundError:
            self.send_error(404)
        except Exception as error:
            self.send_error(500, str(error))
            raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8767)
    args = parser.parse_args()
    print('Public template fixture at http://127.0.0.1:%d' % args.port, flush=True)
    ThreadingHTTPServer(('127.0.0.1', args.port), Handler).serve_forever()
