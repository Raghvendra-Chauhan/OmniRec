
import streamlit as st

st.set_page_config(
    page_title="OmniRec | Personalized Recommendations",
    page_icon="🎯",
    layout="wide"
)

st.title("🎯 OmniRec")
st.subheader(
    "An Intelligent Personalized Multi-Domain "
    "Recommendation System"
)

st.markdown("""
Welcome to OmniRec!

Discover personalized recommendations across:

- 🎬 Movies
- 📚 Books
- 🎵 Music
- 🛍️ Products
""")

st.info(
    "Our recommendation engine is being initialized. "
    "Explore the platform as we build its modules."
)
