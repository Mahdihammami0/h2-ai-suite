"""
H2 AI Management Suite, version 8.0
Électrolyse de l'eau : simulation du prototype INSAT (FST Tunis, 2026)

Lancement : double-clic sur « Lancer le site v8.bat »
        ou : python -m streamlit run ayoub_v8.py

Les formules sont exactement celles de la version 7 (ayoub.py).
"""
import base64
import random
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ─── 1. DONNÉES À COMPLÉTER ──────────────────────────────────────────────────
# Scores R² des modèles d'IA : (nom du modèle, R² en %).
# Dès qu'il y a au moins deux modèles, la comparaison s'affiche toute seule.
# Exemple de ligne à ajouter : ("Random Forest", 95.1),
SCORES_IA = [
    ("Stacked Ensemble", 96.3),
]

# Images : à placer dans le même dossier que ce fichier (ou dans le dossier parent)
IMAGE_CAO = "solidworks_model.png"
IMAGE_PROTOTYPE = "insat_prototype.jpg"

# ─── 2. CONSTANTES ET MATÉRIAUX (identiques à la version 7) ──────────────────
F_CONST = 96485.0
R_CONST = 8.314
T_CONST = 298.15
TARIF_STEG = 0.218          # DT / kWh
SEUIL_RENDEMENT = 70        # %
ZONE_OPTIMALE = (5, 18)     # A

MAT_NAMES  = {1: "Platine", 2: "Inox 316L", 3: "Graphite", 4: "Cuivre", 5: "Aluminium", 6: "Fer"}
MAT_COEFFS = {1: 1.0, 2: 0.92, 3: 0.85, 4: 0.65, 5: 0.55, 6: 0.45}
MAT_RESIST = {1: 0.005, 2: 0.012, 3: 0.018, 4: 0.008, 5: 0.010, 6: 0.015}
MAT_SCORES = {1: 82, 2: 89, 3: 79, 4: 55, 5: 44, 6: 36}
MAT_METAL  = {1: "#d5dcde", 2: "#9fb0b8", 3: "#56616a", 4: "#b87345", 5: "#c0cace", 6: "#857a74"}
MAT_USAGE  = {
    1: ("neutre", "Pilote, recherche"),
    2: ("bon", "Standard industriel optimal"),
    3: ("neutre", "Prototypage économique"),
    4: ("critique", "Déconseillé (corrosion)"),
    5: ("attention", "Limité (passivation)"),
    6: ("critique", "Non recommandé"),
}
CRITERES = ["Rendement", "Conductivité", "Durabilité", "Coût-efficacité", "Résistance à la corrosion", "Score global"]
PROFILS = {
    1: [100, 98, 85, 30, 95, 82],
    2: [92, 80, 95, 85, 92, 89],
    3: [85, 72, 80, 90, 70, 79],
}

# ─── 3. MODÈLE ÉLECTROCHIMIQUE (identique à la version 7) ────────────────────
def calc_volume(I, t_min, S, m):
    """Volume d'hydrogène en litres."""
    t = t_min * 60
    moles = I * t / (2 * F_CONST)
    V_ideal = moles * R_CONST * T_CONST / 101325.0 * 1000
    sf = 1 + 0.04 * np.log10(max(S, 1e-9))
    return V_ideal * MAT_COEFFS[m] * sf

def calc_eff(I, t_min, S, m):
    """Rendement énergétique en %, plafonné à 100."""
    power = I * (I * MAT_RESIST[m] + 1.23)
    energy = power * (t_min / 60)
    vol = calc_volume(I, t_min, S, m)
    theoretical = energy / 3.0
    return min(vol / theoretical * 100 if theoretical > 0 else 0, 100)

def calc_cout(I, t_min):
    """Coût de l'énergie pour une session, en dinars."""
    return ((1.23 * I * (t_min / 60.0)) / 1000.0) * TARIF_STEG

# ─── 4. OUTILS D'AFFICHAGE ───────────────────────────────────────────────────
FOND, CARTE, CARTE_2, TRAIT = "#0b1418", "#121e24", "#1a2a32", "#263a43"
ENCRE, ENCRE_2 = "#eaf2f3", "#9db0b7"
ACCENT, NEUTRE = "#14b397", "#4a606a"
POLICE = "Bahnschrift, 'DIN Alternate', 'Segoe UI', sans-serif"
RAMPE = [[0.0, "#14262b"], [0.25, "#0c4a43"], [0.5, "#0b7766"], [0.75, "#14b397"], [1.0, "#a9ecdd"]]
SANS_BARRE = {"displayModeBar": False}

def fr(x, d=2):
    """Nombre au format français : 1234.5 -> 1 234,5"""
    return f"{x:,.{d}f}".replace(",", "\u202f").replace(".", ",")

def volume_lisible(v):
    return (fr(v * 1000, 1), "mL") if v < 0.1 else (fr(v, 2), "L")

def duree_lisible(minutes):
    s = int(round(minutes * 60))
    h, s = divmod(s, 3600)
    mn, s = divmod(s, 60)
    if h:
        return f"{h} h {mn:02d} min"
    return f"{mn} min {s:02d} s" if mn else f"{s} s"

