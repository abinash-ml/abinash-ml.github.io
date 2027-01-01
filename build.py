from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import quote, urljoin
from xml.sax.saxutils import escape as xml_escape

try:
    import markdown
    import yaml
    from jinja2 import Environment, FileSystemLoader, select_autoescape
except ModuleNotFoundError as exc:  # a friendly message beats a traceback
    sys.exit(
        f"Missing Python package: {exc.name}\n"
        "Install the build requirements with:\n\n    pip install -r requirements.txt\n"
    )

import config as cfg
from icons import icon

# ==========================================================================
# Errors
# ==========================================================================


# Every frontmatter field the build understands. Anything else is reported as
# a warning, because a silent typo (dropcaps:, cover-image:) is a wasted hour.
KNOWN_FIELDS = {
    "title", "date", "updated", "category", "description", "slug", "published",
    "cover", "cover_alt", "tags", "seo_title", "seo_description", "dropcap",
}


class BuildError(Exception):
    """A problem with a post file that the writer needs to fix."""


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(cfg.ROOT))
    except ValueError:
        return str(path)


# ==========================================================================
# The post model
# ==========================================================================


@dataclass
class Post:
    source: Path
    title: str
    date: date
    category: dict
    description: str
    slug: str
    body_html: str
    toc_html: str
    word_count: int
    reading_time: int
    published: bool = True
    tags: list[str] = field(default_factory=list)
    updated: date | None = None
    dropcap: bool | None = None
    cover_url: str | None = None
    cover_abs: str | None = None
    cover_alt: str | None = None
    seo_title: str | None = None
    seo_description: str | None = None
    # computed during the build
    url: str = ""
    canonical: str = ""
    share_url: str = ""
    search_text: str = ""
    newer: "Post | None" = None  # the post published after this one
    older: "Post | None" = None  # the post published before this one

    # -- template helpers --------------------------------------------------
    @property
    def date_iso(self) -> str:
        return self.date.isoformat()

    @property
    def date_human(self) -> str:
        return f"{self.date:%b} {self.date.day}, {self.date.year}"

    @property
    def date_long(self) -> str:
        return f"{self.date:%B} {self.date.day}, {self.date.year}"

    @property
    def drop_cap(self) -> bool:
        """A per-post `dropcap:` wins; otherwise the site default from config.py."""
        return cfg.DROP_CAP if self.dropcap is None else self.dropcap

    @property
    def date_modified(self) -> date:
        return self.updated or self.date

    @property
    def date_modified_iso(self) -> str:
        return self.date_modified.isoformat()

    @property
    def updated_long(self) -> str:
        d = self.date_modified
        return f"{d:%B} {d.day}, {d.year}"

    @property
    def category_key(self) -> str:
        return self.category["key"]

    @property
    def category_label(self) -> str:
        return self.category["label"]

    @property
    def category_icon(self) -> str:
        return self.category.get("icon", self.category["key"])

    @property
    def meta_title(self) -> str:
        return self.seo_title or self.title

    @property
    def meta_description(self) -> str:
        text = self.seo_description or self.description
        return (
            text
            if len(text) <= cfg.TRUNCATE_DESCRIPTION
            else text[: cfg.TRUNCATE_DESCRIPTION - 1].rstrip() + "…"
        )

    @property
    def keywords(self) -> str:
        return (
            ", ".join([self.category_label, *self.tags])
            if self.tags
            else self.category_label
        )


# ==========================================================================
# Frontmatter + field parsing
# ==========================================================================

FRONTMATTER_RE = re.compile(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", re.DOTALL)


def split_frontmatter(text: str, path: Path) -> tuple[dict, str]:
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise BuildError(
            f"{rel(path)}: no frontmatter block found. Start the file with a line of "
            "'---', then your metadata, then another '---'."
        )
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        raise BuildError(
            f"{rel(path)}: the frontmatter is not valid YAML — {exc}"
        ) from exc
    except ValueError as exc:
        # PyYAML raises a plain ValueError for an impossible date such as 2026-13-45
        raise BuildError(
            f"{rel(path)}: a frontmatter value could not be read — {exc}. "
            "Check that 'date:' is a real date written as YYYY-MM-DD."
        ) from exc
    if not isinstance(meta, dict):
        raise BuildError(
            f"{rel(path)}: the frontmatter must be a set of 'key: value' lines."
        )
    return meta, text[match.end() :]


def parse_date(value, path: Path) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            pass
    raise BuildError(
        f"{rel(path)}: 'date' must be a real date written as YYYY-MM-DD "
        f"(for example 2026-11-20); got {value!r}."
    )


def parse_bool(value, default: bool = True) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "y", "1", "on"}
    return bool(value)


