"""MediSlot AI look and feel: colours, CSS, logo, cartoon doctors, cards."""
import base64
from html import escape

NAVY, BLUE, TEAL = "#0B2A5B", "#1F5FD6", "#12B5A6"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, .stApp, [class*="css"] { font-family: 'Inter','Segoe UI',system-ui,sans-serif; }
.stApp { background: linear-gradient(180deg,#F5F9FF 0%,#EDF3FB 100%); color:#12223F; }
#MainMenu, footer { visibility:hidden; }
.block-container { padding-top:4.6rem; padding-bottom:3rem; max-width:1180px; }
header[data-testid="stHeader"] { background:transparent; }

/* sidebar */
[data-testid="stSidebar"] { background:linear-gradient(185deg,#0B2A5B 0%,#081B3D 100%); }
[data-testid="stSidebar"] .stButton>button { width:100%; justify-content:flex-start; text-align:left;
  border-radius:12px; border:1px solid transparent; background:transparent; color:#D6E4FA;
  font-weight:500; padding:.55rem .9rem; transition:all .15s ease; }
[data-testid="stSidebar"] .stButton>button:hover { background:rgba(255,255,255,.09); border-color:rgba(255,255,255,.14); color:#fff; }
[data-testid="stSidebar"] .stButton>button[kind="primary"],
[data-testid="stSidebar"] .stButton>button[data-testid="stBaseButton-primary"] {
  background:linear-gradient(135deg,#1F5FD6 0%,#12B5A6 100%); color:#fff; border-color:transparent;
  box-shadow:0 8px 20px rgba(18,181,166,.28); }

/* buttons, inputs */
.stButton>button, .stFormSubmitButton>button, .stDownloadButton>button { border-radius:12px; font-weight:600;
  border:1px solid #D3E0F3; background:#fff; color:#0B2A5B; transition:transform .12s ease, box-shadow .12s ease; }
.stButton>button:hover, .stFormSubmitButton>button:hover { transform:translateY(-1px); box-shadow:0 8px 18px rgba(11,42,91,.12); border-color:#9DBBEA; color:#0B2A5B; }
.stButton>button[kind="primary"], .stFormSubmitButton>button[kind="primary"],
.stButton>button[data-testid="stBaseButton-primary"], .stFormSubmitButton>button[data-testid="stBaseButton-primary"] {
  background:linear-gradient(135deg,#1F5FD6 0%,#1587D8 100%); color:#fff; border-color:transparent; }
.stButton>button[kind="primary"]:hover, .stButton>button[data-testid="stBaseButton-primary"]:hover { color:#fff; box-shadow:0 10px 22px rgba(31,95,214,.32); }
.stTextInput input, .stDateInput input, .stNumberInput input, .stTextArea textarea,
div[data-baseweb="select"]>div { border-radius:12px !important; }
.stTabs [data-baseweb="tab-list"] { gap:.4rem; }
.stTabs [data-baseweb="tab"] { border-radius:10px 10px 0 0; font-weight:600; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius:16px; }

/* components */
.ms-card { background:#fff; border:1px solid #E1EAF7; border-radius:18px; padding:1.1rem 1.25rem;
  box-shadow:0 6px 22px rgba(11,42,91,.07); margin-bottom:1rem; transition:box-shadow .15s ease, transform .15s ease; }
.ms-card:hover { box-shadow:0 10px 28px rgba(11,42,91,.11); }
.ms-banner { display:flex; align-items:center; justify-content:space-between; gap:1rem; flex-wrap:wrap;
  background:linear-gradient(120deg,#0B2A5B 0%,#1F5FD6 62%,#12B5A6 130%); color:#fff; border-radius:22px;
  padding:1.5rem 1.8rem; margin-bottom:1.1rem; box-shadow:0 14px 34px rgba(31,95,214,.25); }
.ms-banner h2 { color:#fff; margin:0 0 .25rem 0; font-size:1.65rem; font-weight:800; }
.ms-banner p { margin:0; color:#D8E7FF; font-size:1rem; }
.ms-banner img { height:110px; }
.ms-grid { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:1rem; margin-bottom:1.1rem; }
@media (max-width:900px){ .ms-grid { grid-template-columns:repeat(2,minmax(0,1fr)); } .ms-banner img{height:80px;} }
.ms-stat { display:flex; align-items:center; gap:.9rem; background:#fff; border:1px solid #E1EAF7; border-radius:18px;
  padding:1rem 1.1rem; box-shadow:0 6px 22px rgba(11,42,91,.06); }
.ms-stat .ico { width:46px; height:46px; border-radius:14px; display:flex; align-items:center; justify-content:center; flex:none; }
.ms-stat .num { font-size:1.8rem; font-weight:800; color:#0B2A5B; line-height:1; }
.ms-stat .lab { font-size:.82rem; color:#5B6B85; font-weight:500; margin-top:.2rem; overflow-wrap:anywhere; }
.ms-stat > div:last-child { min-width:0; }
.tone-blue { background:#E4EEFD; color:#1F5FD6; } .tone-green { background:#DDF5E8; color:#16A34A; }
.tone-amber { background:#FEF1D6; color:#D98A06; } .tone-red { background:#FDE3E3; color:#DC2626; }
.tone-teal { background:#D7F4F0; color:#0E9488; } .tone-navy { background:#E2E8F3; color:#0B2A5B; }
.ms-badge { display:inline-block; padding:.18rem .65rem; border-radius:999px; font-size:.76rem; font-weight:700; }
.ms-h3 { font-size:1.15rem; font-weight:700; color:#0B2A5B; }
.ms-muted { color:#5B6B85; font-size:.9rem; }
.ms-meta { display:flex; gap:1rem; flex-wrap:wrap; margin:.5rem 0; color:#27395B; font-size:.92rem; }
.ms-meta span { display:inline-flex; align-items:center; gap:.35rem; }
.ms-next { display:flex; justify-content:space-between; align-items:center; gap:1.2rem; flex-wrap:wrap; }
.ms-next-main { display:flex; gap:1rem; align-items:center; flex-wrap:wrap; }
.ms-next-main img { width:84px; height:84px; border-radius:50%; box-shadow:0 6px 16px rgba(11,42,91,.15); }
.ms-risk { background:#F1F6FE; border:1px solid #DCE8FA; border-radius:16px; padding:.8rem 1.1rem; min-width:210px; text-align:center; }
.ms-risk .big { font-size:1.7rem; font-weight:800; color:#0B2A5B; line-height:1.1; }
.ms-note { display:flex; gap:.6rem; align-items:center; border-radius:14px; padding:.75rem 1rem; font-size:.93rem; margin-bottom:1rem; }
.note-ok { background:#E7F7EE; color:#14633A; border:1px solid #BFE8D0; }
.note-info { background:#EAF2FE; color:#17428F; border:1px solid #C9DBF8; }
.ms-row { display:flex; align-items:center; gap:1rem; flex-wrap:wrap; }
.ms-row img { width:56px; height:56px; border-radius:50%; flex:none; }
.ms-grow { flex:1 1 220px; min-width:0; }
.ms-section { font-size:1.2rem; font-weight:800; color:#0B2A5B; margin:.4rem 0 .7rem 0; }
.ms-brand { display:flex; align-items:center; gap:.7rem; }
.ms-brand .t { font-weight:800; font-size:1.25rem; line-height:1.1; color:#fff; }
.ms-brand .s { font-size:.78rem; color:#9FB9E6; }
.ms-brand.dark .t { color:#0B2A5B; } .ms-brand.dark .s { color:#5B6B85; }
.ms-chip { display:flex; align-items:center; gap:.6rem; background:rgba(255,255,255,.08); border-radius:14px; padding:.6rem .8rem; margin:.8rem 0 1rem 0; color:#E6EEFB; font-size:.88rem; }
.ms-initials { width:36px; height:36px; border-radius:50%; background:linear-gradient(135deg,#1F5FD6,#12B5A6); color:#fff; display:flex; align-items:center; justify-content:center; font-weight:700; flex:none; }
.ms-title { font-size:1.6rem; font-weight:800; color:#0B2A5B; letter-spacing:-0.01em; }
.ms-chip b { color:#fff; display:block; font-size:.9rem; }
</style>
"""


def flat(markup):
    """Streamlit's markdown breaks on indented or blank lines in HTML."""
    return "".join(line.strip() for line in markup.splitlines())


def inject_css():
    import streamlit as st
    st.markdown(CSS, unsafe_allow_html=True)


def html(markup):
    import streamlit as st
    st.markdown(flat(markup), unsafe_allow_html=True)


def data_uri(svg):
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


# ---------- icons (simple outline set) ----------
ICONS = {
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7L16 9.5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "x": '<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/>',
    "bell": '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-7 8-7s8 3 8 7"/>',
    "pin": '<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "chart": '<path d="M4 20h16M7 17v-6M12 17V6M17 17v-9"/>',
    "shield": '<path d="M12 3l7 3v5c0 5-3 8.5-7 10-4-1.5-7-5-7-10V6z"/><path d="M9 12l2.2 2.2L15.5 10"/>',
}


def icon(name, size=20, color="currentColor"):
    body = ICONS.get(name, ICONS["check"])
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')

# ---------- logo ----------
def logo_svg(size=44):
    return f"""<svg width="{size}" height="{size}" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1F5FD6"/><stop offset="1" stop-color="#12B5A6"/></linearGradient></defs>
<rect x="2" y="2" width="60" height="60" rx="17" fill="url(#g)"/>
<rect x="13" y="16" width="38" height="34" rx="8" fill="#fff" opacity=".96"/>
<rect x="13" y="16" width="38" height="10" rx="8" fill="#0B2A5B" opacity=".92"/>
<rect x="20" y="10" width="4" height="10" rx="2" fill="#fff"/><rect x="40" y="10" width="4" height="10" rx="2" fill="#fff"/>
<path d="M29 30h6v5h5v6h-5v5h-6v-5h-5v-6h5z" fill="#12B5A6"/>
<path d="M50 6l1.6 3.6L55 11l-3.4 1.4L50 16l-1.6-3.6L45 11l3.4-1.4z" fill="#fff"/></svg>"""


def brand_html(subtitle="Smart Hospital Care", dark=False):
    cls = "ms-brand dark" if dark else "ms-brand"
    return (f'<div class="{cls}"><img src="{data_uri(logo_svg(46))}" width="46" height="46"/>'
            f'<div><div class="t">MediSlot AI</div><div class="s">{escape(subtitle)}</div></div></div>')


# ---------- cartoon doctors ----------
STYLES = {  # skin, hair colour, hair style, scrubs colour, glasses, background
    "a1": ("#F1C7A0", "#3B2A22", "bun", "#12B5A6", False, ("#DDEBFF", "#BFD7FA")),
    "a2": ("#8D5A3B", "#1C1512", "short", "#1F5FD6", False, ("#DDF5F1", "#B7E8E0")),
    "a3": ("#E8B98F", "#6B4A2E", "long", "#0B2A5B", True, ("#E9E5FB", "#D2CAF5")),
    "a4": ("#C98F63", "#2A2018", "short", "#12B5A6", True, ("#FFF0D9", "#FBDDAF")),
    "a5": ("#F4D0B0", "#B9692E", "long", "#1F5FD6", False, ("#DDEBFF", "#BFD7FA")),
    "a6": ("#6F4630", "#15110E", "bun", "#0B2A5B", False, ("#DDF5F1", "#B7E8E0")),
}


def avatar_svg(key="a1"):
    skin, hair, style, scrubs, glasses, (bg1, bg2) = STYLES.get(key, STYLES["a1"])
    back = {
        "long": f'<path d="M36 52c0-18 8-27 24-27s24 9 24 27v26H36z" fill="{hair}"/>',
        "bun": f'<circle cx="60" cy="20" r="9" fill="{hair}"/>',
        "short": "",
    }[style]
    top_hair = {
        "long": f'<path d="M40 50c0-14 8-20 20-20s20 6 20 20c-6-5-12-9-20-9s-14 4-20 9z" fill="{hair}"/>',
        "bun": f'<path d="M41 50c0-13 8-21 19-21s19 8 19 21c-5-4-11-8-19-8s-14 4-19 8z" fill="{hair}"/>',
        "short": f'<path d="M41 49c0-14 7-21 19-21s19 7 19 21c-3-6-9-9-19-9s-16 3-19 9z" fill="{hair}"/>',
    }[style]
    specs = ('<g fill="none" stroke="#0B2A5B" stroke-width="2"><circle cx="52" cy="55" r="6"/><circle cx="68" cy="55" r="6"/>'
             '<path d="M58 55h4"/></g>') if glasses else ""
    return f"""<svg viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg">
<defs><linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{bg1}"/><stop offset="1" stop-color="{bg2}"/></linearGradient>
<clipPath id="c"><circle cx="60" cy="60" r="60"/></clipPath></defs>
<g clip-path="url(#c)"><rect width="120" height="120" fill="url(#b)"/>
{back}
<path d="M14 124c0-22 18-34 46-34s46 12 46 34z" fill="#fff"/>
<path d="M44 92l16 18 16-18c10 3 16 9 18 32H26c2-23 8-29 18-32z" fill="{scrubs}"/>
<path d="M44 92l16 18 16-18" fill="none" stroke="#fff" stroke-width="3"/>
<rect x="53" y="74" width="14" height="16" rx="6" fill="{skin}"/>
<ellipse cx="60" cy="55" rx="19" ry="22" fill="{skin}"/>
{top_hair}
<ellipse cx="41.5" cy="57" rx="3.2" ry="4.6" fill="{skin}"/><ellipse cx="78.5" cy="57" rx="3.2" ry="4.6" fill="{skin}"/>
<circle cx="52" cy="55" r="2.3" fill="#1A1A2E"/><circle cx="68" cy="55" r="2.3" fill="#1A1A2E"/>
<path d="M52 66q8 7 16 0" fill="none" stroke="#7A3B2E" stroke-width="2.4" stroke-linecap="round"/>
<ellipse cx="47" cy="63" rx="3.4" ry="2" fill="#F08A8A" opacity=".35"/><ellipse cx="73" cy="63" rx="3.4" ry="2" fill="#F08A8A" opacity=".35"/>
{specs}
<path d="M46 96c-2 14 4 20 14 20s16-6 14-20" fill="none" stroke="#0B2A5B" stroke-width="2.4" stroke-linecap="round"/>
<circle cx="74" cy="104" r="4" fill="#12B5A6" stroke="#0B2A5B" stroke-width="2"/></g></svg>"""


def avatar_uri(key):
    return data_uri(avatar_svg(key))


# ---------- illustration for banners ----------
def hero_svg():
    return """<svg viewBox="0 0 220 150" xmlns="http://www.w3.org/2000/svg">
<ellipse cx="110" cy="132" rx="84" ry="10" fill="#000" opacity=".12"/>
<rect x="40" y="22" width="112" height="100" rx="16" fill="#fff"/>
<rect x="40" y="22" width="112" height="28" rx="16" fill="#12B5A6"/><rect x="40" y="38" width="112" height="12" fill="#12B5A6"/>
<rect x="62" y="12" width="8" height="22" rx="4" fill="#0B2A5B"/><rect x="122" y="12" width="8" height="22" rx="4" fill="#0B2A5B"/>
<g fill="#CFE0FA"><rect x="54" y="62" width="18" height="14" rx="4"/><rect x="80" y="62" width="18" height="14" rx="4"/><rect x="106" y="62" width="18" height="14" rx="4"/>
<rect x="54" y="84" width="18" height="14" rx="4"/><rect x="80" y="84" width="18" height="14" rx="4"/><rect x="106" y="84" width="18" height="14" rx="4" fill="#1F5FD6"/></g>
<path d="M170 52l30 11v26c0 22-13 36-30 43-17-7-30-21-30-43V63z" fill="#12B5A6"/>
<path d="M170 52l30 11v26c0 22-13 36-30 43z" fill="#0E9488"/>
<path d="M164 78h12v10h10v12h-10v10h-12v-10h-10V88h10z" fill="#fff"/>
<circle cx="64" cy="112" r="14" fill="#fff" stroke="#0B2A5B" stroke-width="3"/><path d="M64 104v9l6 3" fill="none" stroke="#0B2A5B" stroke-width="3" stroke-linecap="round"/></svg>"""


# ---------- page pieces ----------
def banner_html(title, text):
    return (f'<div class="ms-banner"><div><h2>{escape(title)}</h2><p>{escape(text)}</p></div>'
            f'<img src="{data_uri(hero_svg())}"/></div>')


def stat_grid_html(items):
    """items: (label, value, icon name, tone)"""
    cells = "".join(
        f'<div class="ms-stat"><div class="ico tone-{tone}">{icon(ic, 24)}</div>'
        f'<div><div class="num">{value}</div><div class="lab">{escape(label)}</div></div></div>'
        for label, value, ic, tone in items)
    return f'<div class="ms-grid">{cells}</div>'


BADGES = {"pending": "amber", "confirmed": "green", "cancelled": "red", "attended": "teal",
          "no_show": "red", "low": "green", "medium": "amber", "high": "red", "info": "blue"}


def badge(text, tone=None):
    tone = tone or BADGES.get(str(text).lower(), "navy")
    return f'<span class="ms-badge tone-{tone}">{escape(str(text).replace("_", " ").title())}</span>'


def note_html(text, kind="info", icon_name="bell"):
    return f'<div class="ms-note note-{kind}">{icon(icon_name, 20)}<div>{text}</div></div>'


def chip_html(name, sub):
    initials = "".join(w[0] for w in name.split()[:2]).upper() or "U"
    return (f'<div class="ms-chip"><div class="ms-initials">{escape(initials)}</div>'
            f'<div><b>{escape(name)}</b>{escape(sub)}</div></div>')


def title_html(title, subtitle=""):
    sub = f'<div class="ms-muted">{escape(subtitle)}</div>' if subtitle else ""
    return f'<div style="margin:.2rem 0 1rem 0"><div class="ms-title">{escape(title)}</div>{sub}</div>'
STATUS_COLORS = {"pending": "#F59E0B", "confirmed": "#16A34A", "cancelled": "#DC2626",
                 "attended": "#12B5A6", "no_show": "#B91C1C"}
RISK_COLORS = {"Low": "#16A34A", "Medium": "#F59E0B", "High": "#DC2626"}


def style_fig(fig, height=300):
    """Give every Plotly chart the MediSlot look."""
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=48, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", color="#27395B"),
        title=dict(font=dict(size=15, color="#0B2A5B")),
        legend=dict(orientation="h", y=-0.2))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#E6EEF9")
    return fig