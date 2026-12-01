from markupsafe import Markup

_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="{size}" '
    'height="{size}" fill="none" stroke="currentColor" stroke-width="1.75" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
    'focusable="false">{body}</svg>'
)

BODY = {
    # -- categories --------------------------------------------------------
    "tech": '<path d="M9 7.5 4.5 12 9 16.5"/><path d="m15 7.5 4.5 4.5L15 16.5"/>',
    "non-tech": (
        '<path d="M4 8.5h11.5V14a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5V8.5Z"/>'
        '<path d="M15.5 10h1.75a2.75 2.75 0 0 1 0 5.5H15.5"/>'
        '<path d="M7.5 3.5v2M11 3.5v2"/>'
    ),
    "musings": (
        '<path d="M19.5 4.5c-7 0-11 3.5-12.5 9L6 19l5.5-1c5.5-1.5 8-5.5 8-13.5Z"/>'
        '<path d="M14 10 6 19"/>'
    ),
    "all": (
        '<rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/>'
        '<rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/>'
        '<rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/>'
        '<rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/>'
    ),
    # -- interface ---------------------------------------------------------
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
    "sun": (
        '<circle cx="12" cy="12" r="4"/>'
        '<path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2'
        'M5.2 5.2l1.4 1.4M17.4 17.4l1.4 1.4M18.8 5.2l-1.4 1.4M6.6 17.4 5.2 18.8"/>'
    ),
    "moon": '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z"/>',
    "monitor": (
        '<rect x="3" y="4.5" width="18" height="12" rx="2"/>'
        '<path d="M9 20h6M12 16.5V20"/>'
    ),
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "close": '<path d="m6 6 12 12M18 6 6 18"/>',
    "arrow-right": '<path d="M4.5 12h15"/><path d="m13.5 6 6 6-6 6"/>',
    "arrow-left": '<path d="M19.5 12h-15"/><path d="m10.5 6-6 6 6 6"/>',
    "arrow-up-right": '<path d="M7 17 17 7"/><path d="M8.5 7H17v8.5"/>',
    "chevron-down": '<path d="m6 9.5 6 6 6-6"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "tag": (
        '<path d="M11 3.5H5.5A2 2 0 0 0 3.5 5.5V11l9.5 9.5 8-8L11 3.5Z"/>'
        '<circle cx="7.6" cy="7.6" r="1.2"/>'
    ),
    "rss": (
        '<path d="M5 18.5a.9.9 0 1 0 0-1.8.9.9 0 0 0 0 1.8Z" fill="currentColor" stroke="none"/>'
        '<path d="M5 11.5a7 7 0 0 1 7 7"/><path d="M5 5.5A13 13 0 0 1 18.5 19"/>'
    ),
    # -- footer / social ---------------------------------------------------
    "x": (
        '<path fill="currentColor" stroke="none" d="M18.244 2.25h3.308l-7.227 8.26 8.502 '
        '11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 '
        '6.231Zm-1.161 17.52h1.833L7.084 4.126H5.117Z"/>'
    ),
    "website": (
        '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17"/>'
        '<path d="M12 3.5c2.4 2.4 3.6 5.3 3.6 8.5s-1.2 6.1-3.6 8.5c-2.4-2.4-3.6-5.3-3.6-8.5S9.6 5.9 12 3.5Z"/>'
    ),
    "contact": (
        '<rect x="3" y="5" width="18" height="14" rx="2.5"/>'
        '<path d="m3.8 7.2 8.2 6 8.2-6"/>'
    ),
}


def icon(name: str, size: int = 20) -> Markup:
    """Return an inline SVG for `name`, sized `size` px."""
    try:
        body = BODY[name]
    except KeyError:  # a typo should be loud during the build, not silent
        raise KeyError(f"icons.py has no icon named {name!r}. Known: {', '.join(sorted(BODY))}")
    return Markup(_SVG.format(size=size, body=body))