def mise_en_page(fig, hauteur, titre_x, titre_y, **options):
    axe = dict(gridcolor="#22343c", linecolor="#3a515b", zeroline=False, ticks="",
               tickfont=dict(color=ENCRE_2, size=12), title_font=dict(color=ENCRE_2, size=13))
    fig.update_layout(
        height=hauteur, margin=dict(l=8, r=16, t=16, b=8), showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", separators=", ",
        font=dict(family=POLICE, color=ENCRE, size=13),
        hoverlabel=dict(bgcolor="#0b1418", bordercolor=TRAIT, font=dict(family=POLICE, color=ENCRE, size=13)),
    )
    fig.update_xaxes(title_text=titre_x, automargin=True, **axe)
    fig.update_yaxes(title_text=titre_y, automargin=True, **axe)
    fig.update_layout(**options)
    return fig

def titre(texte, detail=""):
    st.html(f'<h3 class="t">{texte}</h3>' + (f'<p class="d">{detail}</p>' if detail else ""))

def trouver_image(nom):
    ici = Path(__file__).resolve().parent
    return next((str(d / nom) for d in (ici, ici.parent) if (d / nom).is_file()), None)

STYLE_SVG = """<style>
text { font-family:Bahnschrift,'DIN Alternate','Segoe UI',sans-serif; fill:#eaf2f3; }
.val { font-size:19px; font-weight:600; } .leg { font-size:13px; fill:#9db0b7; }
.fort { fill:#eaf2f3; font-size:16px; } .grad { font-size:12px; fill:#9db0b7; }
.h2 { fill:#14b397; fill-opacity:.78; } .o2 { fill:#9db0b7; fill-opacity:.5; }
.bulle { fill:#e6fbf7; animation:monte linear infinite; }
@keyframes monte { 0%{transform:translateY(0);opacity:0} 12%{opacity:.85} 88%{opacity:.85} 100%{transform:translateY(var(--m));opacity:0} }
@media (prefers-reduced-motion:reduce) { .bulle { animation:none; opacity:.6 } }
</style>"""

def dessin_svg(largeur, hauteur, contenu, description, classe):
    """Streamlit retire les balises <svg> : on passe donc par une image, l'animation CSS reste active."""
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largeur} {hauteur}" width="{largeur}" height="{hauteur}">{STYLE_SVG}{contenu}</svg>'
    code = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f'<img class="{classe}" alt="{description}" src="data:image/svg+xml;base64,{code}">'

def voltametre(I, V, m):
    """Voltamètre animé : le niveau de gaz suit le volume calculé, les bulles suivent le courant."""
    plein, haut, bas = 30.0, 46, 300
    course = 170                                   # pixels pour 30 L
    alea = random.Random(7)                        # positions stables d'un réglage à l'autre
    n_h2 = round(4 + I * 0.7)
    duree = 3.4 - 1.7 * I / 30

    def tube(cx, volume, n, classe):
        niveau = haut + 8 + course * min(volume / plein, 1)
        forme = f"M{cx-30} {bas + 1} V{haut+22} a30 22 0 0 1 60 0 V{bas + 1} Z"
        dessin = (f'<clipPath id="t{cx}"><path d="{forme}"/></clipPath><g clip-path="url(#t{cx})">'
                  f'<rect x="{cx-30}" y="{niveau:.1f}" width="60" height="{bas + 1 - niveau:.1f}" fill="#17404a" fill-opacity=".75"/>'
                  f'<rect x="{cx-30}" y="{haut}" width="60" height="{niveau - haut:.1f}" class="{classe}"/></g>')
        dessin += f'<line x1="{cx-29}" x2="{cx+29}" y1="{niveau:.1f}" y2="{niveau:.1f}" stroke="#cfe9ec" stroke-opacity=".75" stroke-width="1.5"/>'
        for _ in range(n):
            x, y = cx + alea.uniform(-21, 21), alea.uniform(244, 292)
            d, r = duree * alea.uniform(.8, 1.35), alea.uniform(1.6, 3.8)
            dessin += (f'<circle class="bulle" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" '
                       f'style="--m:{niveau - y + r + 2:.0f}px;animation-duration:{d:.2f}s;animation-delay:-{alea.uniform(0, d):.2f}s"/>')
        dessin += f'<rect x="{cx-7}" y="238" width="14" height="74" rx="2" fill="{MAT_METAL[m]}"/>'
        dessin += f'<path d="M{cx-30} {bas} V{haut+22} a30 22 0 0 1 60 0 V{bas}" fill="none" stroke="#8fb0b8" stroke-opacity=".8" stroke-width="2"/>'
        return dessin

    def graduation(x, sens, ancre):
        traits = ""
        for litres in (0, 10, 20, 30):
            y = haut + 8 + course * litres / plein
            traits += (f'<line x1="{x}" x2="{x + 8 * sens}" y1="{y:.1f}" y2="{y:.1f}" stroke="#5d7680"/>'
                       f'<text x="{x + 13 * sens}" y="{y + 4:.1f}" text-anchor="{ancre}" class="grad">{litres}</text>')
        return traits

    vh, uh = volume_lisible(V)
    vo, uo = volume_lisible(V / 2)
    contenu = f"""
      <text x="130" y="18" text-anchor="middle" class="val">{vh} {uh}</text>
      <text x="310" y="18" text-anchor="middle" class="val">{vo} {uo}</text>
      <path d="M100 300 V322 q0 20 20 20 H320 q20 0 20 -20 V300 H280 V306 H160 V300 Z" fill="#17404a" fill-opacity=".75"/>
      {tube(130, V, n_h2, "h2")}
      {tube(310, V / 2, n_h2 // 2, "o2")}
      <path d="M100 300 V322 q0 20 20 20 H320 q20 0 20 -20 V300 M160 300 V306 H280 V300" fill="none" stroke="#8fb0b8" stroke-opacity=".8" stroke-width="2"/>
      {graduation(96, -1, "end")}{graduation(344, 1, "start")}
      <path d="M130 312 V386 H168 M310 312 V386 H272" fill="none" stroke="#d08a5a" stroke-width="2"/>
      <rect x="168" y="368" width="104" height="36" rx="8" fill="{CARTE_2}" stroke="#3a515b"/>
      <text x="220" y="391" text-anchor="middle" class="val">{fr(I, 1)} A</text>
      <text x="122" y="362" text-anchor="end" class="leg">cathode (−)</text>
      <text x="318" y="362" text-anchor="start" class="leg">anode (+)</text>
      <text x="122" y="380" text-anchor="end" class="leg fort">H₂</text>
      <text x="318" y="380" text-anchor="start" class="leg fort">O₂</text>
      <text x="220" y="330" text-anchor="middle" class="leg">solution de KOH</text>"""
    return dessin_svg(440, 410, contenu, f"Voltamètre : {vh} {uh} de dihydrogène à la cathode, {vo} {uo} de dioxygène à l'anode", "cellule")

