import base64
import json
import math
import re
import unicodedata
import urllib.request
from datetime import date
from io import BytesIO

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

# =============================================================================
# CONFIGURAÇÕES INICIAIS E ESTILO (PADRÃO MARCENARIA & DESIGN)
# =============================================================================
URL_PLANILHA_PADRAO = (
    "https://docs.google.com/spreadsheets/d/1V8yuORD09ksHpdKwOrnEuNniK2fYmxZt/"
    "edit?usp=drive_link&ouid=100851507111179901106&rtpof=true&sd=true"
)

AREA_CHAPA_PADRAO_M2 = (2750 / 1000.0) * (1850 / 1000.0)  # 5,0875 m²

# Tabela fallback usada apenas se a planilha online estiver inacessível/sem internet
PRECOS_PADRAO_FALLBACK = [
    {"Material": "Branco TX 2 Faces", "Espessura_mm": 18, "Largura_mm": 1850, "Comprimento_mm": 2750, "Preco_Chapa": 310.0},
    {"Material": "Branco TX 2 Faces", "Espessura_mm": 15, "Largura_mm": 1850, "Comprimento_mm": 2750, "Preco_Chapa": 270.0},
    {"Material": "Branco TX 1 Face (Fundo)", "Espessura_mm": 6, "Largura_mm": 1850, "Comprimento_mm": 2750, "Preco_Chapa": 145.0},
    {"Material": "Freijó Puro / Louro Freijó", "Espessura_mm": 18, "Largura_mm": 1850, "Comprimento_mm": 2750, "Preco_Chapa": 440.0},
    {"Material": "Freijó Puro / Louro Freijó", "Espessura_mm": 15, "Largura_mm": 1850, "Comprimento_mm": 2750, "Preco_Chapa": 390.0},
    {"Material": "Madeirado / Unicolor Padrão", "Espessura_mm": 18, "Largura_mm": 1850, "Comprimento_mm": 2750, "Preco_Chapa": 420.0},
    {"Material": "Madeirado / Unicolor Padrão", "Espessura_mm": 15, "Largura_mm": 1850, "Comprimento_mm": 2750, "Preco_Chapa": 370.0},
]