def parse_tags(value, path: Path) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        items = re.split(r"[,\n]", value)
    elif isinstance(value, (list, tuple)):
        items = [str(v) for v in value]
    else:
        raise BuildError(f"{rel(path)}: 'tags' must be a list, e.g. [python, tooling].")
    tags: list[str] = []
    for item in items:
        tag = str(item).strip().lstrip("#").strip()
        if tag and tag not in tags:
            tags.append(tag)
    return tags


def resolve_category(value, path: Path) -> dict:
    if value is None or not str(value).strip():
        options = ", ".join(c["label"] for c in cfg.CATEGORIES)
        raise BuildError(
            f"{rel(path)}: missing required field 'category'. Use one of: {options}."
        )
    needle = re.sub(r"[\s_]+", "-", str(value).strip().lower())
    for category in cfg.CATEGORIES:
        names = {category["key"], category["label"].lower().replace(" ", "-")}
        names |= {
            re.sub(r"[\s_]+", "-", a.lower()) for a in category.get("aliases", [])
        }
        if needle in names:
            return category
    options = ", ".join(c["label"] for c in cfg.CATEGORIES)
    raise BuildError(f"{rel(path)}: unknown category {value!r}. Use one of: {options}.")


def slugify(text: str) -> str:
    ascii_text = (
        unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    )
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text).strip("-").lower()
    return slug or "post"


# ==========================================================================
# Markdown
# ==========================================================================


def render_markdown(text: str) -> tuple[str, str]:
    """Markdown -> (html, table of contents html)."""
    md = markdown.Markdown(
        extensions=["extra", "sane_lists", "codehilite", "toc"],
        extension_configs={
            "codehilite": {
                "css_class": "highlight",
                "guess_lang": False,
                "linenums": False,
            },
            "toc": {"toc_depth": "2-3", "permalink": False},
        },
        output_format="html",
    )
    html_out = md.convert(text)
    return wrap_references(enhance_html(html_out)), render_toc(md.toc_tokens)


def render_toc(tokens: list[dict]) -> str:
    if not tokens:
        return ""
    parts = ["<ul>"]
    for token in tokens:
        parts.append(f'<li><a href="#{token["id"]}">{xml_escape(token["name"])}</a>')
        if token.get("children"):
            parts.append(render_toc(token["children"]))
        parts.append("</li>")
    parts.append("</ul>")
    return "".join(parts)


FOOTNOTE_OPEN = '<div class="footnote">'


def wrap_references(html_out: str) -> str:
    """Turn Markdown's footnote block into a proper "References" section.

    Markdown writes `<div class="footnote"><hr><ol>…</ol></div>` wherever the
    `[^label]:` definitions sit. This replaces that block with a titled
    <section>, keeping the list and its back-links exactly as generated.
    """
    start = html_out.find(FOOTNOTE_OPEN)
    if start == -1:
        return html_out

    # Find the matching </div>, counting nested divs in case a note contains one.
    depth = 0
    index = start
    while True:
        open_at = html_out.find("<div", index)
        close_at = html_out.find("</div>", index)
        if close_at == -1:
            return html_out                      # malformed: leave it untouched
        if open_at != -1 and open_at < close_at:
            depth += 1
            index = open_at + 4
        else:
            depth -= 1
            index = close_at + 6
            if depth == 0:
                end = index
                break

    inner = html_out[start + len(FOOTNOTE_OPEN):end - len("</div>")]
    inner = re.sub(r"^\s*<hr\s*/?>\s*", "", inner)      # drop the separator rule
    title = xml_escape(cfg.REFERENCES_TITLE)
    section = (
        '<section class="references" aria-labelledby="references-title">'
        f'<h2 id="references-title">{title}</h2>{inner}</section>'
    )
    return html_out[:start] + section + html_out[end:]


