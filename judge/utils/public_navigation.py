from urllib.parse import urlsplit


PUBLIC_LINKS = (
    ('about', 'Giới thiệu', '/about/'),
    ('roadmap', 'Road map', '/roadmap/'),
    ('courses', 'Khóa học', 'https://portal.csatoj.vn/lo-trinh'),
    ('portal', 'CSAT Portal', 'https://portal.csatoj.vn/'),
)


def missing_public_links(existing_paths, site_host):
    """Supplement a customized navbar without writing or duplicating its entries."""
    def identity(value):
        parsed = urlsplit(value)
        host = parsed.netloc.lower()
        if not host or host == site_host.lower():
            host = ''
        return host, parsed.path.rstrip('/') or '/', parsed.query, parsed.fragment

    existing = {identity(path) for path in existing_paths}
    return [dict(key=key, label=label, path=path) for key, label, path in PUBLIC_LINKS
            if identity(path) not in existing]