# =============================================================================
# UTILITÁRIOS
# =============================================================================
def format_brl(valor: float) -> str:
    s = f"{float(valor):,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def normalizar_texto(txt: str) -> str:
    txt = str(txt or "").strip().lower()
    txt = unicodedata.normalize("NFKD", txt)
    txt = "".join(ch for ch in txt if not unicodedata.combining(ch))
    txt = re.sub(r"[^a-z0-9\s]+", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def converter_para_float(val) -> float:
    if pd.isna(val):
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace("R$", "").replace(" ", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def extrair_id_google_sheets(url: str) -> tuple[str | None, str | None]:
    url = (url or "").strip()
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", url)
    if not match:
        match = re.search(r"[?&]id=([a-zA-Z0-9-_]+)", url)
    sheet_id = match.group(1) if match else None
    gid_match = re.search(r"gid=(\d+)", url)
    gid = gid_match.group(1) if gid_match else None
    return sheet_id, gid


def baixar_bytes_url(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; MarcenariaPrecificador/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def botao_baixar_sem_sair(
    label: str,
    data_bytes: bytes,
    file_name: str,
    mime: str,
    cor: str = "#9b7438",
):
    """Usa navigator.share no iPhone para salvar/compartilhar sem travar o app."""
    b64 = base64.b64encode(data_bytes).decode("ascii")
    label_js = json.dumps(label)
    file_name_js = json.dumps(file_name)
    mime_js = json.dumps(mime)

    html_code = f"""
    <div style="margin: 0; padding: 0;">
      <button id="btn_dl" style="
        width: 100%;
        padding: 11px 16px;
        background-color: {cor};
        color: white;
        border: none;
        border-radius: 8px;
        font-size: 15px;
        font-weight: 600;
        cursor: pointer;
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      "></button>
    </div>
    <script>
      const btn = document.getElementById("btn_dl");
      btn.textContent = {label_js};

      function b64ToBlob(b64Data, contentType) {{
        const byteChars = atob(b64Data);
        const byteNumbers = new Array(byteChars.length);
        for (let i = 0; i < byteChars.length; i++) {{
          byteNumbers[i] = byteChars.charCodeAt(i);
        }}
        return new Blob([new Uint8Array(byteNumbers)], {{ type: contentType }});
      }}

      btn.addEventListener("click", async () => {{
        const blob = b64ToBlob("{b64}", {mime_js});
        const file = new File([blob], {file_name_js}, {{ type: {mime_js} }});

        if (navigator.canShare && navigator.canShare({{ files: [file] }})) {{
          try {{
            await navigator.share({{
              files: [file],
              title: {file_name_js}
            }});
            return;
          }} catch (err) {{
            if (err && err.name === "AbortError") return;
          }}
        }}

        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = {file_name_js};
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 10000);
      }});
    </script>
    """
    components.html(html_code, height=54)


# =============================================================================
# LEITURA DO CSV DO SKETCHUP E DA TABELA DE PREÇOS DE MDF
# =============================================================================
def ler_csv_pecas(uploaded_file) -> pd.DataFrame:
    raw = uploaded_file.getvalue()
    texto = raw.decode("utf-8-sig", errors="replace")
    primeira_linha = texto.splitlines()[0] if texto.splitlines() else ""
    sep = ";" if primeira_linha.count(";") >= primeira_linha.count(",") else ","

    df = pd.read_csv(BytesIO(raw), sep=sep, encoding="utf-8-sig")
    df.columns = [str(c).strip() for c in df.columns]

    col_obrigatorias = ["Modulo", "Material", "Espessura_mm", "Quantidade", "Area_Total_m2"]
    faltantes = [c for c in col_obrigatorias if c not in df.columns]
    if faltantes:
        raise ValueError(
            f"O CSV não contém as colunas esperadas: {', '.join(faltantes)}. "
            "Exporte usando o plugin Marcenaria & Design no SketchUp."
        )

    for col_num in ["Espessura_mm", "Comprimento_mm", "Largura_mm", "Quantidade", "Area_Unit_m2", "Area_Total_m2"]:
        if col_num in df.columns:
            df[col_num] = df[col_num].apply(converter_para_float)

    df["Modulo"] = df["Modulo"].fillna("Módulo Sem Nome").astype(str).str.strip()
    df["Material"] = df["Material"].fillna("Sem Material").astype(str).str.strip()
    df["Espessura_mm"] = df["Espessura_mm"].round(1)
    if "Etiqueta" not in df.columns:
        df["Etiqueta"] = "Sem Etiqueta"
    else:
        df["Etiqueta"] = df["Etiqueta"].fillna("Sem Etiqueta").astype(str).str.strip()

    return df


def padronizar_tabela_precos(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    if "Material" not in df.columns or "Espessura_mm" not in df.columns or "Preco_Chapa" not in df.columns:
        raise ValueError(
            "A planilha de preços precisa ter as colunas: Material, Espessura_mm e Preco_Chapa."
        )

    df["Material"] = df["Material"].fillna("").astype(str).str.strip()
    df["Espessura_mm"] = df["Espessura_mm"].apply(converter_para_float).round(1)
    df["Preco_Chapa"] = df["Preco_Chapa"].apply(converter_para_float)

    if "Largura_mm" in df.columns:
        df["Largura_mm"] = df["Largura_mm"].apply(converter_para_float).replace(0, 1850)
    else:
        df["Largura_mm"] = 1850.0

    if "Comprimento_mm" in df.columns:
        df["Comprimento_mm"] = df["Comprimento_mm"].apply(converter_para_float).replace(0, 2750)
    else:
        df["Comprimento_mm"] = 2750.0

    df["Area_Chapa_m2"] = (df["Largura_mm"] / 1000.0) * (df["Comprimento_mm"] / 1000.0)
    df = df[df["Material"] != ""].reset_index(drop=True)
    return df


@st.cache_data(ttl=300, show_spinner=False)
def carregar_tabela_google_sheets(url_original: str) -> pd.DataFrame:
    """
    Lê tanto Planilhas Google nativas quanto arquivos .xlsx salvos no Google Drive
    (links com rtpof=true&sd=true), testando CSV e fallback automático para XLSX.
    """
    url_original = (url_original or "").strip()
    sheet_id, gid = extrair_id_google_sheets(url_original)

    tentativas: list[tuple[str, str]] = []
    if sheet_id:
        url_csv = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"
        if gid:
            url_csv += f"&gid={gid}"
        tentativas.append(("csv", url_csv))
        tentativas.append(("xlsx", f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=xlsx"))
        tentativas.append(("xlsx", f"https://drive.google.com/uc?export=download&id={sheet_id}"))
    else:
        tentativas.append(("csv", url_original))

    ultimo_erro = None
    for tipo, url_teste in tentativas:
        try:
            raw = baixar_bytes_url(url_teste)
            inicio = raw[:300].lstrip().lower()
            if inicio.startswith(b"<!doctype html") or inicio.startswith(b"<html"):
                raise ValueError(
                    "O Google retornou página de login/permissão. Verifique se o arquivo está "
                    "compartilhado como 'Qualquer pessoa com o link pode ver'."
                )
            if tipo == "csv":
                texto = raw.decode("utf-8-sig", errors="replace")
                primeira = texto.splitlines()[0] if texto.splitlines() else ""
                sep = ";" if primeira.count(";") > primeira.count(",") else ","
                df = pd.read_csv(BytesIO(raw), sep=sep, encoding="utf-8-sig")
            else:
                df = pd.read_excel(BytesIO(raw))
            return padronizar_tabela_precos(df)
        except Exception as e:
            ultimo_erro = e

    raise ValueError(
        f"Não foi possível carregar a planilha do Google Drive/Sheets. "
        f"Confira se ela está com acesso 'Qualquer pessoa com o link pode ver'. Detalhe: {ultimo_erro}"
    )


def sugerir_correspondencia_mdf(
    material_skp: str,
    espessura_mm: float,
    df_precos: pd.DataFrame,
) -> tuple[str, float, float]:
    """Encontra automaticamente o melhor padrão na tabela de preços pelo nome + espessura."""
    if df_precos.empty:
        return ("Manual", 0.0, AREA_CHAPA_PADRAO_M2)

    candidatos = df_precos[
        (df_precos["Espessura_mm"] - float(espessura_mm)).abs() <= 0.5
    ]
    if candidatos.empty:
        candidatos = df_precos

    tokens_skp = set(normalizar_texto(material_skp).split()) - {"mdf", "chapa", "de", "da", "do"}
    melhor_score = -1
    melhor_row = None

    for _, row in candidatos.iterrows():
        tokens_tab = set(normalizar_texto(row["Material"]).split()) - {"mdf", "chapa", "de", "da", "do"}
        intersecao = len(tokens_skp & tokens_tab)
        score = intersecao * 10
        if normalizar_texto(material_skp) in normalizar_texto(row["Material"]) or normalizar_texto(row["Material"]) in normalizar_texto(material_skp):
            score += 15
        if row["Preco_Chapa"] > 0:
            score += 1
        if score > melhor_score:
            melhor_score = score
            melhor_row = row

    if melhor_row is None or melhor_score <= 1:
        return ("Definir preço manualmente", 0.0, AREA_CHAPA_PADRAO_M2)

    return (
        f"{melhor_row['Material']} ({melhor_row['Espessura_mm']:g}mm)",
        float(melhor_row["Preco_Chapa"]),
        float(melhor_row["Area_Chapa_m2"]),
    )


# =============================================================================
# MOTOR DE CÁLCULO (RATEIO DE CHAPAS INTEIRAS + FITA + FERRAGENS + MARGEM)
# =============================================================================
def calcular_precificacao(
    df_pecas: pd.DataFrame,
    df_materiais_cfg: pd.DataFrame,
    df_modulos_cfg: pd.DataFrame,
    params: dict,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    perda_fator = 1.0 + (params["perda_mdf_pct"] / 100.0)
    modo_chapa_inteira = params["modo_calculo_mdf"] == "Chapas inteiras (rateio por projeto)"

    resumo_chapas = (
        df_pecas.groupby(["Material", "Espessura_mm"], as_index=False)["Area_Total_m2"]
        .sum()
        .rename(columns={"Area_Total_m2": "Area_Liquida_m2"})
    )

    cfg_map = {}
    for _, r in df_materiais_cfg.iterrows():
        cfg_map[(r["Material"], float(r["Espessura_mm"]))] = {
            "preco_chapa": float(r["Preco_Chapa"]),
            "area_chapa": float(r["Area_Chapa_m2"]) if float(r["Area_Chapa_m2"]) > 0 else AREA_CHAPA_PADRAO_M2,
        }

    linhas_chapas = []
    custo_por_m2_efetivo = {}

    for _, row in resumo_chapas.iterrows():
        chave = (row["Material"], float(row["Espessura_mm"]))
        cfg = cfg_map.get(chave, {"preco_chapa": 0.0, "area_chapa": AREA_CHAPA_PADRAO_M2})
        area_liq = float(row["Area_Liquida_m2"])
        area_com_perda = area_liq * perda_fator
        chapas_exatas = area_com_perda / cfg["area_chapa"]
        chapas_inteiras = int(math.ceil(chapas_exatas)) if area_liq > 0 else 0

        if modo_chapa_inteira:
            custo_total_mat = chapas_inteiras * cfg["preco_chapa"]
        else:
            custo_total_mat = chapas_exatas * cfg["preco_chapa"]

        custo_por_m2_efetivo[chave] = (custo_total_mat / area_liq) if area_liq > 0 else 0.0

        linhas_chapas.append(
            {
                "Material": row["Material"],
                "Espessura_mm": row["Espessura_mm"],
                "Area_Liquida_m2": round(area_liq, 2),
                "Area_com_Perda_m2": round(area_com_perda, 2),
                "Chapas_Exatas": round(chapas_exatas, 2),
                "Chapas_Inteiras": chapas_inteiras,
                "Preco_Chapa": cfg["preco_chapa"],
                "Custo_Total_MDF": round(custo_total_mat, 2),
            }
        )

    df_chapas_out = pd.DataFrame(linhas_chapas)

    mod_cfg_map = {str(r["Modulo"]): r for _, r in df_modulos_cfg.iterrows()}
    linhas_modulos = []

    for modulo, grupo in df_pecas.groupby("Modulo", sort=False):
        custo_mdf_mod = 0.0
        area_total_mod = float(grupo["Area_Total_m2"].sum())
        qtd_pecas_mod = int(grupo["Quantidade"].sum())

        for (mat, esp), sub in grupo.groupby(["Material", "Espessura_mm"]):
            area_sub = float(sub["Area_Total_m2"].sum())
            custo_mdf_mod += area_sub * custo_por_m2_efetivo.get((mat, float(esp)), 0.0)

        if params["ignorar_fita_fundo"]:
            area_fita_base = float(grupo[grupo["Espessura_mm"] > 9.0]["Area_Total_m2"].sum())
        else:
            area_fita_base = area_total_mod

        metros_fita = area_fita_base * params["fator_fita_m_por_m2"]
        custo_fita = metros_fita * params["preco_metro_fita"]

        mcfg = mod_cfg_map.get(str(modulo), {})
        qtd_dobr = int(mcfg.get("Dobradicas", 0))
        qtd_corr = int(mcfg.get("Corredicas_Pares", 0))
        qtd_pux = int(mcfg.get("Puxadores", 0))
        outras_ferr = float(mcfg.get("Outras_Ferragens_R$", 0.0))
        horas_maq = float(mcfg.get("Horas_Maquina", 0.0))
        ambiente = str(mcfg.get("Ambiente", "GERAL")).strip() or "GERAL"

        custo_ferragens = (
            qtd_dobr * params["preco_dobradica"]
            + qtd_corr * params["preco_corredica"]
            + qtd_pux * params["preco_puxador"]
            + outras_ferr
        )
        custo_mao_obra = horas_maq * params["custo_hora_maquina"]

        custo_total = custo_mdf_mod + custo_fita + custo_ferragens + custo_mao_obra

        margem_pct = params["margem_lucro_pct"] / 100.0
        imposto_pct = params["imposto_taxas_pct"] / 100.0

        if params["metodo_margem"] == "Markup sobre custo":
            preco_venda = custo_total * (1.0 + margem_pct + imposto_pct)
        else:
            divisor = max(0.05, 1.0 - margem_pct - imposto_pct)
            preco_venda = custo_total / divisor

        lucro_estimado = preco_venda * (1.0 - imposto_pct) - custo_total

        linhas_modulos.append(
            {
                "Ambiente": ambiente,
                "Modulo": modulo,
                "Pecas": qtd_pecas_mod,
                "Area_MDF_m2": round(area_total_mod, 2),
                "Fita_m": round(metros_fita, 1),
                "Custo_MDF": round(custo_mdf_mod, 2),
                "Custo_Fita": round(custo_fita, 2),
                "Custo_Ferragens": round(custo_ferragens, 2),
                "Custo_Hora_Maq": round(custo_mao_obra, 2),
                "Custo_Total": round(custo_total, 2),
                "Preco_Venda": round(preco_venda, 2),
                "Lucro_Estimado": round(lucro_estimado, 2),
            }
        )

    df_modulos_out = pd.DataFrame(linhas_modulos)
    return df_chapas_out, df_modulos_out


def gerar_excel_resumo(df_modulos: pd.DataFrame, df_chapas: pd.DataFrame, df_pecas: pd.DataFrame) -> bytes:
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_modulos.to_excel(writer, sheet_name="Precificacao_Modulos", index=False)
        df_chapas.to_excel(writer, sheet_name="Resumo_Chapas_MDF", index=False)
        df_pecas.to_excel(writer, sheet_name="Lista_Pecas_SketchUp", index=False)
    return buf.getvalue()


def gerar_json_orcamento(df_modulos: pd.DataFrame, cliente_nome: str) -> bytes:
    """Exporta um .json compatível com o Gerador de Orçamentos (app.py)."""
    itens = []
    for _, r in df_modulos.iterrows():
        itens.append(
            {
                "Ambiente": str(r["Ambiente"]).upper(),
                "Descrição": str(r["Modulo"]),
                "Quantidade": 1,
                "Valor Unitário": round(float(r["Preco_Venda"]), 2),
                "Subtotal": round(float(r["Preco_Venda"]), 2),
            }
        )

    payload = {
        "cliente": {
            "nome": cliente_nome.strip(),
            "endereco": "",
            "telefone": "",
            "email": "",
        },
        "proposta": {
            "codigo": "",
            "data_proposta": date.today().strftime("%d/%m/%Y"),
            "prazo_producao_dias": 60,
            "valor_total": round(float(df_modulos["Preco_Venda"].sum()), 2),
        },
        "itens": itens,
        "condicoes_pagamento": [],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


# =============================================================================
# INTERFACE STREAMLIT
# =============================================================================
def run_precificador_app():
    st.set_page_config(
        page_title="Marcenaria & Design | Precificador de Módulos",
        page_icon="📐",
        layout="wide",
    )

    st.markdown(
        """
        <style>
        .stApp { background: #fbfaf8; }
        h1, h2, h3 { color: #211d18; }
        .stButton button[kind="primary"] { background: #9b7438; border-color: #9b7438; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.title("Marcenaria & Design | Precificador de Módulos")
    st.caption(
        "Importe o CSV gerado pelo plugin do SketchUp para calcular chapas inteiras de MDF (rateadas por projeto), "
        "fita de borda, ferragens, hora-máquina e preço final de venda."
    )

    # -------------------------------------------------------------------------
    # BARRA LATERAL: PARÂMETROS DA MARCENARIA E PLANILHA FIXA DE PREÇOS
    # -------------------------------------------------------------------------
    with st.sidebar:
        st.header("⚙️ Parâmetros da Oficina")

        st.subheader("1. Tabela de Preços de MDF")
        st.caption("Conectado automaticamente à sua planilha fixa no Google Sheets.")
        if st.button("🔄 Atualizar preços da planilha agora", use_container_width=True):
            carregar_tabela_google_sheets.clear()
            st.rerun()

        with st.expander("Opções avançadas da planilha (opcional)"):
            url_sheets = st.text_input(
                "Link da planilha do Google Sheets",
                value=st.session_state.get("pm_url_sheets", URL_PLANILHA_PADRAO),
                key="pm_url_sheets",
            )
            upload_tabela = st.file_uploader(
                "Ou substituir temporariamente por Excel (.xlsx) / CSV local",
                type=["xlsx", "csv"],
                key="pm_upload_tabela",
            )

        st.divider()
        st.subheader("2. Chapas e Fita de Borda")
        modo_calculo_mdf = st.radio(
            "Regra de custo do MDF",
            options=[
                "Chapas inteiras (rateio por projeto)",
                "Proporcional por m² (com perda)",
            ],
            index=0,
        )
        perda_mdf_pct = st.slider("Margem de perda / corte (%)", 0, 40, 15, 1)
        fator_fita = st.number_input("Fita de borda estimada (m por m² de MDF)", 0.0, 10.0, 3.5, 0.5)
        preco_metro_fita = st.number_input("Preço do metro da fita (R$/m)", 0.0, 50.0, 2.50, 0.10)
        ignorar_fita_fundo = st.checkbox("Ignorar fita em fundos (≤ 9 mm)", value=True)

        st.divider()
        st.subheader("3. Ferragens e Hora-Máquina")
        preco_dobradica = st.number_input("Dobradiça com amortecedor (R$/un)", 0.0, 200.0, 14.0, 1.0)
        preco_corredica = st.number_input("Corrediça telescópica/oculta (R$/par)", 0.0, 500.0, 45.0, 5.0)
        preco_puxador = st.number_input("Puxador padrão (R$/un)", 0.0, 500.0, 25.0, 5.0)
        custo_hora_maquina = st.number_input("Custo Hora-Máquina / Oficina (R$/h)", 0.0, 1000.0, 90.0, 5.0)

        st.divider()
        st.subheader("4. Margem e Impostos")
        metodo_margem = st.selectbox(
            "Método de formação de preço",
            options=["Margem sobre preço de venda", "Markup sobre custo"],
            index=0,
        )
        margem_lucro_pct = st.slider("Margem de lucro desejada (%)", 0, 150, 35, 1)
        imposto_taxas_pct = st.slider("Impostos / taxas de cartão (%)", 0, 40, 6, 1)

    # Carrega a tabela de preços de MDF (Upload local -> Google Sheets fixo -> Fallback)
    df_precos = pd.DataFrame(PRECOS_PADRAO_FALLBACK)
    df_precos["Area_Chapa_m2"] = (df_precos["Largura_mm"] / 1000.0) * (df_precos["Comprimento_mm"] / 1000.0)
    origem_tabela = "Tabela padrão interna (fallback)"
    erro_sheets = None

    if upload_tabela is not None:
        try:
            if upload_tabela.name.lower().endswith(".xlsx"):
                df_precos = padronizar_tabela_precos(pd.read_excel(upload_tabela))
            else:
                df_precos = padronizar_tabela_precos(pd.read_csv(upload_tabela))
            origem_tabela = f"Planilha local carregada: {upload_tabela.name} ({len(df_precos)} chapas)"
        except Exception as e:
            erro_sheets = f"Erro ao ler planilha local: {e}"
    else:
        url_ativa = (url_sheets or URL_PLANILHA_PADRAO).strip()
        try:
            df_precos = carregar_tabela_google_sheets(url_ativa)
            origem_tabela = f"Planilha Google conectada automaticamente ({len(df_precos)} chapas carregadas)"
        except Exception as e:
            erro_sheets = str(e)

    if erro_sheets:
        st.warning(f"⚠️ {erro_sheets}\n\nUsando tabela de referência interna temporariamente.")
    else:
        st.success(f"📋 **Base de preços de MDF ativa:** {origem_tabela}")

    # -------------------------------------------------------------------------
    # ETAPA 1: UPLOAD DO CSV DO SKETCHUP
    # -------------------------------------------------------------------------
    with st.container(border=True):
        st.subheader("📂 1. Subir lista de peças exportada do SketchUp (.csv)")
        arquivo_csv = st.file_uploader(
            "Selecione o arquivo CSV gerado pelo plugin Marcenaria & Design",
            type=["csv"],
            key="pm_upload_csv",
        )

    if arquivo_csv is None:
        st.caption("Suba um arquivo `.csv` exportado pelo SketchUp para iniciar a precificação.")
        return

    try:
        df_pecas = ler_csv_pecas(arquivo_csv)
    except Exception as e:
        st.error(f"Não foi possível ler o arquivo CSV: {e}")
        return

    with st.expander(f"🔎 Ver lista bruta de peças importadas ({len(df_pecas)} linhas | {int(df_pecas['Quantidade'].sum())} peças)"):
        st.dataframe(df_pecas, use_container_width=True, hide_index=True)

    # -------------------------------------------------------------------------
    # ETAPA 2: CONFERÊNCIA DE PREÇOS DAS CHAPAS ENCONTRADAS NO PROJETO
    # -------------------------------------------------------------------------
    st.header("2. Materiais e Espessuras encontrados no SketchUp")
    st.caption(
        "O app cruzou automaticamente cada Material + Espessura do SketchUp com a sua planilha de preços. "
        "Você pode ajustar qualquer preço de chapa diretamente na tabela abaixo."
    )

    pares_unicos = (
        df_pecas.groupby(["Material", "Espessura_mm"], as_index=False)["Area_Total_m2"]
        .sum()
        .rename(columns={"Area_Total_m2": "Area_Liquida_m2"})
    )

    linhas_cfg_mat = []
    for _, r in pares_unicos.iterrows():
        sug_nome, sug_preco, sug_area = sugerir_correspondencia_mdf(
            r["Material"], r["Espessura_mm"], df_precos
        )
        linhas_cfg_mat.append(
            {
                "Material": r["Material"],
                "Espessura_mm": float(r["Espessura_mm"]),
                "Area_Liquida_m2": round(float(r["Area_Liquida_m2"]), 2),
                "Correspondencia_Tabela": sug_nome,
                "Area_Chapa_m2": round(sug_area, 4),
                "Preco_Chapa": round(sug_preco, 2),
            }
        )

    df_mat_inicial = pd.DataFrame(linhas_cfg_mat)
    df_materiais_edit = st.data_editor(
        df_mat_inicial,
        use_container_width=True,
        hide_index=True,
        disabled=["Material", "Espessura_mm", "Area_Liquida_m2", "Correspondencia_Tabela"],
        column_config={
            "Espessura_mm": st.column_config.NumberColumn("Espessura (mm)", format="%.1f"),
            "Area_Liquida_m2": st.column_config.NumberColumn("Área Líquida (m²)", format="%.2f"),
            "Area_Chapa_m2": st.column_config.NumberColumn("Área da Chapa (m²)", format="%.4f"),
            "Preco_Chapa": st.column_config.NumberColumn("Preço da Chapa (R$)", format="R$ %.2f", min_value=0.0, step=10.0),
        },
        key=f"editor_mat_{arquivo_csv.name}",
    )

    # -------------------------------------------------------------------------
    # ETAPA 3: FERRAGENS E HORA-MÁQUINA POR MÓDULO
    # -------------------------------------------------------------------------
    st.header("3. Ferragens e Horas de Oficina por Módulo")
    st.caption("Informe o ambiente, as ferragens e as horas estimadas de oficina para cada módulo do projeto.")

    modulos_resumo = (
        df_pecas.groupby("Modulo", as_index=False)
        .agg(Pecas=("Quantidade", "sum"), Area_m2=("Area_Total_m2", "sum"))
    )

    linhas_cfg_mod = []
    for _, r in modulos_resumo.iterrows():
        horas_sug = max(1.0, round(float(r["Area_m2"]) * 0.35, 1))
        linhas_cfg_mod.append(
            {
                "Ambiente": "GERAL",
                "Modulo": r["Modulo"],
                "Pecas": int(r["Pecas"]),
                "Dobradicas": 0,
                "Corredicas_Pares": 0,
                "Puxadores": 0,
                "Outras_Ferragens_R$": 0.0,
                "Horas_Maquina": horas_sug,
            }
        )

    df_mod_inicial = pd.DataFrame(linhas_cfg_mod)
    df_modulos_edit = st.data_editor(
        df_mod_inicial,
        use_container_width=True,
        hide_index=True,
        disabled=["Modulo", "Pecas"],
        column_config={
            "Ambiente": st.column_config.TextColumn("Ambiente"),
            "Dobradicas": st.column_config.NumberColumn("Dobradiças (un)", min_value=0, step=1),
            "Corredicas_Pares": st.column_config.NumberColumn("Corrediças (pares)", min_value=0, step=1),
            "Puxadores": st.column_config.NumberColumn("Puxadores (un)", min_value=0, step=1),
            "Outras_Ferragens_R$": st.column_config.NumberColumn("Outras Ferragens (R$)", format="R$ %.2f", min_value=0.0, step=10.0),
            "Horas_Maquina": st.column_config.NumberColumn("Horas Oficina/Máq.", format="%.1f h", min_value=0.0, step=0.5),
        },
        key=f"editor_mod_{arquivo_csv.name}",
    )

    # -------------------------------------------------------------------------
    # ETAPA 4: RESULTADO DA PRECIFICAÇÃO
    # -------------------------------------------------------------------------
    params = {
        "modo_calculo_mdf": modo_calculo_mdf,
        "perda_mdf_pct": perda_mdf_pct,
        "fator_fita_m_por_m2": fator_fita,
        "preco_metro_fita": preco_metro_fita,
        "ignorar_fita_fundo": ignorar_fita_fundo,
        "preco_dobradica": preco_dobradica,
        "preco_corredica": preco_corredica,
        "preco_puxador": preco_puxador,
        "custo_hora_maquina": custo_hora_maquina,
        "metodo_margem": metodo_margem,
        "margem_lucro_pct": margem_lucro_pct,
        "imposto_taxas_pct": imposto_taxas_pct,
    }

    df_chapas_out, df_modulos_out = calcular_precificacao(
        df_pecas, df_materiais_edit, df_modulos_edit, params
    )

    st.header("4. Resultado da Precificação")

    total_chapas = int(df_chapas_out["Chapas_Inteiras"].sum())
    custo_total_proj = float(df_modulos_out["Custo_Total"].sum())
    venda_total_proj = float(df_modulos_out["Preco_Venda"].sum())
    lucro_total_proj = float(df_modulos_out["Lucro_Estimado"].sum())

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Chapas Inteiras (Total)", f"{total_chapas} un")
    k2.metric("Custo Total Estimado", format_brl(custo_total_proj))
    k3.metric("Preço Final de Venda", format_brl(venda_total_proj))
    k4.metric("Lucro Líquido Estimado", format_brl(lucro_total_proj))

    st.subheader("📦 Preço por Módulo")
    st.dataframe(
        df_modulos_out,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Area_MDF_m2": st.column_config.NumberColumn("MDF (m²)", format="%.2f"),
            "Fita_m": st.column_config.NumberColumn("Fita (m)", format="%.1f"),
            "Custo_MDF": st.column_config.NumberColumn("MDF (R$)", format="R$ %.2f"),
            "Custo_Fita": st.column_config.NumberColumn("Fita (R$)", format="R$ %.2f"),
            "Custo_Ferragens": st.column_config.NumberColumn("Ferragens (R$)", format="R$ %.2f"),
            "Custo_Hora_Maq": st.column_config.NumberColumn("Oficina (R$)", format="R$ %.2f"),
            "Custo_Total": st.column_config.NumberColumn("Custo Total", format="R$ %.2f"),
            "Preco_Venda": st.column_config.NumberColumn("Preço Venda", format="R$ %.2f"),
            "Lucro_Estimado": st.column_config.NumberColumn("Lucro Est.", format="R$ %.2f"),
        },
    )

    st.subheader("🪵 Resumo de Chapas a Comprar (Rateio do Projeto)")
    st.dataframe(
        df_chapas_out,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Espessura_mm": st.column_config.NumberColumn("Esp. (mm)", format="%.1f"),
            "Area_Liquida_m2": st.column_config.NumberColumn("Área Líq. (m²)", format="%.2f"),
            "Area_com_Perda_m2": st.column_config.NumberColumn("Área c/ Perda (m²)", format="%.2f"),
            "Chapas_Exatas": st.column_config.NumberColumn("Chapas Exatas", format="%.2f"),
            "Chapas_Inteiras": st.column_config.NumberColumn("Chapas Inteiras", format="%d"),
            "Preco_Chapa": st.column_config.NumberColumn("Preço/Chapa", format="R$ %.2f"),
            "Custo_Total_MDF": st.column_config.NumberColumn("Custo Total MDF", format="R$ %.2f"),
        },
    )

    # -------------------------------------------------------------------------
    # ETAPA 5: EXPORTAR PARA EXCEL OU DIRETO PARA O GERADOR DE ORÇAMENTOS (.JSON)
    # -------------------------------------------------------------------------
    st.divider()
    st.subheader("⬇️ Exportar Resultado")
    nome_cli_exp = st.text_input(
        "Nome do Cliente (opcional, para preencher o arquivo do orçamento)",
        value="",
        key="pm_nome_cli_exp",
    )

    col_exp1, col_exp2 = st.columns(2)
    excel_bytes = gerar_excel_resumo(df_modulos_out, df_chapas_out, df_pecas)
    json_bytes = gerar_json_orcamento(df_modulos_out, nome_cli_exp)

    with col_exp1:
        botao_baixar_sem_sair(
            "📊 Salvar Planilha Completa (.xlsx)",
            data_bytes=excel_bytes,
            file_name="Precificacao_Modulos.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            cor="#2f5d50",
        )
    with col_exp2:
        botao_baixar_sem_sair(
            "💾 Exportar para Gerador de Orçamentos (.json)",
            data_bytes=json_bytes,
            file_name="Save_Orcamento_Precificado.json",
            mime="application/json",
            cor="#9b7438",
        )


if __name__ == "__main__":
    run_precificador_app()