def enhance_html(html_out: str) -> str:
    """Small, deterministic fixes applied to rendered article HTML."""
    # Tables scroll sideways instead of breaking the layout.
    html_out = html_out.replace("<table>", '<div class="table-wrap"><table>')
    html_out = html_out.replace("</table>", "</table></div>")

    # Images: lazy by default, never wider than the column.
    def image_attrs(match: re.Match) -> str:
        tag = match.group(0)
        if "loading=" not in tag:
            tag = tag[:-1] + ' loading="lazy" decoding="async">'
        return tag

    html_out = re.sub(r"<img\b[^>]*>", image_attrs, html_out)

    # Off-site links open in a new tab and cannot touch window.opener.
    def link_attrs(match: re.Match) -> str:
        href = match.group(1)
        if href.startswith(cfg.SITE_URL) or "rel=" in match.group(0):
            return match.group(0)
        return match.group(0).replace(
            "<a ", '<a target="_blank" rel="noopener noreferrer" ', 1
        )

    html_out = re.sub(r'<a href="(https?://[^"]+)"', link_attrs, html_out)
    return html_out


# ==========================================================================
# Reading posts
# ==========================================================================


def parse_post(path: Path) -> Post:
    text = path.read_text(encoding="utf-8")
    meta, body = split_frontmatter(text, path)

    for key in meta:
        if key not in KNOWN_FIELDS:
            print(f"  ! {rel(path)}: unknown frontmatter field {key!r} — ignored.",
                  file=sys.stderr)

    for key in meta:
        if key not in KNOWN_FIELDS:
            print(f"  ! {rel(path)}: unknown frontmatter field {key!r} — ignored.",
                  file=sys.stderr)

    problems: list[str] = []
    title = str(meta.get("title") or "").strip()
    if not title:
        problems.append("missing required field 'title'")
    description = str(meta.get("description") or "").strip()
    if not description:
        problems.append(
            "missing required field 'description' (one or two sentences for the card and the SEO tags)"
        )
    if problems:
        raise BuildError(f"{rel(path)}: " + "; ".join(problems) + ".")

    post_date = parse_date(meta.get("date"), path)
    updated = parse_date(meta.get("updated"), path) if meta.get("updated") else None
    dropcap_meta = meta.get("dropcap")
    dropcap = parse_bool(dropcap_meta) if dropcap_meta is not None else None
    category = resolve_category(meta.get("category"), path)
    slug = str(meta.get("slug") or "").strip()
    if slug:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            raise BuildError(
                f"{rel(path)}: 'slug' must be lowercase letters, numbers and single hyphens "
                f"(got {slug!r}). Leave it out and the filename is used instead."
            )
    else:
        slug = slugify(path.stem)

    cover_url = cover_abs = None
    cover = meta.get("cover")
    if cover:
        cover = str(cover).strip()
        cover_url = (
            cover
            if cover.startswith(("http://", "https://"))
            else "assets/" + cover.lstrip("/")
        )
        cover_abs = (
            cover
            if cover.startswith(("http://", "https://"))
            else urljoin(cfg.SITE_URL, cover_url)
        )

    body_html, toc_html = render_markdown(body)
    plain = re.sub(r"<[^>]+>", " ", body_html)
    word_count = len(re.findall(r"\w+", plain))
    reading_time = max(1, round(word_count / cfg.READING_WPM))

    post = Post(
        source=path,
        title=title,
        date=post_date,
        category=category,
        description=description,
        slug=slug,
        tags=parse_tags(meta.get("tags"), path),
        published=parse_bool(meta.get("published"), default=True),
        updated=updated,
        dropcap=dropcap,
        cover_url=cover_url,
        cover_abs=cover_abs,
        cover_alt=str(meta.get("cover_alt") or "").strip() or None,
        seo_title=(str(meta["seo_title"]).strip() if meta.get("seo_title") else None),
        seo_description=(
            str(meta["seo_description"]).strip()
            if meta.get("seo_description")
            else None
        ),
        body_html=body_html,
        toc_html=toc_html,
        word_count=word_count,
        reading_time=reading_time,
    )
    post.url = f"{slug}/"
    post.canonical = urljoin(cfg.SITE_URL, post.url)
    post.share_url = (
        "https://twitter.com/intent/tweet?text="
        + quote(post.title)
        + "&url="
        + quote(post.canonical)
    )
    post.search_text = " ".join(
        [post.title, post.description, post.category_label, *post.tags]
    ).lower()
    return post