def schema_eclate():
    """Schéma de principe affiché tant que l'image SolidWorks n'est pas dans le dossier."""
    pieces = [("#3b4f58", "Flasque"), ("#1b2c33", "Joint"), ("#9fb0b8", "Inox 316L"), ("#1b2c33", "Joint"),
              ("#9fb0b8", "Inox 316L"), ("#1b2c33", "Joint"), ("#3b4f58", "Flasque")]
    corps = ""
    for k, (couleur, nom) in enumerate(pieces):
        x = 34 + k * 62
        corps += (f'<path d="M{x} 74 l34 -26 v128 l-34 26 Z" fill="{couleur}" stroke="#8fb0b8" stroke-opacity=".55"/>'
                  f'<path d="M{x} 74 h-7 v128 h7 Z" fill="{couleur}" stroke="#8fb0b8" stroke-opacity=".35"/>'
                  f'<text x="{x + 10}" y="{228 if k % 2 == 0 else 246}" text-anchor="middle" class="leg">{nom}</text>')
    axe = '<line x1="14" x2="456" y1="125" y2="125" stroke="#5d7680" stroke-dasharray="7 5"/>'
    return dessin_svg(470, 256, axe + corps, "Schéma de principe de l'empilement : flasques, joints et plaques d'inox", "eclate")

def etiquette(etat, texte):
    icone = {"bon": "✓", "neutre": "–", "attention": "!", "critique": "✕"}[etat]
    return f'<span class="tag {etat}"><i>{icone}</i>{texte}</span>'

# ─── 5. PAGE ET STYLE ────────────────────────────────────────────────────────
st.set_page_config(page_title="H₂ AI Suite v8.0, prototype INSAT", page_icon="⚗️", layout="wide",
                   initial_sidebar_state="collapsed")

