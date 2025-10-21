import streamlit as st
import base64

st.set_page_config(page_title="Chart Dashboard", layout="wide")
st.title("📊 My Chart Dashboard (PDF + SVG)")
st.caption("Upload charts below — they stay private in your session and render instantly.")

# Sidebar controls
with st.sidebar:
    st.header("⚙️ Options")
    height = st.number_input("Viewer height (px)", 200, 2000, 600, 50)
    show_names = st.checkbox("Show file names", True)
    allow_download = st.checkbox("Allow downloads", True)

# File uploader
files = st.file_uploader("Upload one or more charts", type=["pdf", "svg"], accept_multiple_files=True)

if not files:
    st.info("👆 Upload your chart files to see them displayed here.")
else:
    for f in files:
        name = f.name
        ext = name.split(".")[-1].lower()

        if show_names:
            st.markdown(f"### {name}")

        if ext == "svg":
            svg_content = f.read().decode("utf-8", errors="ignore")
            st.components.v1.html(svg_content, height=height)
            if allow_download:
                st.download_button("Download SVG", svg_content, file_name=name, mime="image/svg+xml")

        elif ext == "pdf":
            pdf_bytes = f.read()
            b64_pdf = base64.b64encode(pdf_bytes).decode("utf-8")
            st.components.v1.html(
                f'<embed src="data:application/pdf;base64,{b64_pdf}" type="application/pdf" width="100%" height="{height}px" />',
                height=height + 20,
            )
            if allow_download:
                st.download_button("Download PDF", data=pdf_bytes, file_name=name, mime="application/pdf")
