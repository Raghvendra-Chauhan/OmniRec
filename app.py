import streamlit as st
import csv
import html
import re
from pathlib import Path

try:
    from database.connection import get_database
except Exception:
    get_database = None

# OmniRec: free, interactive frontend prototype.
# Existing MovieLens recommendation CSV is used when available.
# UI-only interactions are session-based until MongoDB persistence is integrated.

st.set_page_config(
    page_title="OmniRec | Discover",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="collapsed",
)

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "processed" / "omnirec_multiuser_recommendations.csv"
POSTER_DIR = BASE_DIR / "assets" / "posters"
POSTER_DIR.mkdir(parents=True, exist_ok=True)

DEMO_ITEMS = [
    {"movieId":"demo-01","title":"The Conjuring","genres":"Horror|Mystery|Thriller","hybrid_score":0.94,"kind":"Movie","year":"2013","emoji":"👻","description":"A supernatural horror story about a family facing an unexplained presence."},
    {"movieId":"demo-02","title":"Stree","genres":"Comedy|Horror","hybrid_score":0.92,"kind":"Movie","year":"2018","emoji":"🌙","description":"A small town mystery blending folklore, comedy and supernatural suspense."},
    {"movieId":"demo-03","title":"Bhool Bhulaiyaa","genres":"Comedy|Horror|Mystery","hybrid_score":0.90,"kind":"Movie","year":"2007","emoji":"🏚️","description":"A mysterious presence turns an ancestral mansion into a puzzle."},
    {"movieId":"demo-04","title":"A Quiet Place","genres":"Horror|Drama|Thriller","hybrid_score":0.88,"kind":"Movie","year":"2018","emoji":"🤫","description":"A family struggles to survive in a world where sound can be deadly."},
    {"movieId":"demo-05","title":"Get Out","genres":"Horror|Mystery|Thriller","hybrid_score":0.86,"kind":"Movie","year":"2017","emoji":"🌀","description":"A weekend visit becomes a tense psychological mystery."},
    {"movieId":"demo-06","title":"Wednesday","genres":"Comedy|Fantasy|Mystery","hybrid_score":0.84,"kind":"Series","year":"2022","emoji":"🖤","description":"A darkly comic mystery at an unusual school."},
    {"movieId":"demo-07","title":"Train to Busan","genres":"Action|Horror|Thriller","hybrid_score":0.82,"kind":"Movie","year":"2016","emoji":"🚆","description":"Passengers fight to survive during an outbreak on a train."},
    {"movieId":"demo-08","title":"The Haunting of Hill House","genres":"Drama|Horror|Mystery","hybrid_score":0.80,"kind":"Series","year":"2018","emoji":"🕯️","description":"A family confronts the memories of a haunted home."},
    {"movieId":"demo-09","title":"Demon Slayer","genres":"Action|Fantasy|Anime","hybrid_score":0.79,"kind":"Anime","year":"2019","emoji":"⚔️","description":"An anime adventure about courage, family and demons."},
    {"movieId":"demo-10","title":"Coraline","genres":"Animation|Fantasy|Horror","hybrid_score":0.77,"kind":"Movie","year":"2009","emoji":"🗝️","description":"A curious girl discovers a parallel world with a sinister secret."},
    {"movieId":"demo-11","title":"The Silent Patient","genres":"Book|Mystery|Thriller","hybrid_score":0.75,"kind":"Book","year":"2019","emoji":"📖","description":"A psychological mystery centred on a woman who has stopped speaking."},
    {"movieId":"demo-12","title":"Stranger Things","genres":"Drama|Fantasy|Horror|Sci-Fi","hybrid_score":0.73,"kind":"Series","year":"2016","emoji":"🚲","description":"Friends uncover strange events in their small town."},
]