st.html("""<style>
[data-testid="stAppViewContainer"], .stApp { background:#0b1418; color:#eaf2f3; }
[data-testid="stHeader"] { background:transparent; }
.block-container { max-width:1380px; padding:2.2rem 2rem 3rem; }
h1,h2,h3,p { margin:0; padding:0; }
.entete { display:flex; justify-content:space-between; align-items:flex-end; gap:24px; flex-wrap:wrap; padding-bottom:6px; }
.entete h1 { font-size:34px; line-height:1.15; font-weight:600; letter-spacing:-.01em; color:#eaf2f3; text-wrap:balance; }
.entete p { color:#9db0b7; font-size:16px; margin-top:6px; }
.entete .lieu { text-align:right; font-size:15px; line-height:1.5; }
.t { font-size:19px; line-height:1.3; font-weight:600; color:#eaf2f3; }
.d { font-size:15px; line-height:1.5; color:#9db0b7; margin-top:3px; max-width:70ch; }
[class*="st-key-carte"] { background:#121e24; border:1px solid #22343c; border-radius:16px; padding:22px 24px; }
.cellule { display:block; width:100%; max-width:470px; margin:0 auto; }
.eclate { display:block; width:100%; max-width:560px; margin:10px auto 0; }
.hero { font-size:76px; line-height:1; font-weight:600; letter-spacing:-.02em; color:#eaf2f3; white-space:nowrap; }
.hero small { font-size:30px; font-weight:400; color:#9db0b7; letter-spacing:0; margin-left:8px; }
.ligne { display:flex; justify-content:space-between; align-items:baseline; gap:16px; padding:11px 0; border-top:1px solid #22343c; font-size:16px; }
.ligne span { color:#9db0b7; } .ligne b { font-weight:600; font-size:19px; white-space:nowrap; }
.jauge { margin:20px 0 18px; }
.jauge .haut { display:flex; justify-content:space-between; align-items:baseline; font-size:16px; color:#9db0b7; }
.jauge .haut b { font-size:26px; font-weight:600; color:#eaf2f3; }
.piste { position:relative; height:10px; border-radius:5px; background:#0e3b36; margin:8px 0 5px; }
.piste > i { position:absolute; inset:0 auto 0 0; border-radius:5px; background:#14b397; }
.piste > u { position:absolute; top:-4px; bottom:-4px; width:2px; background:#eaf2f3; }
.jauge .note { font-size:14px; color:#9db0b7; }
.defile { overflow-x:auto; }
table.m { width:100%; border-collapse:collapse; font-size:16px; color:#eaf2f3; }
table.m th { text-align:left; font-weight:400; color:#9db0b7; font-size:14px; padding:0 14px 9px 0; border:0; white-space:nowrap; }
table.m td { padding:11px 14px 11px 0; border:0; border-top:1px solid #22343c; white-space:nowrap; }
table.m .n { text-align:right; font-variant-numeric:tabular-nums; } table.m tr.choisi td { background:#14302f; }
table.m tr.choisi td:first-child, table.m tr.choisi td:last-child { box-shadow:none; }
table.m td:first-child, table.m th:first-child { padding-left:12px; }
.bar { display:inline-block; vertical-align:middle; width:92px; height:8px; border-radius:4px; background:#22343c; margin-right:10px; overflow:hidden; }
.bar i { display:block; height:100%; background:#5f7883; border-radius:4px; } .bar.on i { background:#14b397; }
.tag i { font-style:normal; display:inline-grid; place-items:center; width:20px; height:20px; border-radius:50%; margin-right:8px; font-size:12px; color:#0b1418; background:#9db0b7; }
.tag i { font-weight:700; } .tag.bon i { background:#53c556; } .tag.attention i { background:#fbb315; } .tag.critique i { background:#f0716f; }
ul.faits { margin:14px 0 0; padding:0; list-style:none; } ul.faits li { padding:11px 0; border-top:1px solid #22343c; font-size:16px; line-height:1.5; color:#c9d6da; }
ul.faits b { color:#eaf2f3; font-weight:600; }
.vide { display:grid; place-items:center; text-align:center; min-height:256px; margin-top:12px; border:1px dashed #3a515b; border-radius:12px; color:#9db0b7; font-size:16px; line-height:1.6; padding:20px; }
.vide b { color:#eaf2f3; font-weight:600; }
.reponse { font-size:40px; line-height:1.1; font-weight:600; margin-top:4px; }
.pied { color:#9db0b7; font-size:14px; border-top:1px solid #22343c; padding-top:16px; margin-top:12px; }
[role="tab"] p { font-size:17px; }
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primary"] p { color:#04211d; font-weight:600; }
[data-testid="stWidgetLabel"] p { font-size:16px; color:#c9d6da; }
@media (max-width:640px) { .block-container{padding:3.2rem 1rem 2rem} .entete .lieu{text-align:left} .entete h1{font-size:27px} .hero{font-size:58px} [class*="st-key-carte"]{padding:18px 16px} }
</style>""")

st.html("""<div class="entete">
  <div><h1>H₂ AI Management Suite</h1><p>Produire de l'hydrogène par électrolyse : simulation du prototype INSAT</p></div>
  <p class="lieu">FST Tunis, Département Chimie et Data Science<br>Version 8.0, 2026</p>
</div>""")

# ─── 6. POSTE DE COMMANDE : RÉGLAGES, CELLULE, RÉSULTATS ─────────────────────
if "mat" not in st.session_state:
    st.session_state.mat = st.session_state.mat_retenu = 2

def garder_un_materiau():
    """Un second clic sur le matériau choisi ne doit pas laisser la sélection vide."""
    if st.session_state.mat is None:
        st.session_state.mat = st.session_state.mat_retenu
    st.session_state.mat_retenu = st.session_state.mat

col_reglages, col_cellule, col_resultats = st.columns([1.05, 1.1, 1], gap="small")

with col_reglages, st.container(key="carte_reglages", height="stretch"):
    titre("Réglages", "Tout le site se met à jour quand vous bougez un curseur.")
    I_val = st.slider("Courant (A)", 0.5, 30.0, 12.0, 0.5, format="%.1f", key="courant")
    t_val = st.slider("Durée de la session (min)", 1, 120, 45, 1, key="duree")
    S_val = st.slider("Surface active des plaques (cm²)", 2, 100, 40, 1, key="surface")
    st.pills("Matériau des électrodes", list(MAT_NAMES), format_func=MAT_NAMES.get, key="mat",
             on_change=garder_un_materiau)
    m_val = st.session_state.mat or st.session_state.mat_retenu

vol = calc_volume(I_val, t_val, S_val, m_val)
eff = calc_eff(I_val, t_val, S_val, m_val)
cout = calc_cout(I_val, t_val)
debit = vol / t_val * 60
v_txt, v_unite = volume_lisible(vol)

with col_cellule, st.container(key="carte_cellule", height="stretch"):
    st.html(voltametre(I_val, vol, m_val))
    st.html('<p class="d" style="text-align:center;margin:0 auto">Volumes en litres. Schéma de principe : '
            'deux volumes de H₂ pour un volume de O₂.</p>')

