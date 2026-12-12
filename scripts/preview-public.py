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
from urllib.parse import parse_qs, urljoin, urlsplit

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
        return not self.get_children()

    def get_children(self):
        return getattr(self, 'children', [])


URLS = {'home': '/', 'about': '/about/', 'roadmap': '/roadmap/', 'problem_list': '/problems/',
        'csat_courses': '/khoa-hoc/', 'csat_onboarding:claim': '/csat/welcome/claim/',
        'contest_list': '/contests/', 'exams_list': '/exams-list/', 'auth_login': '/accounts/login/',
        'registration_register': '/accounts/register/', 'set_language': '/i18n/setlang/',
        'set_theme': '/accounts/theme/', 'blog_modern_list': '/blogs/', 'admin:index': '/admin/',
        'user_page': '/user', 'user_list': '/users/', 'csat_portal_directory': '/csat/portal-connections/',
        'user_edit_profile': '/edit/profile/', 'auth_logout': '/accounts/logout/',
        'misc_config': '/config/', 'notification_ajax': '/notifications/ajax/', 'status_all': '/status/'}


def url(name, *args):
    if name == 'problem_detail':
        return '/problem/' + args[0]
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
                   csat_courses=lambda: json.loads(
                       (ROOT / 'resources/csat-public/courses/catalog.json').read_text(encoding='utf-8')),
                   csat_welcome_enabled=lambda: True,
                   csat_portal_connections_enabled=lambda: True,
                   inlinei18n=lambda language: Markup(
                       'window.gettext=s=>s;window.pgettext=(c,s)=>s;window.ngettext=(s,p,n)=>n===1?s:p;'),
                   _=translate, safe=Markup, render_django=lambda value, **kwargs: Markup(value),
                   relative_time=lambda value, **kwargs: str(value),
                   link_user=lambda user: getattr(user, 'username', user),
                   as_countdown=lambda value: '2 ngày (dữ liệu mẫu)',
                   gravatar=lambda user, size: '/static/icons/favicon-32x32.png')