def load_items():
    rows = []
    if DATA_FILE.exists():
        try:
            with open(DATA_FILE, "r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
        except Exception:
            rows = []
    items = []
    seen = set()
    for row in rows:
        title = str(row.get("title", "")).strip()
        if not title or title in seen:
            continue
        seen.add(title)
        try:
            score = float(row.get("hybrid_score", 0) or 0)
        except (ValueError, TypeError):
            score = 0.0
        items.append({
            "movieId": str(row.get("movieId", title)),
            "title": title,
            "genres": str(row.get("genres", "")).replace("·", "|"),
            "hybrid_score": score,
            "kind": "Movie",
            "year": "",
            "emoji": "🎬",
            "description": "Recommendation from the current MovieLens hybrid-model export.",
            "source": "MovieLens model export",
        })
    # Extra entries are illustrative UI examples for the future domains.
    extras = [dict(x, source="Illustrative demo content — not a live model result") for x in DEMO_ITEMS if x["kind"] != "Movie"]
    if items:
        return items[:40] + extras
    return [dict(x, source="Illustrative demo content — not a live model result") for x in DEMO_ITEMS]

ITEMS = load_items()

for key, default in {
    "liked": set(), "disliked": set(), "watchlist": set(),
    "ratings": {}, "playlists": {"Weekend picks": []},
    "page": "Home", "search_query": "",
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


# MongoDB persistence: one local demo profile until authentication is added.
USER_ID = "omnirec_local_demo_user"
PREFERENCES_COLLECTION = "user_preferences"

@st.cache_resource(show_spinner=False)
def _get_preferences_collection():
    if get_database is None:
        raise RuntimeError("database.connection.get_database could not be imported")
    return get_database()[PREFERENCES_COLLECTION]

def persist_preferences():
    payload = {
        "user_id": USER_ID,
        "liked": sorted(st.session_state.liked),
        "disliked": sorted(st.session_state.disliked),
        "watchlist": sorted(st.session_state.watchlist),
        "ratings": dict(st.session_state.ratings),
        "playlists": {name: list(items) for name, items in st.session_state.playlists.items()},
    }
    _get_preferences_collection().update_one(
        {"_id": USER_ID}, {"$set": payload}, upsert=True
    )

def load_preferences_once():
    if st.session_state.get("_preferences_loaded"):
        return
    st.session_state["_preferences_loaded"] = True
    try:
        doc = _get_preferences_collection().find_one({"_id": USER_ID})
        if doc:
            st.session_state.liked = set(doc.get("liked", []))
            st.session_state.disliked = set(doc.get("disliked", []))
            st.session_state.watchlist = set(doc.get("watchlist", []))
            st.session_state.ratings = {
                str(k): int(v) for k, v in doc.get("ratings", {}).items()
            }
            playlists = doc.get("playlists", {})
            if isinstance(playlists, dict):
                st.session_state.playlists = {
                    str(name): list(items) for name, items in playlists.items()
                } or {"Weekend picks": []}
    except Exception as exc:
        st.session_state["_mongo_error"] = f"{type(exc).__name__}: {exc}"

load_preferences_once()
try:
    _get_preferences_collection().database.command("ping")
    st.session_state["_mongo_connected"] = True
    st.session_state.pop("_mongo_error", None)
except Exception as exc:
    st.session_state["_mongo_connected"] = False
    st.session_state["_mongo_error"] = f"{type(exc).__name__}: {exc}"

def safe(value):
    return html.escape(str(value))

def genres(item):
    return [x.strip() for x in str(item.get("genres", "")).replace("·", "|").split("|") if x.strip()]

def score(item):
    try:
        return float(item.get("hybrid_score", 0) or 0)
    except (ValueError, TypeError):
        return 0.0

def section(title, subtitle=""):
    st.markdown(f'<div class="section-title">{safe(title)}</div>', unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<div class="section-sub">{safe(subtitle)}</div>', unsafe_allow_html=True)

@st.dialog("Content details", width="large")
def show_content_details(item):
    title = item["title"]
    poster_file = POSTER_DIR / (re.sub(r"[^a-z0-9]+", "_", title.casefold()).strip("_") + ".jpg")
    left, right = st.columns([0.9, 1.5], gap="large")
    with left:
        if poster_file.exists():
            st.image(str(poster_file), width="stretch")
        else:
            initials = "".join(part[0] for part in title.split()[:2]).upper()
            st.markdown(
                f'<div class="poster poster-fallback"><span class="poster-mark">{safe(initials or "OR")}</span>'
                f'<span class="poster-emoji">{safe(item.get("emoji", "🎬"))}</span>'
                f'<span class="poster-name">{safe(title)}</span></div>',
                unsafe_allow_html=True
            )
    with right:
        st.markdown(f"### {safe(title)}")
        metadata = [item.get("kind", "Movie"), str(item.get("year", "")).strip()]
        st.caption(" · ".join(x for x in metadata if x))
        st.markdown("**Genres**")
        st.write(" · ".join(genres(item)) or "Not specified")
        st.markdown("**About this title**")
        st.write(item.get("description") or "A detailed synopsis will be added when catalogue metadata is expanded.")
        if item.get("source", "").startswith("Illustrative"):
            st.caption("Illustrative catalogue entry — not a live model recommendation.")
        else:
            st.markdown(f"**Hybrid model score:** {score(item):.3f}")
            st.caption("Score from the current MovieLens hybrid recommendation export.")

    st.divider()
    liked = title in st.session_state.liked
    saved = title in st.session_state.watchlist
    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("♥ Liked" if liked else "♡ Like", key=f"dialog_like_{abs(hash(title))}", width="stretch"):
            if liked:
                st.session_state.liked.discard(title)
            else:
                st.session_state.liked.add(title)
                st.session_state.disliked.discard(title)
            persist_preferences()
            st.rerun()
    with b2:
        if st.button("✓ In Watchlist" if saved else "+ Watchlist", key=f"dialog_save_{abs(hash(title))}", width="stretch"):
            if saved:
                st.session_state.watchlist.discard(title)
            else:
                st.session_state.watchlist.add(title)
            persist_preferences()
            st.rerun()
    with b3:
        if st.button("More like this", key=f"dialog_similar_{abs(hash(title))}", width="stretch"):
            st.session_state["genre_filter"] = genres(item)[0] if genres(item) else "All genres"
            st.query_params["nav"] = "Discover"
            st.rerun()

    st.markdown("#### Your rating")
    rating_key = f"rating_draft_{abs(hash(title))}"
    st.session_state.setdefault(rating_key, st.session_state.ratings.get(title, 3))
    rating = int(st.session_state[rating_key])

    # Five tap-friendly stars. Streamlit reruns the dialog on button
    # interaction; avoid st.rerun() here because it closes the dialog.
    rating_descriptions = {
        1: "Poor", 2: "Fair", 3: "Good", 4: "Very good", 5: "Excellent"
    }
    star_cols = st.columns(5, gap="small")
    for star_value, star_col in enumerate(star_cols, start=1):
        with star_col:
            star_label = "★" if star_value <= rating else "☆"
            if st.button(
                star_label,
                key=f"rating_star_{abs(hash(title))}_{star_value}",
                type="primary" if star_value <= rating else "secondary",
                width="stretch",
                help=f"Rate {star_value} out of 5",
            ):
                st.session_state[rating_key] = star_value
                st.toast(
                    f"You chose {star_value}/5 — {rating_descriptions[star_value]}",
                    icon="⭐",
                )
            st.caption(f"{star_value} · {rating_descriptions[star_value]}")

    st.markdown(
        f'<div class="rating-feedback"><span>{rating_descriptions[rating]}</span>'
        f'<strong>{rating}/5</strong></div>',
        unsafe_allow_html=True,
    )
    if st.button("Save rating", key=f"dialog_save_rating_{abs(hash(title))}", width="stretch"):
        st.session_state.ratings[title] = rating
        try:
            persist_preferences()
            st.toast(f"Your rating: {rating}/5 saved to your profile!", icon="⭐")
        except Exception as exc:
            st.toast(f"Session saved; MongoDB error: {type(exc).__name__}", icon="⚠️")

    playlist_names = list(st.session_state.playlists.keys())
    if playlist_names:
        selected_playlist = st.selectbox("Add to playlist", playlist_names,
                                         key=f"dialog_playlist_{abs(hash(title))}")
        if st.button("Add to playlist", key=f"dialog_add_playlist_{abs(hash(title))}"):
            if title not in st.session_state.playlists[selected_playlist]:
                st.session_state.playlists[selected_playlist].append(title)
            try:
                persist_preferences()
                st.toast(f"Added to {selected_playlist}.", icon="📚")
            except Exception:
                st.toast("Added for this session; MongoDB save failed.", icon="⚠️")

    st.caption("Playback links are not shown unless a free or authorized source can be verified.")


def content_card(item, index, context="grid"):
    title = item["title"]
    key = f"{context}_{index}_{abs(hash(title)) % 100000}"
    liked = title in st.session_state.liked
    saved = title in st.session_state.watchlist
    with st.container(border=True):
        poster_file = POSTER_DIR / (re.sub(r"[^a-z0-9]+", "_", title.casefold()).strip("_") + ".jpg")
        if poster_file.exists():
            # Render the image as a native Streamlit element; CSS styles the
            # actual image node instead of relying on an HTML wrapper spanning
            # multiple Streamlit blocks.
            st.image(str(poster_file), width="stretch")
        else:
            initials = "".join(part[0] for part in title.split()[:2]).upper()
            st.markdown(
                f'<div class="poster poster-fallback">'
                f'<span class="poster-mark">{safe(initials or "OR")}</span>'
                f'<span class="poster-emoji">{safe(item.get("emoji", "🎬"))}</span>'
                f'<span class="poster-name">{safe(title)}</span>'
                f'</div>',
                unsafe_allow_html=True
            )
        st.markdown(f'<div class="card-title">{safe(title)}</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="muted">{safe(item.get("kind", "Movie"))}'
            f'{" · " + safe(item.get("year", "")) if item.get("year") else ""}</div>',
            unsafe_allow_html=True
        )
        st.caption(" · ".join(genres(item)[:3]) or "Discover")
        if item.get("source", "").startswith("Illustrative"):
            st.caption("Demo catalogue item")
        else:
            st.markdown(f'<div class="match">✦ Model score: {score(item):.3f}</div>', unsafe_allow_html=True)

        left, right = st.columns(2)
        with left:
            if st.button("♥ Liked" if liked else "♡ Like", key=f"like_{key}", width="stretch"):
                if liked:
                    st.session_state.liked.discard(title)
                else:
                    st.session_state.liked.add(title)
                    st.session_state.disliked.discard(title)
                persist_preferences()
                st.rerun()
        with right:
            if st.button("✓ Saved" if saved else "+ Save", key=f"save_{key}", width="stretch"):
                if saved:
                    st.session_state.watchlist.discard(title)
                else:
                    st.session_state.watchlist.add(title)
                persist_preferences()
                st.rerun()

        if st.button("View details  ↗", key=f"details_{key}", width="stretch"):
            show_content_details(item)

# ---------------- CSS ----------------
st.markdown("""
<style>
.stApp {
    background: radial-gradient(ellipse at 78% -8%, rgba(83,92,190,.25), transparent 38%), #090d18;
    color: #f3f6fc;
}
.block-container { max-width: 1480px; padding: 1.5rem 2.2rem 3rem; }
/* Seamless dark application chrome: remove the bright Streamlit top strip */
[data-testid="stHeader"], header[data-testid="stHeader"] {
    background: transparent !important;
    height: 0 !important;
    min-height: 0 !important;
}
[data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], #MainMenu, footer {
    visibility: hidden !important;
    height: 0 !important;
}
.stAppViewBlockContainer {
    padding-top: 1.1rem !important;
}
/* Sidebar is replaced by a horizontal glass navigation bar */
[data-testid="stSidebar"], [data-testid="collapsedControl"] {
    display: none !important;
}
.topbar-shell {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
    background: rgba(18, 28, 48, .72);
    border: 1px solid rgba(160, 176, 220, .19);
    border-radius: 20px;
    padding: 13px 18px 10px;
    margin: 2px 0 28px;
    box-shadow: 0 12px 34px rgba(0,0,0,.20);
    backdrop-filter: blur(18px);
}
.brand-name {
    color: #f5f7ff;
    font-size: 23px;
    line-height: 1.15;
    font-weight: 850;
    letter-spacing: -.045em;
}
.brand-caption {
    color: #8998b5;
    font-size: 8px;
    font-weight: 800;
    letter-spacing: .19em;
    margin-top: 5px;
}
.nav-label {
    color: #8493ad;
    font-size: 9px;
    font-weight: 800;
    letter-spacing: .14em;
    margin: 0 0 6px 2px;
}
.topbar-nav {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: clamp(14px, 2vw, 30px);
    white-space: nowrap;
}
.topbar-nav a {
    position: relative;
    display: inline-block;
    color: #aebbd0 !important;
    text-decoration: none !important;
    font-size: 13px;
    font-weight: 650;
    letter-spacing: -.01em;
    padding: 10px 1px 12px;
    transition: color .18s ease, transform .18s ease;
}
.topbar-nav a:hover {
    color: #ffffff !important;
    transform: translateY(-1px);
}
.topbar-nav a.active {
    color: #ffffff !important;
}
.topbar-nav a.active::after {
    content: "";
    position: absolute;
    left: 0;
    right: 0;
    bottom: 3px;
    height: 2px;
    border-radius: 4px;
    background: linear-gradient(90deg, #8fa2ff, #76d7e8);
    box-shadow: 0 0 12px rgba(133,157,255,.55);
}
.topbar-stats {
    color: #aab7ce;
    text-align: right;
    font-size: 10px;
    line-height: 1.9;
    white-space: nowrap;
}
.topbar-stats strong {
    color: #edf1ff;
    font-weight: 800;
}
h1,h2,h3 { color: #f5f7fc; letter-spacing: -.035em; }
p, label { color: #b7c2d4; }
.hero {
    border: 1px solid rgba(165,177,255,.18); border-radius: 24px;
    padding: 38px 40px; min-height: 245px; margin-bottom: 25px;
    background: linear-gradient(110deg,rgba(28,43,76,.98),rgba(53,53,111,.88) 58%,rgba(35,70,102,.85));
}
.kicker { color: #c2ccff; font-size: 10px; font-weight: 800; letter-spacing: .18em; }
.hero h1 { font-size: clamp(2.1rem,4vw,3.7rem); line-height: 1.04; margin: 12px 0; }
.hero p { color: #d7e0f2; max-width: 680px; font-size: 15px; }
.pill { display:inline-block; border:1px solid rgba(150,166,255,.25); background:rgba(111,132,255,.12); color:#d1d9ff; border-radius:30px; padding:5px 10px; font-size:10px; font-weight:750; margin:3px 5px 0 0; }
.section-title { color:#f5f7fc; font-size:22px; font-weight:800; margin:24px 0 4px; }
.section-sub { color:#93a1b7; font-size:12px; margin-bottom:14px; }
/* Premium poster-style content cards */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: linear-gradient(160deg, rgba(19,30,50,.96), rgba(12,19,33,.96)) !important;
    border: 1px solid rgba(143,161,205,.19) !important;
    border-radius: 18px !important;
    box-shadow: 0 12px 28px rgba(0,0,0,.16);
    transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease;
}
div[data-testid="stVerticalBlockBorderWrapper"]:hover {
    border-color: rgba(137,158,255,.42) !important;
    box-shadow: 0 16px 34px rgba(0,0,0,.24), 0 0 0 1px rgba(137,158,255,.07);
    transform: translateY(-2px);
}
.poster {
    position: relative;
    isolation: isolate;
    overflow: hidden;
    height: 178px;
    border-radius: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 58px;
    margin-bottom: 14px;
    background:
      radial-gradient(circle at 78% 18%, rgba(132,153,255,.30), transparent 31%),
      radial-gradient(circle at 18% 88%, rgba(96,210,218,.20), transparent 34%),
      linear-gradient(145deg,#263b62 0%,#171e35 58%,#392957 100%);
    border: 1px solid rgba(255,255,255,.12);
    box-shadow: inset 0 1px 0 rgba(255,255,255,.09), 0 8px 20px rgba(0,0,0,.18);
}
.poster::before {
    content: "OMNIREC  /  DISCOVERY";
    position: absolute;
    z-index: -1;
    top: 13px;
    left: 14px;
    color: rgba(229,236,255,.58);
    font-size: 8px;
    font-weight: 850;
    letter-spacing: .16em;
}
.poster::after {
    content: "";
    position: absolute;
    z-index: -1;
    width: 150px;
    height: 150px;
    right: -48px;
    bottom: -88px;
    border: 1px solid rgba(207,220,255,.20);
    border-radius: 50%;
    box-shadow: 0 0 0 18px rgba(207,220,255,.035), 0 0 0 38px rgba(207,220,255,.025);
}
.poster span {
    filter: drop-shadow(0 9px 13px rgba(0,0,0,.35));
    transform: translateY(5px);
}
/* Style Streamlit's native image node directly.
   The fixed portrait frame prevents broken/letterboxed poster blocks. */
div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stImage"] {
    height: 245px;
    width: 100%;
    overflow: hidden;
    border-radius: 14px;
    margin-bottom: 14px;
    border: 1px solid rgba(255,255,255,.13);
    background: linear-gradient(145deg,#263b62,#171e35 65%,#3b285c);
    box-shadow: inset 0 1px 0 rgba(255,255,255,.08), 0 8px 20px rgba(0,0,0,.22);
}
div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stImage"] img {
    display: block;
    width: 100%;
    height: 245px;
    object-fit: cover;
    object-position: center 20%;
    border-radius: 13px;
}
.poster-fallback {
    height: 245px;
    flex-direction: column;
    gap: 8px;
    text-align: center;
    padding: 18px;
}
.poster-fallback .poster-mark {
    color: rgba(238,244,255,.92);
    font-size: 58px;
    font-weight: 900;
    letter-spacing: -.08em;
    filter: drop-shadow(0 10px 18px rgba(0,0,0,.4));
}
.poster-fallback .poster-emoji {
    font-size: 24px;
    opacity: .9;
}
.poster-fallback .poster-name {
    color: rgba(231,238,255,.78);
    font-size: 10px;
    font-weight: 800;
    letter-spacing: .13em;
    text-transform: uppercase;
    max-width: 90%;
}
.card-title { color:#f5f7fc; font-size:16px; font-weight:800; min-height:40px; line-height:1.3; letter-spacing:-.02em; }
.muted { color:#9aa8bd; font-size:11px; }
.match { color:#c1ccff; font-size:12px; font-weight:800; padding:7px 9px; margin:7px 0 3px; border:1px solid rgba(139,157,255,.16); border-radius:9px; background:rgba(103,122,220,.08); display:inline-block; }
div[data-testid="stButton"] button {
    border-radius: 10px;
    background: linear-gradient(135deg, #19263d, #141e31);
    border: 1px solid rgba(148,163,184,.22);
    color: #f0f4ff;
    font-weight: 700;
    transition: all .16s ease;
}
div[data-testid="stButton"] button:hover {
    background: linear-gradient(135deg, #2a3e68, #202d4b);
    border-color: #8296ff;
    color: white;
    transform: translateY(-1px);
}

/* Dark glass search field and dropdown controls */
div[data-testid="stTextInput"] input,
div[data-testid="stSelectbox"] [data-baseweb="select"] > div {
    background: #121c2d !important;
    color: #f5f7fb !important;
    border: 1px solid #34435f !important;
    border-radius: 11px !important;
    min-height: 43px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,.035);
}
div[data-testid="stSelectbox"] [data-baseweb="select"] span,
div[data-testid="stSelectbox"] [data-baseweb="select"] input {
    color: #e8eefb !important;
}
div[data-testid="stSelectbox"] [data-baseweb="select"] svg {
    fill: #aebce0 !important;
}
div[data-testid="stSelectbox"] [data-baseweb="select"] > div:hover {
    border-color: #8195e8 !important;
}
div[data-baseweb="popover"] > div,
ul[role="listbox"] {
    background: #111b2d !important;
    border: 1px solid rgba(143,161,205,.24) !important;
    border-radius: 12px !important;
    box-shadow: 0 16px 36px rgba(0,0,0,.38) !important;
}
li[role="option"] {
    background: #111b2d !important;
    color: #dce5f7 !important;
}
li[role="option"]:hover,
li[role="option"][aria-selected="true"] {
    background: #26385d !important;
    color: #ffffff !important;
}
div[data-testid="stMetric"] { background:#121b2b; border:1px solid rgba(148,163,184,.16); border-radius:14px; padding:14px; }
[data-testid="stMetricLabel"] { color:#9aa8bd !important; }
[data-testid="stMetricValue"] { color:#f5f7fc !important; }
div[data-testid="stExpander"] { background:#101a2a; border:1px solid rgba(148,163,184,.16); border-radius:12px; }
div[data-testid="stExpander"] summary { background:#101a2a !important; color:#dce5f7 !important; border-radius:12px; }
div[data-testid="stExpander"] summary:hover { color:#ffffff !important; }
hr { border-color:rgba(148,163,184,.16); }
footer { visibility:hidden !important; }
@media (max-width: 1050px) {
    .topbar-shell { flex-wrap: wrap; gap: 12px; }
    .topbar-nav { justify-content: flex-start; flex-wrap: wrap; gap: 12px 20px; }
    .topbar-stats { display: none; }
}


/* Dialog dropdown: force dark styling on BaseWeb's nested control layers */
[data-testid="stDialog"] [data-testid="stSelectbox"] [data-baseweb="select"],
[data-testid="stDialog"] [data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stDialog"] [data-testid="stSelectbox"] [role="combobox"] {
    background: #111d32 !important;
    color: #edf3ff !important;
    border: 1px solid rgba(145,169,225,.30) !important;
    border-radius: 10px !important;
}
[data-testid="stDialog"] [data-testid="stSelectbox"] [data-baseweb="select"] span,
[data-testid="stDialog"] [data-testid="stSelectbox"] [data-baseweb="select"] input,
[data-testid="stDialog"] [data-testid="stSelectbox"] [data-baseweb="select"] svg {
    color: #edf3ff !important;
    fill: #b9c9e8 !important;
}
[data-testid="stDialog"] [data-baseweb="popover"],
[data-testid="stDialog"] [data-baseweb="popover"] > div,
[data-testid="stDialog"] ul[role="listbox"] {
    background: #111d32 !important;
    border: 1px solid rgba(145,169,225,.25) !important;
    border-radius: 10px !important;
}
[data-testid="stDialog"] li[role="option"] {
    background: #111d32 !important;
    color: #eaf0ff !important;
}
[data-testid="stDialog"] li[role="option"]:hover,
[data-testid="stDialog"] li[role="option"][aria-selected="true"] {
    background: #263b60 !important;
    color: #ffffff !important;
}


/* Refined 5-star rating control */
.rating-feedback {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin: 5px 2px 12px;
    color: #aab9d4;
    font-size: 13px;
}
.rating-feedback strong {
    color: #dce7ff;
    font-size: 14px;
    letter-spacing: .04em;
}
[data-testid="stDialog"] [data-testid="stHorizontalBlock"] button {
    min-height: 43px;
    font-size: 25px !important;
    line-height: 1 !important;
    border-radius: 12px !important;
    transition: transform .14s ease, border-color .14s ease, background .14s ease;
}
[data-testid="stDialog"] [data-testid="stHorizontalBlock"] button:hover {
    transform: translateY(-2px) scale(1.025);
}

/* ---------- OmniRec dark-glass content details dialog ---------- */
[data-testid="stDialog"] > div,
div[role="dialog"] {
    background: linear-gradient(145deg, #111b30 0%, #0c1425 58%, #11182c 100%) !important;
    color: #eef3ff !important;
    border: 1px solid rgba(145, 169, 225, .28) !important;
    border-radius: 22px !important;
    box-shadow: 0 28px 90px rgba(0, 0, 0, .58) !important;
}
[data-testid="stDialog"] [data-testid="stDialogHeader"],
[data-testid="stDialog"] [data-testid="stDialogContent"] {
    background: transparent !important;
    color: #eef3ff !important;
}
[data-testid="stDialog"] [data-testid="stDialogHeader"] {
    border-bottom: 1px solid rgba(145, 169, 225, .16) !important;
}
[data-testid="stDialog"] h1,
[data-testid="stDialog"] h2,
[data-testid="stDialog"] h3,
[data-testid="stDialog"] p,
[data-testid="stDialog"] label,
[data-testid="stDialog"] span,
[data-testid="stDialog"] [data-testid="stMarkdownContainer"],
[data-testid="stDialog"] [data-testid="stCaptionContainer"] {
    color: #e8efff !important;
}
[data-testid="stDialog"] [data-testid="stCaptionContainer"] {
    color: #9eacc8 !important;
}
[data-testid="stDialog"] hr {
    border-color: rgba(145, 169, 225, .2) !important;
}
[data-testid="stDialog"] button {
    color: #eaf0ff !important;
}
[data-testid="stDialog"] button[kind="secondary"],
[data-testid="stDialog"] button[kind="primary"] {
    background: linear-gradient(135deg, #1b2942, #202d4b) !important;
    border: 1px solid rgba(145, 169, 225, .25) !important;
    border-radius: 11px !important;
}
[data-testid="stDialog"] button:hover {
    border-color: rgba(119, 174, 255, .72) !important;
    color: #ffffff !important;
}
[data-testid="stDialog"] [data-baseweb="select"] > div,
[data-testid="stDialog"] [data-baseweb="input"] > div {
    background: #111d32 !important;
    color: #edf3ff !important;
    border-color: rgba(145, 169, 225, .28) !important;
}
[data-testid="stDialog"] input,
[data-testid="stDialog"] [data-baseweb="select"] *,
[data-testid="stDialog"] [data-baseweb="input"] * {
    color: #edf3ff !important;
}
[data-testid="stDialog"] [data-testid="stSlider"] [role="slider"] {
    background: #83b8ff !important;
    border-color: #83b8ff !important;
}
[data-testid="stDialog"] [data-testid="stSlider"] [data-testid="stTickBar"] {
    background: rgba(145, 169, 225, .25) !important;
}
[data-testid="stDialog"] [data-testid="stImage"] img {
    border-radius: 14px !important;
    border: 1px solid rgba(145, 169, 225, .2) !important;
}

</style>
""", unsafe_allow_html=True)

# ---------------- Minimal text navigation ----------------
pages = ["Home", "Discover", "Watchlist", "Playlists", "My Activity"]
page = st.query_params.get("nav", st.session_state.get("page", "Home"))
if page not in pages:
    page = "Home"
st.session_state.page = page

nav_html = "".join(
    f'<a class="{"active" if name == page else ""}" href="?nav={name.replace(" ", "%20")}" target="_self">{name}</a>'
    for name in pages
)
st.markdown(
    f"""
    <div class="topbar-shell">
      <div class="brand-block">
        <div class="brand-name">✦ OmniRec</div>
        <div class="brand-caption">PERSONALIZED DISCOVERY</div>
      </div>
      <nav class="topbar-nav">{nav_html}</nav>
      <div class="topbar-stats">
        <strong>♥ {len(st.session_state.liked)}</strong> liked<br>
        <strong>▣ {len(st.session_state.watchlist)}</strong> saved&nbsp; · &nbsp;
        <strong>★ {len(st.session_state.ratings)}</strong> rated
      </div>
    </div>
    """,
    unsafe_allow_html=True
)

if st.session_state.get("_mongo_connected"):
    st.caption("● MongoDB connected · Interactions save automatically")
else:
    st.caption("○ MongoDB unavailable · Session-only mode")
    if st.session_state.get("_mongo_error"):
        with st.expander("MongoDB connection details"):
            st.code(st.session_state["_mongo_error"])

available_items = [x for x in ITEMS if x["title"] not in st.session_state.disliked]

# ---------------- Home ----------------
if page == "Home":
    st.markdown("""
    <div class="hero">
      <div class="kicker">YOUR WORLD · YOUR TASTE</div>
      <h1>Find your next<br>favourite thing.</h1>
      <p>Movies, series, anime, books and more. Explore a world of content shaped around your interests.</p>
      <span class="pill">PERSONALIZED DISCOVERY</span>
      <span class="pill">MULTI-DOMAIN</span>
      <span class="pill">HYBRID ML</span>
    </div>
    """, unsafe_allow_html=True)

    a, b, c, d = st.columns(4)
    a.metric("Catalogue items", len(ITEMS))
    b.metric("Saved", len(st.session_state.watchlist))
    c.metric("Liked", len(st.session_state.liked))
    d.metric("Rated", len(st.session_state.ratings))

    section("Picked for your discovery", "Recommendations and sample catalogue items for the interactive prototype.")
    cols = st.columns(4)
    for i, item in enumerate(available_items[:8]):
        with cols[i % 4]:
            content_card(item, i, "home")

    section("Explore by category")
    category_cols = st.columns(5)
    for col, (emoji, label) in zip(category_cols, [
        ("🎬", "Movies"), ("📺", "Series"), ("🎌", "Anime"),
        ("📚", "Books"), ("🎵", "Music")
    ]):
        with col:
            if st.button(f"{emoji}  {label}", width="stretch", key=f"category_{label}"):
                st.session_state["type_filter"] = label[:-1] if label.endswith("s") else label
                st.query_params["nav"] = "Discover"
                st.rerun()

# ---------------- Discover ----------------
elif page == "Discover":
    st.markdown('<div class="kicker">EXPLORE THE OMNIREC LIBRARY</div>', unsafe_allow_html=True)
    st.title("Discover")
    st.caption("Search titles and genres, filter the catalogue and interact with each card.")
    query = st.text_input("⌕  Search", key="search_query", placeholder="Try horror, comedy, anime...")
    all_genres = sorted({g for item in ITEMS for g in genres(item)})
    f1, f2, f3 = st.columns([1.2, 1, 1])
    with f1:
        genre_default = st.session_state.get("genre_filter", "All genres")
        genre_options = ["All genres"] + all_genres
        if genre_default not in genre_options:
            genre_default = "All genres"
        selected_genre = st.selectbox("Genre", genre_options, index=genre_options.index(genre_default))
    with f2:
        type_options = ["All types", "Movie", "Series", "Anime", "Book"]
        selected_type = st.selectbox("Content type", type_options)
    with f3:
        sort_by = st.selectbox("Sort by", ["Recommended", "Title A–Z", "Match score"])

    results = list(available_items)
    if query:
        q = query.casefold()
        results = [x for x in results if q in x["title"].casefold() or q in x.get("genres", "").casefold() or q in x.get("description", "").casefold()]
    if selected_genre != "All genres":
        results = [x for x in results if selected_genre in genres(x)]
    if selected_type != "All types":
        results = [x for x in results if x.get("kind") == selected_type]
    if sort_by == "Title A–Z":
        results.sort(key=lambda x: x["title"].casefold())
    else:
        results.sort(key=score, reverse=True)

    st.markdown(f"**{len(results)} results**")
    if results:
        cols = st.columns(4)
        for i, item in enumerate(results):
            with cols[i % 4]:
                content_card(item, i, "discover")
    else:
        st.info("No matches found. Try a different search or clear a filter.")

# ---------------- Watchlist ----------------
elif page == "Watchlist":
    st.title("Your Watchlist")
    st.caption("Everything you saved for later.")
    saved = [x for x in ITEMS if x["title"] in st.session_state.watchlist]
    if not saved:
        st.info("Your watchlist is empty. Open Discover and save something you like.")
    else:
        cols = st.columns(4)
        for i, item in enumerate(saved):
            with cols[i % 4]:
                content_card(item, i, "watchlist")

# ---------------- Playlists ----------------
elif page == "Playlists":
    st.title("Your Playlists")
    st.caption("Create collections around a mood, genre or watch plan.")
    with st.form("create_playlist", clear_on_submit=True):
        playlist_name = st.text_input("Playlist name", placeholder="e.g. Weekend horror marathon")
        create = st.form_submit_button("＋ Create playlist")
    if create:
        if playlist_name.strip():
            st.session_state.playlists.setdefault(playlist_name.strip(), [])
            try:
                persist_preferences()
                st.toast("Playlist created and saved.", icon="📚")
            except Exception:
                st.toast("Playlist created for this session only.", icon="⚠️")
            st.rerun()
        else:
            st.warning("Enter a playlist name first.")
    for name, titles in list(st.session_state.playlists.items()):
        with st.expander(f"▣ {name} · {len(titles)} items", expanded=True):
            if not titles:
                st.caption("No items yet. Add content from a card's Quick view.")
            for title in list(titles):
                left, right = st.columns([4, 1])
                left.write(title)
                if right.button("Remove", key=f"remove_{name}_{title}"):
                    st.session_state.playlists[name].remove(title)
                    try:
                        persist_preferences()
                    except Exception:
                        pass
                    st.rerun()

# ---------------- Activity ----------------
elif page == "My Activity":
    st.title("Your Activity")
    st.caption("A live preview of your interactions in this browser session.")
    a, b, c = st.columns(3)
    a.metric("Liked", len(st.session_state.liked))
    b.metric("Disliked", len(st.session_state.disliked))
    c.metric("Rated", len(st.session_state.ratings))
    with st.expander("Liked content", expanded=True):
        st.write(", ".join(sorted(st.session_state.liked)) or "Nothing liked yet.")
    with st.expander("Disliked content"):
        st.write(", ".join(sorted(st.session_state.disliked)) or "Nothing disliked.")
    with st.expander("Ratings"):
        if st.session_state.ratings:
            for title, value in st.session_state.ratings.items():
                st.write(f"★ {value}/5 — {title}")
        else:
            st.write("No ratings yet.")
    st.warning("These interactions are currently session-based. Persistent accounts and MongoDB saving are a later integration step.")

st.divider()
st.markdown(
    "<div style='text-align:center;color:#77869d;font-size:11px;letter-spacing:.08em'>"
    "OMNIREC · DISCOVER MORE OF WHAT YOU LOVE · FREE CAMPUS PROJECT"
    "</div>",
    unsafe_allow_html=True,
)