with col_resultats, st.container(key="carte_resultats", height="stretch"):
    st.html(f"""
    <p class="d">Hydrogène produit</p>
    <div class="hero">{v_txt}<small>{v_unite}</small></div>
    <div class="jauge">
      <div class="haut"><span>Rendement de la cellule</span><b>{fr(eff, 1)} %</b></div>
      <div class="piste"><i style="width:{eff:.1f}%"></i><u style="left:{SEUIL_RENDEMENT}%"></u></div>
      <div class="note">Seuil industriel : {SEUIL_RENDEMENT} %. {"Atteint." if eff >= SEUIL_RENDEMENT else "Non atteint."}</div>
    </div>
    <div class="ligne"><span>Débit</span><b>{fr(debit, 2)} L/h</b></div>
    <div class="ligne"><span>Coût de l'énergie (STEG)</span><b>{fr(cout * 1000, 2)} millimes</b></div>
    <div class="ligne"><span>{MAT_NAMES[m_val]}, score global</span><b>{MAT_SCORES[m_val]} / 100</b></div>
    """)

# ─── 7. ANALYSES ─────────────────────────────────────────────────────────────
o_simu, o_mat, o_proto, o_modele, o_rapport = st.tabs(["Simulation", "Matériaux", "Prototype", "Modèle et IA", "Rapport"])

Is = np.linspace(0.5, 30.0, 60)

def point_de_reglage(fig, x, y, texte, a_gauche):
    fig.add_trace(go.Scatter(
        x=[x], y=[y], mode="markers+text", text=[texte], textposition="top left" if a_gauche else "bottom right",
        textfont=dict(color=ENCRE, size=14), marker=dict(size=13, color=ENCRE, line=dict(color=CARTE, width=3)),
        hoverinfo="skip", cliponaxis=False))

with o_simu:
    g1, g2 = st.columns(2, gap="small")
    with g1, st.container(key="carte_volume"):
        titre("Volume selon le courant", f"{MAT_NAMES[m_val]}, {t_val} min, {S_val} cm². La bande claire est la zone de courant optimale.")
        v_courbe = [calc_volume(i, t_val, S_val, m_val) for i in Is]
        fig = go.Figure()
        fig.add_vrect(x0=ZONE_OPTIMALE[0], x1=ZONE_OPTIMALE[1], fillcolor="rgba(20,179,151,.10)", line_width=0, layer="below")
        for x, cote, nom in ((0, "left", "Sous-régime"), (ZONE_OPTIMALE[1], "right", "Zone optimale"), (30.5, "right", "Sur-régime")):
            fig.add_annotation(x=x, xanchor=cote, y=1, yref="paper", yanchor="top", text=nom, showarrow=False, font=dict(size=11, color=ENCRE_2))
        fig.add_trace(go.Scatter(x=Is, y=v_courbe, mode="lines", line=dict(color=ACCENT, width=2),
                                 hovertemplate="%{x:.1f} A<br>%{y:.2f} L<extra></extra>"))
        point_de_reglage(fig, I_val, vol, f"{v_txt} {v_unite}", a_gauche=I_val > 15)
        mise_en_page(fig, 330, "Courant (A)", "Volume de H₂ (L)", hovermode="x")
        fig.update_xaxes(range=[0, 31]); fig.update_yaxes(range=[0, max(v_courbe) * 1.18])
        st.plotly_chart(fig, width="stretch", config=SANS_BARRE, key="g_volume")

    with g2, st.container(key="carte_rendement"):
        titre("Rendement selon le courant", "Plus le courant monte, plus la résistance de l'électrode fait perdre de l'énergie.")
        e_courbe = [calc_eff(i, t_val, S_val, m_val) for i in Is]
        fig = go.Figure()
        fig.add_hline(y=SEUIL_RENDEMENT, line=dict(color=ENCRE_2, width=1.5, dash="6px,4px"))
        fig.add_annotation(x=0, xref="paper", xanchor="left", y=SEUIL_RENDEMENT, yanchor="top", showarrow=False,
                           text=f"Seuil industriel, {SEUIL_RENDEMENT} %", font=dict(size=12, color=ENCRE_2))
        fig.add_trace(go.Scatter(x=Is, y=e_courbe, mode="lines", line=dict(color=ACCENT, width=2),
                                 hovertemplate="%{x:.1f} A<br>%{y:.1f} %<extra></extra>"))
        point_de_reglage(fig, I_val, eff, f"{fr(eff, 1)} %", a_gauche=I_val > 15)
        mise_en_page(fig, 330, "Courant (A)", "Rendement (%)", hovermode="x")
        fig.update_xaxes(range=[0, 31]); fig.update_yaxes(range=[0, 112], tickvals=[0, 25, 50, 75, 100])
        st.plotly_chart(fig, width="stretch", config=SANS_BARRE, key="g_rendement")

    g3, g4 = st.columns([1.35, 1], gap="small")
    with g3, st.container(key="carte_production", height="stretch"):
        titre("Carte de production", "Chaque ligne relie les réglages qui donnent le même volume. Le point blanc est votre réglage.")
        durees = np.linspace(1, 120, 60)
        z = np.array([[calc_volume(i, d, S_val, m_val) for i in Is] for d in durees])
        fig = go.Figure(go.Contour(
            x=Is, y=durees, z=z, colorscale=RAMPE, zmin=0, zmax=30,
            contours=dict(start=2.5, end=27.5, size=2.5, coloring="heatmap", showlabels=True, labelfont=dict(color="#ffffff", size=12, family=POLICE)),
            line=dict(color="rgba(255,255,255,.45)", width=1),
            colorbar=dict(ticksuffix=" L", thickness=12, outlinewidth=0,
                          tickvals=[0, 10, 20, 30], tickfont=dict(color=ENCRE_2, size=12)),
            hovertemplate="%{x:.1f} A pendant %{y:.0f} min<br>%{z:.2f} L<extra></extra>"))
        fig.add_trace(go.Scatter(x=[I_val], y=[t_val], mode="markers", hoverinfo="skip",
                                 marker=dict(size=15, color="#ffffff", line=dict(color=FOND, width=3))))
        mise_en_page(fig, 360, "Courant (A)", "Durée (min)")
        st.plotly_chart(fig, width="stretch", config=SANS_BARRE, key="g_carte")

    with g4, st.container(key="carte_objectif", height="stretch"):
        titre("Atteindre un volume précis", "Indiquez le volume voulu, le site calcule le réglage.")
        cible = st.number_input("Volume de H₂ voulu (L)", 0.1, 100.0, 5.0, 0.5, key="cible")
        t_requis = cible / calc_volume(I_val, 1, S_val, m_val)
        i_requis = cible / calc_volume(1, t_val, S_val, m_val)
        suite = (f"<b>{fr(i_requis, 1)} A</b> en gardant {t_val} min" if i_requis <= 30
                 else f"impossible en {t_val} min : il faudrait {fr(i_requis, 1)} A, le maximum est 30 A")
        st.html(f"""
        <p class="d" style="margin-top:8px">À {fr(I_val, 1)} A, il faut</p>
        <div class="reponse">{duree_lisible(t_requis)}</div>
        <ul class="faits" style="margin-top:22px">
          <li>Autre solution : {suite}.</li>
          <li>Coût pour {duree_lisible(t_requis)} à {fr(I_val, 1)} A : <b>{fr(calc_cout(I_val, t_requis) * 1000, 2)} millimes</b>.</li>
        </ul>""")

