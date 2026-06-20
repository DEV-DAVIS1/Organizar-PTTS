"""
PTT <-> Cargo Manifest Matcher
DSV / DB Schenker - LAX Container Station
------------------------------------------
Empareja cada PTT (Permit to Transfer) con su Cargo Manifest correspondiente
usando el numero de MAWB, y entrega un .zip con un PDF por MAWB
(PTT + paginas del manifest).
"""

import io
import re
import zipfile
from datetime import datetime

import streamlit as st
from pypdf import PdfReader, PdfWriter

# --------------------------------------------------------------------------
# Configuracion de pagina
# --------------------------------------------------------------------------
st.set_page_config(
    page_title="PTT / Manifest Matcher",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --------------------------------------------------------------------------
# Estilos
# --------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600;700&family=Inter:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"]  {
        font-family: 'Inter', sans-serif;
    }

    .stApp {
        background-color: #0B1116;
    }

    /* ---- Header / banda superior ---- */
    .tfs-header {
        background: linear-gradient(180deg, #11181F 0%, #0B1116 100%);
        border-bottom: 1px solid #1E2933;
        padding: 1.6rem 0 1.2rem 0;
        margin: -1rem -1rem 1.5rem -1rem;
    }
    .tfs-eyebrow {
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.72rem;
        letter-spacing: 0.18em;
        text-transform: uppercase;
        color: #5B9BD5;
        margin: 0 0 0.4rem 0;
        padding-left: 0.2rem;
    }
    .tfs-title {
        font-weight: 800;
        font-size: 2.1rem;
        color: #F2F5F7;
        margin: 0;
        padding-left: 0.2rem;
        letter-spacing: -0.01em;
    }
    .tfs-title span {
        color: #5B9BD5;
    }
    .tfs-sub {
        color: #7C8B98;
        font-size: 0.95rem;
        margin: 0.35rem 0 0 0;
        padding-left: 0.2rem;
    }

    /* ---- Tarjetas ---- */
    .tfs-card {
        background: #11181F;
        border: 1px solid #1E2933;
        border-radius: 10px;
        padding: 1.25rem 1.4rem;
        margin-bottom: 1rem;
    }
    .tfs-card h4 {
        color: #F2F5F7;
        font-size: 0.95rem;
        font-weight: 700;
        margin: 0 0 0.6rem 0;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    /* ---- Etiquetas tipo "manifest" ---- */
    .mawb-chip {
        display: inline-block;
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.82rem;
        font-weight: 600;
        background: #16202B;
        border: 1px solid #2A3946;
        color: #8FC1F2;
        padding: 0.15rem 0.55rem;
        border-radius: 5px;
        margin: 0.12rem 0.25rem 0.12rem 0;
    }

    .status-ok {
        color: #59C97B;
        font-weight: 600;
    }
    .status-warn {
        color: #E8B339;
        font-weight: 600;
    }
    .status-err {
        color: #E25C5C;
        font-weight: 600;
    }

    /* ---- Tabla resumen (manual) ---- */
    .match-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        border-bottom: 1px solid #1A242E;
        padding: 0.55rem 0.1rem;
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.85rem;
    }
    .match-row:last-child { border-bottom: none; }
    .match-row .mawb { color: #F2F5F7; font-weight: 600; min-width: 150px; }
    .match-row .pages { color: #7C8B98; }

    section[data-testid="stFileUploaderDropzone"] {
        background: #0E151B;
        border: 1.5px dashed #2A3946;
    }

    .stButton button {
        background: #5B9BD5;
        color: #0B1116;
        font-weight: 700;
        border: none;
        border-radius: 7px;
    }
    .stButton button:hover {
        background: #76AEDE;
        color: #0B1116;
    }

    .stDownloadButton button {
        background: #59C97B;
        color: #0B1116;
        font-weight: 700;
        border: none;
        border-radius: 7px;
    }
    .stDownloadButton button:hover {
        background: #6FD691;
        color: #0B1116;
    }

    footer {visibility: hidden;}
    #MainMenu {visibility: hidden;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="tfs-header">
        <p class="tfs-eyebrow">DSV · DB Schenker — LAX Container Station</p>
        <p class="tfs-title">PTT <span>/</span> Manifest <span>Matcher</span></p>
        <p class="tfs-sub">Empareja cada PTT con su Cargo Manifest por número de MAWB y descarga todo organizado por carpeta.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------
# Funciones de extraccion
# --------------------------------------------------------------------------

def extract_ptt_mawbs(reader: PdfReader):
    """Devuelve dict: pagina (1-indexed) -> MAWB normalizado (solo digitos)."""
    mapping = {}
    display = {}
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        matches = re.findall(r"(\d{3})[\s\-]*\n?\s*(\d{7,8})", text)
        if matches:
            prefix, suffix = matches[-1]
            norm = prefix + suffix
            mapping[i + 1] = norm
            display[norm] = f"{prefix}-{suffix}"
    return mapping, display


def extract_cm_pages(reader: PdfReader):
    """Devuelve dict: MAWB normalizado -> lista de paginas (1-indexed)."""
    pages = {}
    display = {}
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        m = re.search(r"Cargo Manifest:\s*(\d{3})-(\d{4})\s*(\d{4})", text)
        if not m:
            m = re.search(r"MAWB:\s*\n?\s*(\d{3})-(\d{4})\s*(\d{4})", text)
        if m:
            norm = m.group(1) + m.group(2) + m.group(3)
            pages.setdefault(norm, []).append(i + 1)
            display[norm] = f"{m.group(1)}-{m.group(2)}{m.group(3)}"
    return pages, display


def build_zip(ptt_reader, cm_reader, ptt_mawbs, cm_pages, cm_display):
    buffer = io.BytesIO()
    rows = []
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for ptt_page, mawb in sorted(ptt_mawbs.items()):
            cm_page_list = cm_pages.get(mawb)
            label = cm_display.get(mawb, mawb)
            safe_name = label.replace(" ", "")

            writer = PdfWriter()
            writer.add_page(ptt_reader.pages[ptt_page - 1])

            if cm_page_list:
                for cm_p in cm_page_list:
                    writer.add_page(cm_reader.pages[cm_p - 1])
                status = "ok"
            else:
                status = "missing_manifest"

            pdf_buffer = io.BytesIO()
            writer.write(pdf_buffer)
            zf.writestr(f"{safe_name}.pdf", pdf_buffer.getvalue())

            rows.append(
                {
                    "mawb": label,
                    "ptt_page": ptt_page,
                    "cm_pages": cm_page_list or [],
                    "status": status,
                }
            )

        # MAWBs presentes en el manifest pero sin PTT
        ptt_set = set(ptt_mawbs.values())
        for mawb, pages_list in cm_pages.items():
            if mawb not in ptt_set:
                label = cm_display.get(mawb, mawb)
                rows.append(
                    {
                        "mawb": label,
                        "ptt_page": None,
                        "cm_pages": pages_list,
                        "status": "missing_ptt",
                    }
                )

    buffer.seek(0)
    return buffer, rows


# --------------------------------------------------------------------------
# UI principal
# --------------------------------------------------------------------------

col1, col2 = st.columns(2, gap="medium")

with col1:
    st.markdown('<div class="tfs-card"><h4>01 · Archivo de PTTs</h4>', unsafe_allow_html=True)
    ptt_file = st.file_uploader(
        "PDF con todos los Permit to Transfer (uno por página)",
        type=["pdf"],
        key="ptt_upload",
        label_visibility="collapsed",
    )
    st.markdown("</div>", unsafe_allow_html=True)

with col2:
    st.markdown('<div class="tfs-card"><h4>02 · Archivo de Cargo Manifests</h4>', unsafe_allow_html=True)
    cm_file = st.file_uploader(
        "PDF con todos los Cargo Manifest (uno o más por MAWB)",
        type=["pdf"],
        key="cm_upload",
        label_visibility="collapsed",
    )
    st.markdown("</div>", unsafe_allow_html=True)

st.markdown("")

run = st.button("⚙ Emparejar y generar ZIP", use_container_width=False, disabled=not (ptt_file and cm_file))

if not (ptt_file and cm_file):
    st.info("Sube ambos PDFs (PTTs y Cargo Manifests) para habilitar el botón.")

if run and ptt_file and cm_file:
    with st.spinner("Leyendo PDFs y emparejando por MAWB…"):
        ptt_bytes = ptt_file.getvalue()
        cm_bytes = cm_file.getvalue()

        ptt_reader = PdfReader(io.BytesIO(ptt_bytes))
        cm_reader = PdfReader(io.BytesIO(cm_bytes))

        ptt_mawbs, ptt_display = extract_ptt_mawbs(ptt_reader)
        cm_pages, cm_display = extract_cm_pages(cm_reader)

        zip_buffer, rows = build_zip(ptt_reader, cm_reader, ptt_mawbs, cm_pages, cm_display)

    n_ok = sum(1 for r in rows if r["status"] == "ok")
    n_missing_manifest = sum(1 for r in rows if r["status"] == "missing_manifest")
    n_missing_ptt = sum(1 for r in rows if r["status"] == "missing_ptt")

    st.markdown("---")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("PTTs detectados", len(ptt_mawbs))
    m2.metric("Manifests detectados", len(cm_pages))
    m3.metric("Coincidencias completas", n_ok)
    m4.metric("Sin coincidencia", n_missing_manifest + n_missing_ptt)

    if n_missing_manifest or n_missing_ptt:
        st.markdown(
            f'<p><span class="status-warn">⚠ Atención:</span> '
            f'{n_missing_manifest} PTT sin manifest y {n_missing_ptt} manifest sin PTT. '
            f"Revisa el detalle abajo.</p>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<p><span class="status-ok">✓ Todas las PTT y Cargo Manifest cruzaron correctamente.</span></p>',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="tfs-card"><h4>Detalle por MAWB</h4>', unsafe_allow_html=True)

    rows_sorted = sorted(rows, key=lambda r: r["mawb"])
    for r in rows_sorted:
        if r["status"] == "ok":
            tag = '<span class="status-ok">✓ OK</span>'
        elif r["status"] == "missing_manifest":
            tag = '<span class="status-err">✕ sin manifest</span>'
        else:
            tag = '<span class="status-err">✕ sin PTT</span>'

        pages_str = ", ".join(str(p) for p in r["cm_pages"]) if r["cm_pages"] else "—"
        ptt_str = f"pág. {r['ptt_page']}" if r["ptt_page"] else "—"

        st.markdown(
            f"""
            <div class="match-row">
                <div class="mawb">{r['mawb']}</div>
                <div class="pages">PTT: {ptt_str} · Manifest pág(s): {pages_str}</div>
                <div>{tag}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("</div>", unsafe_allow_html=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    st.download_button(
        label="⬇ Descargar ZIP (un PDF por MAWB)",
        data=zip_buffer,
        file_name=f"PTT_Manifest_por_MAWB_{timestamp}.zip",
        mime="application/zip",
        use_container_width=False,
    )

st.markdown(
    """
    <div style="margin-top:3rem; padding-top:1rem; border-top:1px solid #1E2933;
                color:#4D5C68; font-size:0.78rem; font-family:'IBM Plex Mono',monospace;">
        Cada PDF generado = 1 página de PTT + todas las páginas del Cargo Manifest con el mismo MAWB.
        El nombre del archivo es el número de MAWB.
    </div>
    """,
    unsafe_allow_html=True,
)