def render(path, show_all_blogs=False, role='guest', organization=False, welcome_preview=False):
    routes = {'/': ('home.html', 'Trang chủ'), '/about/': ('public/about.html', 'Giới thiệu CSAT'),
              '/khoa-hoc/': ('public/courses.html', 'Khóa học'),
              '/problems/': ('problem/list.html', 'Bài tập'),
              '/status/': ('base.html', 'Máy chấm — dữ liệu xem trước'),
              '/contest/preview/ranking/': ('contest/ranking.html', 'Bảng xếp hạng'),
              '/roadmap/': ('roadmap.html', 'Road map'),
              '/problem/preview/submissions/': ('base.html', 'Bài nộp cho bài tập — dữ liệu xem trước'),
              '/problem/preview': ('problem/problem.html', 'Tổng hai số — dữ liệu xem trước'),
              '/organization/preview/problems/': ('base.html', 'Bài tập tổ chức — dữ liệu xem trước')}
    if path not in routes:
        raise FileNotFoundError(path)
    template, title = routes[path]
    view_name = 'problem_list_organization' if organization else template
    request = SimpleNamespace(user=SimpleNamespace(is_authenticated=role != 'guest', is_superuser=role == 'admin',
                                                   is_staff=role in ('staff', 'admin'), is_active=role != 'guest',
                                                   is_impersonate=False,
                                                   first_name='', username='preview', id=1, email='',
                                                   has_perm=lambda permission: role == 'admin'),
                              path=path, path_info=path, in_contest=False,
                              resolver_match=SimpleNamespace(view_name=view_name),
                              get_full_path=lambda: path,
                              build_absolute_uri=lambda location=None: urljoin('http://localhost:8767' + path,
                                                                               location or path))
    request.profile = SimpleNamespace(display_name='Học sinh CSAT')
    if organization:
        request.organization = SimpleNamespace(slug='preview', name='Câu lạc bộ Lập trình thi đấu CSAT',
                                               get_users_url=lambda: '/organization/preview/users/')
    navigation = [Nav(path='/problems/', label='Bài tập', key='problems'),
                  Nav(path='/contests/', label='Kỳ thi', key='contest'),
                  Nav(path='/exams-list/', label='Thư viện đề', key='exams'),
                  Nav(id=4, path='/users/', label='Thành viên', key='user',
                      children=[Nav(id=5, path='/organizations/', label='Tổ chức', key='organizations')]),
                  Nav(path='/status/', label='Máy chấm', key='status')]
    extra = [dict(key='about', label='Giới thiệu', path='/about/'),
             dict(key='roadmap', label='Road map', path='/roadmap/'),
             dict(key='courses', label='Khóa học', path='https://portal.csatoj.vn/lo-trinh'),
             dict(key='portal', label='CSAT Portal', path='https://portal.csatoj.vn/')]
    context = dict(request=request, title=title, welcome_preview=welcome_preview,
                   LANGUAGE_CODE='vi', SITE_NAME='CSATOJ',
                   SITE_LONG_NAME='CSAT Online Judge', SITE_THEME_NAME='light', LIGHT_STYLE_CSS='style.css',
                   DARK_STYLE_CSS='dark/style.css', STYLE_VERSION='preview', INLINE_JQUERY=True,
                   INLINE_FONTAWESOME=True, site=SimpleNamespace(domain='localhost:8767'), DMOJ_SCHEME='http',
                   DMOJ_CANONICAL='csatoj.vn',
                   misc_config={}, nav_bar=navigation, nav_tab=[], public_nav_links=extra, REGISTRATION_OPEN=True,
                   LOGIN_RETURN_PATH=path, posts=[], comments=[], new_problems=[], UNREAD_NOTIFICATION_COUNT=1,
                   page_obj=SimpleNamespace(has_other_pages=lambda: False))
    if path == '/':
        context.update(newsfeed_link='/?show_all_blogs=false', all_blogs_link='/?show_all_blogs=true',
                       show_all_blogs=show_all_blogs)
        preview_posts = [
            ('Cùng luyện tập trên CSAT Online Judge',
             'Bắt đầu từ một bài toán nhỏ, phát triển ý tưởng và kiểm chứng lời giải qua hệ thống chấm tự động. '
             'Kho bài tập giúp bạn luyện đều, tìm hiểu thuật toán và theo dõi sự tiến bộ của mình.'),
            ('Lịch luyện tập và kỳ thi tuần này',
             'Theo dõi bảng tin để cập nhật các kỳ thi, hoạt động và bài tập mới. '
             'Mỗi buổi luyện tập là một cơ hội thử cách tiếp cận mới và chia sẻ lời giải với cộng đồng.'),
            ('Từ ý tưởng đến lời giải được chấp nhận',
             'Đọc kỹ đề, xây dựng ví dụ và phân tích độ phức tạp trước khi viết code. '
             'Sau mỗi lần nộp, hãy dùng phản hồi của máy chấm để tìm nguyên nhân và cải thiện lời giải.'),
            ('Học cùng cộng đồng CSAT',
             'Chia sẻ câu hỏi, trao đổi cách tư duy và khám phá những góc nhìn khác nhau cho cùng một bài toán. '
             'Các bài viết và thông báo hiện có sẽ tiếp tục xuất hiện trong bảng tin này.'),
        ]
        context['posts'] = [SimpleNamespace(
            id=index, title=heading, slug='preview', visible=True,
            sticky=False, score=0, authors=SimpleNamespace(all=lambda: []), publish_on='18/10/2026',
            summary='<p>' + summary + '</p><p><em>Nội dung mẫu để xem trước bố cục.</em></p>',
        ) for index, (heading, summary) in enumerate(preview_posts, 1)]
        context['post_comment_counts'] = {post.id: 0 for post in context['posts']}
        context['current_contests'] = [
            SimpleNamespace(key='preview', name='CSAT Weekly — kỳ thi mẫu', time_before_end=172800),
        ]
        context['top_contrib'] = [
            SimpleNamespace(username='csat_preview', contribution_points=120),
            SimpleNamespace(username='algorithm_preview', contribution_points=80),
        ]
        context['comments'] = [SimpleNamespace(author='Học sinh CSAT', link='/problem/preview',
                                               id=1, page_title='Tổng hai số — bình luận mẫu')]
        context['new_problems'] = [SimpleNamespace(code='preview', name='Tổng hai số — bài tập mẫu')]
    if path == '/contest/preview/ranking/':
        context.update(
            contest=SimpleNamespace(key='preview', start_time=0, ended=True, can_see_own_scoreboard=lambda user: True),
            now=1, tab='ranking',
            ranking_json=json.dumps({
                'contest': {'format': 'default'}, 'participations': [],
                'problems': [
                    {'id': i, 'label': label, 'code': 'preview', 'points': 100, 'url': '/problem/preview'}
                    for i, label in enumerate(('1', '10', 'A'), start=1)
                ],
            }),
        )
    if path == '/problems/':
        preview_problem = SimpleNamespace(id=1, code='preview', name='Tổng hai số — bài tập mẫu',
                                          i18n_name='', group=SimpleNamespace(full_name='Cơ bản'),
                                          tags_list=['Nhập xuất'], types_list=['Cơ bản'], points=100,
                                          ac_rate=75, user_count=12, has_public_editorial=False, is_public=True)
        context.update(problems=[preview_problem], categories=[], problem_types=[], problem_tags=[],
                       point_start=0, point_end=2000, point_values='{"min": 0, "max": 2000}',
                       has_fts=False, completed_problem_ids=[], attempted_problems=[],
                       sort_links={}, sort_order={}, selected_types=[], selected_tags=[])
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
            documents = {'/robots.txt': (ROOT / 'robots.txt', 'text/plain; charset=utf-8'),
                         '/sitemap-csat.xml': (ROOT / 'resources/csat-public/sitemap.xml', 'application/xml')}
            if path in documents:
                resource, mime = documents[path]
                data = resource.read_bytes()
            elif path.startswith('/static/'):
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
                data = render(path, show_all, role, path.startswith('/organization/'),
                              query.get('welcome_preview') == ['1'])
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