# ==========================================================================
# Templates
# ==========================================================================


def make_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(cfg.TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.globals["icon"] = icon
    return env


def asset_version() -> str:
    """A short hash of the CSS and JS, so browsers pick up changes immediately."""
    digest = hashlib.sha256()
    for path in (cfg.STYLE_FILE, cfg.SCRIPT_FILE):
        digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


def site_context() -> dict:
    return {
        "name": cfg.SITE_NAME,
        "blog_name": cfg.BLOG_NAME,
        "url": cfg.SITE_URL,
        "description": cfg.SITE_DESCRIPTION,
        "tagline": cfg.SITE_TAGLINE,
        "tagline_note": cfg.SITE_TAGLINE_NOTE,
        "author": cfg.AUTHOR,
        "year": cfg.COPYRIGHT_YEAR or date.today().year,
        "show_cover_in_article": cfg.SHOW_COVER_IN_ARTICLE,
        "drop_cap": cfg.DROP_CAP,
        "language": cfg.LANGUAGE,
        "nav": cfg.NAV,
        "social": cfg.SOCIAL,
        "categories": cfg.CATEGORIES,
        "default_og": urljoin(cfg.SITE_URL, cfg.DEFAULT_OG_IMAGE),
        "ga_id": cfg.GA_MEASUREMENT_ID,
        "asset_version": asset_version(),
    }


def json_ld(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")


# ==========================================================================
# Build
# ==========================================================================


def build() -> int:
    if cfg.OUTPUT_DIR.resolve() in (cfg.ROOT.resolve(), cfg.ROOT.resolve().parent):
        sys.exit("config.py: OUTPUT_DIR cannot be the project folder or its parent.")

    # -- 1. read posts ------------------------------------------------------
    files = sorted(cfg.POSTS_DIR.glob("*.md"))
    posts: list[Post] = []
    errors: list[str] = []

    if not files:
        errors.append(
            f"no Markdown files in {rel(cfg.POSTS_DIR)}/ — add at least one .md file."
        )

    for path in files:
        try:
            posts.append(parse_post(path))
        except BuildError as exc:
            errors.append(str(exc))
        except Exception as exc:  # noqa: BLE001 - a bad file must not kill the run
            errors.append(
                f"{rel(path)}: unexpected error — {exc.__class__.__name__}: {exc}"
            )

    # -- 2. slugs must be unique (two files can slugify to the same name) ---
    seen: dict[str, Path] = {}
    for post in posts:
        if post.slug in seen:
            errors.append(
                f"{rel(post.source)}: slug {post.slug!r} is already used by "
                f"{rel(seen[post.slug])}. Set a unique 'slug:' in one of them."
            )
        else:
            seen[post.slug] = post.source

    if errors:
        print("\nBuild failed — nothing was written.\n", file=sys.stderr)
        for message in errors:
            print(f"  ✗ {message}", file=sys.stderr)
        print(f"\n{len(errors)} problem(s) to fix.\n", file=sys.stderr)
        return 1

    # -- 3. order: newest first, then previous / next ----------------------
    published = sorted(
        (p for p in posts if p.published),
        key=lambda p: (p.date, p.slug),
        reverse=True,
    )
    for index, post in enumerate(published):
        post.newer = published[index - 1] if index > 0 else None
        post.older = published[index + 1] if index + 1 < len(published) else None

    # -- 4. clean output ---------------------------------------------------
    if cfg.OUTPUT_DIR.exists():
        shutil.rmtree(cfg.OUTPUT_DIR)
    cfg.OUTPUT_DIR.mkdir(parents=True)

    env = make_env()
    site = site_context()
    index_tpl = env.get_template("index.html")
    post_tpl = env.get_template("post.html")

    def write(relative: str, content: str) -> None:
        target = cfg.OUTPUT_DIR / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    # -- 5. home page ------------------------------------------------------
    counts = {category["key"]: 0 for category in cfg.CATEGORIES}
    for post in published:
        counts[post.category_key] = counts.get(post.category_key, 0) + 1

    home_jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "@id": urljoin(cfg.SITE_URL, "#website"),
                "url": cfg.SITE_URL,
                "name": cfg.SITE_NAME,
                "alternateName": cfg.BLOG_NAME,
                "description": cfg.SITE_DESCRIPTION,
                "inLanguage": cfg.LANGUAGE,
                "publisher": {
                    "@type": "Person",
                    "name": cfg.AUTHOR["name"],
                    "url": cfg.AUTHOR["url"],
                },
                "potentialAction": {
                    "@type": "SearchAction",
                    "target": {
                        "@type": "EntryPoint",
                        "urlTemplate": cfg.SITE_URL + "?q={search_term_string}",
                    },
                    "query-input": "required name=search_term_string",
                },
            },
            {
                "@type": "Blog",
                "@id": urljoin(cfg.SITE_URL, "#blog"),
                "url": cfg.SITE_URL,
                "name": cfg.SITE_NAME,
                "description": cfg.SITE_DESCRIPTION,
                "inLanguage": cfg.LANGUAGE,
                "blogPost": [
                    {
                        "@type": "BlogPosting",
                        "headline": post.title,
                        "url": post.canonical,
                        "datePublished": post.date_iso,
                        "description": post.description,
                    }
                    for post in published
                ],
            },
        ],
    }

    write(
        "index.html",
        index_tpl.render(
            site=site,
            posts=published,
            counts=counts,
            total=len(published),
            root="",
            home_url="./",
            post=None,
            page={
                "title": f"{cfg.BLOG_NAME} — {cfg.SITE_TAGLINE}",
                "description": cfg.SITE_DESCRIPTION,
                "canonical": cfg.SITE_URL,
                "og_type": "website",
                "og_image": site["default_og"],
                "og_title": f"{cfg.BLOG_NAME} — {cfg.SITE_TAGLINE}",
                "keywords": ", ".join(c["label"] for c in cfg.CATEGORIES),
                "jsonld": json_ld(home_jsonld),
            },
        ),
    )

    # -- 6. one page per post ---------------------------------------------
    for post in published:
        post_jsonld = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "BlogPosting",
                    "@id": post.canonical + "#article",
                    "mainEntityOfPage": {"@type": "WebPage", "@id": post.canonical},
                    "url": post.canonical,
                    "headline": post.title,
                    "description": post.meta_description,
                    "datePublished": post.date_iso,
                    "dateModified": post.date_modified_iso,
                    "inLanguage": cfg.LANGUAGE,
                    "articleSection": post.category_label,
                    "keywords": (
                        ", ".join(post.tags) if post.tags else post.category_label
                    ),
                    "wordCount": post.word_count,
                    "timeRequired": f"PT{post.reading_time}M",
                    "author": {
                        "@type": "Person",
                        "name": cfg.AUTHOR["name"],
                        "url": cfg.AUTHOR["url"],
                    },
                    "publisher": {
                        "@type": "Organization",
                        "name": cfg.SITE_NAME,
                        "url": cfg.SITE_URL,
                    },
                    "image": post.cover_abs or site["default_og"],
                    "isPartOf": {
                        "@type": "Blog",
                        "@id": urljoin(cfg.SITE_URL, "#blog"),
                    },
                },
                {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {
                            "@type": "ListItem",
                            "position": 1,
                            "name": cfg.BLOG_NAME,
                            "item": cfg.SITE_URL,
                        },
                        {
                            "@type": "ListItem",
                            "position": 2,
                            "name": post.title,
                            "item": post.canonical,
                        },
                    ],
                },
            ],
        }
        write(
            f"{post.slug}/index.html",
            post_tpl.render(
                site=site,
                posts=published,
                counts=counts,
                total=len(published),
                root="../",
                home_url="../",
                post=post,
                page={
                    "title": f"{post.meta_title} — {cfg.BLOG_NAME}",
                    "description": post.meta_description,
                    "canonical": post.canonical,
                    "og_type": "article",
                    "og_image": post.cover_abs or site["default_og"],
                    "og_title": post.meta_title,
                    "keywords": post.keywords,
                    "jsonld": json_ld(post_jsonld),
                },
            ),
        )

    # -- 7. static files ---------------------------------------------------
    shutil.copy2(cfg.STYLE_FILE, cfg.OUTPUT_DIR / "style.css")
    shutil.copy2(cfg.SCRIPT_FILE, cfg.OUTPUT_DIR / "theme.js")
    if cfg.ASSETS_DIR.exists():
        shutil.copytree(cfg.ASSETS_DIR, cfg.OUTPUT_DIR / "assets")
    # GitHub Pages: stop Jekyll from touching the files it does not understand.
    (cfg.OUTPUT_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # -- 8. sitemap, robots, feed -----------------------------------------
    sitemap = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        f"  <url><loc>{cfg.SITE_URL}</loc><changefreq>weekly</changefreq><priority>1.0</priority></url>",
    ]
    for post in published:
        sitemap.append(
            f"  <url><loc>{post.canonical}</loc><lastmod>{post.date_modified_iso}</lastmod>"
            f"<changefreq>monthly</changefreq><priority>0.8</priority></url>"
        )
    sitemap.append("</urlset>")
    write("sitemap.xml", "\n".join(sitemap) + "\n")

    write(
        "robots.txt",
        "User-agent: *\nAllow: /\n\nSitemap: "
        + urljoin(cfg.SITE_URL, "sitemap.xml")
        + "\n",
    )

    items = []
    last_build_date = format_datetime(datetime.now(timezone.utc))
    for post in published:
        pub_date = datetime.combine(post.date, datetime.min.time()).strftime(
            "%a, %d %b %Y 00:00:00 +0000"
        )
        items.append(
            "    <item>\n"
            f"      <title>{xml_escape(post.title)}</title>\n"
            f"      <link>{post.canonical}</link>\n"
            f'      <guid isPermaLink="true">{post.canonical}</guid>\n'
            f"      <pubDate>{pub_date}</pubDate>\n"
            f"      <category>{xml_escape(post.category_label)}</category>\n"
            f"      <description>{xml_escape(post.description)}</description>\n"
            "    </item>"
        )
    write(
        "feed.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{xml_escape(cfg.BLOG_NAME)}</title>\n"
        f"    <link>{cfg.SITE_URL}</link>\n"
        f"    <description>{xml_escape(cfg.SITE_DESCRIPTION)}</description>\n"
        f"    <lastBuildDate>{last_build_date}</lastBuildDate>\n"
        f"    <language>{cfg.LANGUAGE}</language>\n"
        f"    <image>\n"
        f"      <url>{urljoin(cfg.SITE_URL, cfg.DEFAULT_OG_IMAGE)}</url>\n"
        f"      <title>{xml_escape(cfg.BLOG_NAME)}</title>\n"
        f"      <link>{cfg.SITE_URL}</link>\n"
        f"    </image>\n"
        f'    <atom:link href="{urljoin(cfg.SITE_URL, "feed.xml")}" rel="self" type="application/rss+xml"/>\n'
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n",
    )

    # -- 9. report ---------------------------------------------------------
    drafts = len(posts) - len(published)
    print(
        f"\n✓ Built {len(published)} post{'s' if len(published) != 1 else ''} → {rel(cfg.OUTPUT_DIR)}/"
    )
    for post in published:
        print(f"    {post.category_label:<9} {post.slug}/")
    if drafts:
        print(f"  ({drafts} unpublished post{'s' if drafts != 1 else ''} skipped)")
    print(
        f"\n  Open {rel(cfg.OUTPUT_DIR)}/index.html, or serve it with:  python -m http.server -d blogs\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