with o_mat:
    a, b = st.columns([1, 1.25], gap="small")
    with a, st.container(key="carte_comparaison", height="stretch"):
        titre("Volume par matériau", f"Même réglage pour tous : {fr(I_val, 1)} A, {t_val} min, {S_val} cm².")
        ordre = sorted(MAT_NAMES, key=lambda k: MAT_COEFFS[k])
        vols = [calc_volume(I_val, t_val, S_val, k) for k in ordre]
        fig = go.Figure(go.Bar(
            x=vols, y=[MAT_NAMES[k] for k in ordre], orientation="h", width=0.46,
            marker=dict(color=[ACCENT if k == m_val else NEUTRE for k in ordre], cornerradius=4),
            text=[" ".join(volume_lisible(v)) for v in vols], textposition="outside", textfont=dict(color=ENCRE, size=14),
            cliponaxis=False, hovertemplate="%{y} : %{x:.3f} L<extra></extra>"))
        mise_en_page(fig, 350, "Volume de H₂ (L)", "")
        fig.update_xaxes(range=[0, max(vols) * 1.2]); fig.update_yaxes(showgrid=False, tickfont=dict(color=ENCRE, size=14))
        st.plotly_chart(fig, width="stretch", config=SANS_BARRE, key="g_materiaux")

    with b, st.container(key="carte_profils", height="stretch"):
        titre("Profil des trois candidats", "Notes sur 100. La meilleure note de chaque ligne est en vert.")
        lignes = ""
        for k, critere in enumerate(CRITERES):
            notes = [PROFILS[m][k] for m in PROFILS]
            cellules = "".join(f'<td><span class="bar {"on" if n == max(notes) else ""}"><i style="width:{n}%"></i></span>{n}</td>' for n in notes)
            lignes += f"<tr><td>{critere}</td>{cellules}</tr>"
        st.html('<div class="defile" style="margin-top:14px"><table class="m"><tr><th>Critère</th>'
                + "".join(f"<th>{MAT_NAMES[m]}</th>" for m in PROFILS) + f"</tr>{lignes}</table></div>")

    with st.container(key="carte_tableau"):
        titre("Les six matériaux", f"{MAT_NAMES[m_val]} est le matériau sélectionné dans les réglages.")
        lignes = ""
        for k in sorted(MAT_NAMES, key=lambda k: -MAT_SCORES[k]):
            choisi = k == m_val
            lignes += (f'<tr class="{"choisi" if choisi else ""}"><td>{MAT_NAMES[k]}</td>'
                       f'<td><span class="bar {"on" if choisi else ""}"><i style="width:{MAT_SCORES[k]}%"></i></span>{MAT_SCORES[k]}</td>'
                       f'<td class="n">{fr(calc_eff(I_val, t_val, S_val, k), 1)} %</td>'
                       f'<td class="n">{" ".join(volume_lisible(calc_volume(I_val, t_val, S_val, k)))}</td>'
                       f'<td class="n">{fr(MAT_RESIST[k], 3)} Ω</td><td style="padding-left:22px">{etiquette(*MAT_USAGE[k])}</td></tr>')
        st.html('<div class="defile" style="margin-top:14px"><table class="m"><tr><th>Matériau</th><th>Score global</th><th class="n">Rendement</th>'
                f'<th class="n">Volume</th><th class="n">Résistance</th><th style="padding-left:22px">Usage</th></tr>{lignes}</table></div>')

