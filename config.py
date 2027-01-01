from pathlib import Path

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent
POSTS_DIR = ROOT / "posts"
TEMPLATES_DIR = ROOT / "templates"
ASSETS_DIR = ROOT / "assets"
STYLE_FILE = ROOT / "style.css"
SCRIPT_FILE = ROOT / "theme.js"

# Where the finished, static website is written.
# This folder is what you upload / deploy. It maps to https://abinash.net/blogs/
OUTPUT_DIR = ROOT / "blogs"

# --------------------------------------------------------------------------
# Identity
# --------------------------------------------------------------------------
BLOG_NAME = "Abinash's Blog" 
SITE_NAME = "Abinash's Blog"        
SITE_URL = "https://abinash.net/blogs/"   
SITE_DESCRIPTION = (
    "Abinash Pradhan writes about technology, the non-technical world around it, "
    "and the occasional musing in between."
)
SITE_TAGLINE = "Writings & Thoughts"
SITE_TAGLINE_NOTE = "swipe through categories to read posts"
LANGUAGE = "en"

AUTHOR = {
    "name": "Abinash Pradhan",
    "initials": "AP",
    "url": "https://abinash.net/",
}

# The footer copyright year. 
COPYRIGHT_YEAR = None

# Show the cover image at the top of an article page? It is *always* used for
# the social card (og:image / twitter:image) whether or not it is shown here.
SHOW_COVER_IN_ARTICLE = False

# A large decorative first letter on the opening paragraph of every article.
DROP_CAP = False

# Fallback social card (1200 x 630) used when a post has no cover image.
DEFAULT_OG_IMAGE = "assets/icons/og-default.png"

# --------------------------------------------------------------------------
# Navigation — `href: None` means "the blog home page"
# --------------------------------------------------------------------------
NAV = [
    {"label": "Home", "href": "https://abinash.net"},
    {"label": "About", "href": "https://abinash.net/about/"},
    {"label": "Projects", "href": "https://abinash.net/projects/"},
]

# --------------------------------------------------------------------------
# Footer links — three icons: X, website, contact
# --------------------------------------------------------------------------
SOCIAL = [
    {"key": "x", "label": "Abinash on X", "href": "https://x.com/"},
    {"key": "website", "label": "abinash.net", "href": "https://abinash.net/"},
    {"key": "contact", "label": "Email Abinash", "href": "mailto:contact@abinash.net"},
]

# --------------------------------------------------------------------------
# Categories
# --------------------------------------------------------------------------
# `key` is what goes in a post's frontmatter (case-insensitive; `aliases` are
# accepted too). `label` is what readers see. `icon` is the name of an inline
# SVG in icons.py — every category always shows its symbol *and* its name.
CATEGORIES = [
    {
        "key": "tech",
        "label": "Tech",
        "aliases": ["technology", "coding", "engineering"],
        "icon": "tech",
    },
    {
        "key": "non-tech",
        "label": "Non-Tech",
        "aliases": ["nontech", "non tech", "life"],
        "icon": "non-tech",
    },
    {
        "key": "musings",
        "label": "Musings",
        "aliases": ["musing", "essays", "essay"],
        "icon": "musings",
    },
]

# --------------------------------------------------------------------------
# Generator behaviour
# --------------------------------------------------------------------------
# Heading above the footnote list at the end of an article.
# Set it to "Notes", "Sources" or "Further reading" if you prefer.
REFERENCES_TITLE = "References"

READING_WPM = 200
GA_MEASUREMENT_ID = "G-JXFCYE2PSN"

TRUNCATE_DESCRIPTION = 200   # characters, used for <meta name="description">
