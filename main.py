import pandas as pd
import streamlit as st
from tiktok import TikTokCollector
from youtube import YouTubeCollector
from pytrends.request import TrendReq
from reclameaqui import ReclameAquiCollector

Tiktok      = TikTokCollector()
Youtube     = YouTubeCollector()
ReclameAqui = ReclameAquiCollector()
# -------------------------------
# Google Trends
# -------------------------------
def coletar_google_trends(brand_list):
    pytrends = TrendReq(hl='pt-BR', tz=180)
    pytrends.build_payload(brand_list, cat=0, timeframe='today 12-m', geo='BR', gprop='')
    interest_over_time = pytrends.interest_over_time()
    related_queries = {brand: pytrends.related_queries()[brand] for brand in brand_list}
    return interest_over_time, related_queries
# -------------------------------
# Streamlit App
# -------------------------------
st.title("📊 Monitor de Dados Públicos")

st.sidebar.header("Configurações")
fonte = st.sidebar.selectbox("Selecione a fonte", ["TikTok", "YouTube", "ReclameAqui", "Google Trends"])
# -------------------------------
# TikTok
# -------------------------------
if fonte == "TikTok":
    query = st.text_input("Digite a tag", "tagX")

    col1, col2 = st.columns([1, 3])
    with col1:
        qnt_videos = st.number_input(
            "Vídeos",
            min_value=1,
            step=1,
            format="%d"
        )

    col1, col2 = st.columns([1, 3])
    with col1:
        baixar = st.checkbox("Baixar")

    if st.button("Coletar Dados"):
        df = Tiktok.collect_tiktok_videos(query, qnt_videos, baixar)
        st.dataframe(df)
# -------------------------------
# Youtube
# -------------------------------
if fonte == "YouTube":
    query = st.text_input("Digite a tag", "tagX")
    col1, col2 = st.columns([1, 3])
    with col1:
        qnt_videos = st.number_input(
            "Vídeos",
            min_value=1,
            step=1,
            format="%d"
        )

    col1, col2 = st.columns([1, 3])
    with col1:
        baixar = st.checkbox("Baixar")

    if st.button("Coletar Dados"):
        df = Youtube.collect_youtube_videos(query, qnt_videos, baixar)
        st.dataframe(df)
# -------------------------------
# Reclame Aqui
# -------------------------------
elif fonte == "ReclameAqui":
    query      = st.text_input("Digite a marca", "empresaX")
    col1, col2 = st.columns([1, 3])
    with col1:
        requisicoes = st.number_input(
            "Requisições",
            min_value=1,
            step=1,
            format="%d"
        )

    if st.button("Coletar Reclamações"):
        df = ReclameAqui.collect_reclamacoes(query, requisicoes)
        print(df.to_string)
        df["tom"] = "NONE"
        st.dataframe(df)
# -------------------------------
# Google Trends
# -------------------------------
elif fonte == "Google Trends":
    brands = st.text_input("Digite marcas separadas por vírgula", "empresaX,empresaY")
    if st.button("Analisar Trends"):
        brand_list = [b.strip() for b in brands.split(",")]
        interest, related = coletar_google_trends(brand_list)
        st.line_chart(interest[brand_list])

        st.write("🔍 Termos relacionados:")
        for brand in brand_list:
            st.subheader(brand)
            df_top = pd.DataFrame(related[brand]["top"])
            df_rising = pd.DataFrame(related[brand]["rising"])

            st.subheader("🔝 Termos mais buscados")
            st.dataframe(df_top)

            st.subheader("📈 Termos Crescentes")
            st.dataframe(df_rising)