with o_proto:
    a, b = st.columns(2, gap="small")
    with a, st.container(key="carte_cao", height="stretch"):
        titre("Conception 3D sous SolidWorks")
        image = trouver_image(IMAGE_CAO)
        if image:
            st.image(image, caption="Vue éclatée de l'électrolyseur", width="stretch")
        else:
            st.html(schema_eclate() + '<p class="d" style="text-align:center;margin:0 auto">Schéma de principe de l\'empilement, sans échelle.</p>')
        st.html("""<ul class="faits">
          <li><b>Géométrie :</b> configuration multi-plaques pour réduire la résistance interne.</li>
          <li><b>Étanchéité :</b> joints en élastomère dimensionnés par simulation de contraintes.</li>
          <li><b>Distance entre électrodes :</b> réduite au minimum critique pour maximiser le champ électrique.</li></ul>""")
    with b, st.container(key="carte_photo", height="stretch"):
        titre("Prototype fabriqué à l'INSAT")
        image = trouver_image(IMAGE_PROTOTYPE)
        if image:
            st.image(image, caption="Prototype réel fabriqué et testé à l'INSAT", width="stretch")
        else:
            st.html(f'<div class="vide"><div>La photo du prototype s\'affichera ici.<br>Nom du fichier : <b>{IMAGE_PROTOTYPE}</b></div></div>')
        st.html("""<ul class="faits">
          <li><b>Cellule :</b> électrolyse alcaline avec une solution de KOH.</li>
          <li><b>Plaques :</b> inox 316L, découpées selon le modèle CAO exact.</li>
          <li><b>Validation :</b> les mesures du prototype ont servi à calibrer les modèles prédictifs d'IA.</li></ul>""")

with o_modele:
    a, b = st.columns([1.35, 1], gap="small")
    with a, st.container(key="carte_equations", height="stretch"):
        titre("Les équations du calcul", "Elles donnent le volume, le rendement et le coût affichés sur ce site.")
        st.markdown("**Volume d'hydrogène** : loi de Faraday et gaz parfait, puis correction du matériau et de la surface")
        st.latex(r"V = \frac{I\,t}{2F}\cdot\frac{RT}{P}\cdot k_{mat}\cdot\left(1+0{,}04\,\log_{10}S\right)")
        st.markdown("**Rendement** : 3 Wh par litre de H₂, rapportés à l'énergie fournie à la cellule (plafonné à 100 %)")
        st.latex(r"\eta = \frac{3\,V}{I\,(1{,}23 + R_{mat}\,I)\;t_h}")
        st.markdown("**Coût** : énergie à la tension de 1,23 V, au tarif STEG")
        st.latex(r"C = \frac{1{,}23\;I\;t_h}{1000}\times 0{,}218\ \text{DT}")
        st.markdown(f"**Avec vos réglages** : {fr(I_val, 1)} A pendant {t_val * 60} s, {S_val} cm², {MAT_NAMES[m_val]}")
        tex = lambda x, d: fr(x, d).replace(",", "{,}").replace("\u202f", r"\,")
        v_ideal = I_val * t_val * 60 / (2 * F_CONST) * R_CONST * T_CONST / 101325.0 * 1000
        st.latex(rf"V = {tex(v_ideal, 3)}\ \text{{L}} \times {tex(MAT_COEFFS[m_val], 2)} \times {tex(1 + 0.04 * np.log10(S_val), 3)} = {tex(vol, 3)}\ \text{{L}}")
    with b, st.container(key="carte_ia", height="stretch"):
        scores = sorted(SCORES_IA, key=lambda s: s[1])
        nom, meilleur = scores[-1]
        titre("Modèle d'IA retenu")
        st.html(f'<div class="hero" style="margin-top:14px">{fr(meilleur, 1)}<small>%</small></div>'
                f'<p class="d" style="margin-top:8px">Coefficient de détermination R² du modèle {nom}.</p>')
        if len(scores) > 1:
            bas = max(0, min(s for _, s in scores) - 3)
            fig = go.Figure(go.Scatter(
                x=[s for _, s in scores], y=[n for n, _ in scores], mode="markers+text",
                marker=dict(size=13, color=[NEUTRE] * (len(scores) - 1) + [ACCENT]),
                text=[fr(s, 1) for _, s in scores], textposition="middle right", textfont=dict(color=ENCRE, size=13),
                cliponaxis=False, hovertemplate="%{y} : %{x:.1f} %<extra></extra>"))
            mise_en_page(fig, 60 + 34 * len(scores), "R² (%)", "")
            fig.update_xaxes(range=[bas, 101]); fig.update_yaxes(tickfont=dict(color=ENCRE, size=13))
            st.plotly_chart(fig, width="stretch", config=SANS_BARRE, key="g_ia")
        st.html(f"""<div style="margin-top:22px"><h3 class="t" style="margin-bottom:10px">Constantes</h3>
          <div class="ligne"><span>Faraday, F</span><b>{fr(F_CONST, 0)} C/mol</b></div>
          <div class="ligne"><span>Gaz parfait, R</span><b>{fr(R_CONST, 3)} J/(mol·K)</b></div>
          <div class="ligne"><span>Température, T</span><b>{fr(T_CONST, 2)} K</b></div>
          <div class="ligne"><span>Coefficient {MAT_NAMES[m_val]}, k</span><b>{fr(MAT_COEFFS[m_val], 2)}</b></div>
          <div class="ligne"><span>Résistance {MAT_NAMES[m_val]}, R</span><b>{fr(MAT_RESIST[m_val], 3)} Ω</b></div></div>""")

# ─── 8. RAPPORT ET EXPORT ────────────────────────────────────────────────────
df_mat = pd.DataFrame({
    "Matériau": [MAT_NAMES[m] for m in MAT_NAMES],
    "Score Global": [MAT_SCORES[m] for m in MAT_NAMES],
    "Rendement (%)": [round(calc_eff(I_val, t_val, S_val, m), 1) for m in MAT_NAMES],
    "Volume (L)": [round(calc_volume(I_val, t_val, S_val, m), 4) for m in MAT_NAMES],
})

def rapport_html():
    lignes = "".join(
        f'<tr{" class=c" if k == m_val else ""}><td>{MAT_NAMES[k]}</td><td>{MAT_SCORES[k]}</td>'
        f"<td>{fr(calc_eff(I_val, t_val, S_val, k), 1)} %</td><td>{fr(calc_volume(I_val, t_val, S_val, k), 4)} L</td>"
        f"<td>{MAT_USAGE[k][1]}</td></tr>" for k in MAT_NAMES)
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Rapport de simulation H₂</title><style>
body{{font:16px/1.55 Bahnschrift,'Segoe UI',sans-serif;color:#16242a;background:#fff;max-width:780px;margin:48px auto;padding:0 24px}}
h1{{font-size:30px;line-height:1.2;margin:0}} h2{{font-size:19px;margin:36px 0 8px}} p{{margin:6px 0;color:#4b5f67}}
.v{{font-size:60px;font-weight:600;line-height:1;margin:28px 0 4px;color:#16242a}} table{{width:100%;border-collapse:collapse}}
td,th{{text-align:left;padding:9px 10px;border-bottom:1px solid #d9e2e5}} th{{font-weight:400;color:#4b5f67}} .c td{{background:#e2f5f1}}
@media print{{body{{margin:0 auto}} .c td{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}</style></head><body>
<h1>Rapport de simulation : électrolyse de l'eau</h1><p>FST Tunis, Département Chimie et Data Science. Prototype INSAT 2026.</p>
<p class="v">{v_txt} {v_unite}</p><p>d'hydrogène produit avec des électrodes en {MAT_NAMES[m_val]}</p>
<h2>Réglages et résultats</h2><table>
<tr><td>Courant</td><td>{fr(I_val, 1)} A</td></tr><tr><td>Durée de la session</td><td>{t_val} min</td></tr>
<tr><td>Surface active</td><td>{S_val} cm²</td></tr><tr><td>Rendement de la cellule</td><td>{fr(eff, 1)} %</td></tr>
<tr><td>Débit de H₂</td><td>{fr(debit, 2)} L/h</td></tr><tr><td>Coût de l'énergie (STEG)</td><td>{fr(cout, 4)} DT</td></tr></table>
<h2>Comparaison des matériaux</h2><table><tr><th>Matériau</th><th>Score</th><th>Rendement</th><th>Volume</th><th>Usage</th></tr>{lignes}</table>
<h2>Modèle de calcul</h2><p>V = (I·t / 2F) · (RT / P) · k · (1 + 0,04·log₁₀S), avec k = {fr(MAT_COEFFS[m_val], 2)} pour {MAT_NAMES[m_val]}.</p>
</body></html>"""

with o_rapport:
    a, b = st.columns([1, 1.25], gap="small")
    with a, st.container(key="carte_export", height="stretch"):
        titre("Exporter cette simulation", f"{MAT_NAMES[m_val]}, {fr(I_val, 1)} A, {t_val} min, {S_val} cm².")
        st.download_button("Télécharger le rapport", rapport_html().encode("utf-8"), type="primary", width="stretch",
                           file_name=f"Rapport_H2_{MAT_NAMES[m_val].replace(' ', '_')}_{I_val}A_{t_val}min.html", mime="text/html", key="dl_html")
        st.download_button("Télécharger les données (CSV)", df_mat.to_csv(index=False).encode("utf-8-sig"), width="stretch",
                           file_name=f"Rapport_INSAT_I_{I_val}A.csv", mime="text/csv", key="dl_csv")
        st.html('<p class="d">Le rapport s\'ouvre dans le navigateur. Pour obtenir un PDF, faites Ctrl + P puis « Enregistrer au format PDF ».</p>')
    with b, st.container(key="carte_donnees", height="stretch"):
        titre("Données exportées")
        st.dataframe(df_mat, width="stretch", hide_index=True)

st.html('<p class="pied">FST Tunis, Département Chimie et Data Science. Analyse de la production de H₂ par électrolyse, prototype INSAT 2026.</p>')
