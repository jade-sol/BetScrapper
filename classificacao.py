import re
import json
import spacy
from typing import List, Dict, Any, Tuple
from collections import Counter
from textblob import TextBlob

nlp = spacy.load("pt_core_news_sm")

# ==================== KEYWORDS E CONFIGURAÇÕES ====================
BETS_KEYWORDS = {
    'bônus': ['bônus', 'bonus', 'bónus', 'promoção', 'promocao', 'promo'],
    'saque': ['saque', 'withdrawal', 'retirada', 'sacar'],
    'odds': ['odd', 'odds', 'cotação', 'cota', 'cotas'],
    'apostas': ['aposta', 'apostas', 'bet', 'bets', 'wager', 'betnacional', 'betano', 'sportingbet', 'superbet', 'bet365', 'esporta da sorte', 'pixbet', 'estrelabet'],
    'jackpot': ['jackpot', 'prêmio', 'premio', 'ganha'],
    'free_to_play': ['f2p', 'free', 'grátis', 'gratuito', 'sem depósito', 'sem deposito'],
    'casino': ['casino', 'cassino', 'slot', 'roulette', 'roleta', 'blackjack', 'poker'],
    'sports': ['futebol', 'basquete', 'basketball', 'tennis', 'tênis', 'nfl', 'nba', 'premier league'],
    'estratégia': ['estratégia', 'estrategia', 'dica', 'dicas', 'técnica', 'tecnica', 'método', 'metodo', 'sistema'],
    'crash': ['crash', 'mine', 'mines', 'aviator', 'tigre', 'tiger'],
}

OTHER_THEMES = {
    'educação': ['aula', 'aprend', 'tutor', 'curso', 'educação', 'educacao', 'trein'],
    'entretenimento': ['entret', 'comédia', 'comedia', 'humor', 'divertid', 'piada', 'joke'],
    'tech': ['tech', 'código', 'codigo', 'programação', 'programacao', 'software', 'app', 'digital'],
    'saúde': ['saúde', 'saude', 'fitness', 'dieta', 'exercício', 'exercicio', 'médic', 'medic'],
    'finanças': ['finanças', 'financas', 'investimento', 'ação', 'acao', 'bolsa', 'cryp', 'bitcoin', 'ethereum'],
    'lifestyle': ['lifestyle', 'moda', 'beleza', 'viagem', 'turismo', 'receita', 'culinária', 'culinaria'],
}

URGENCY_KEYWORDS = {
    'agora': ['agora', 'já', 'ja', 'imediatamente', 'rápido', 'rapido', 'urgente', 'antes que'],
    'limitado': ['limitado', 'expira', 'até', 'ate', 'conta regressiva', 'viralizar', 'viral'],
    'números': ['apenas', 'só', 'somente', '24h', '48h', 'última', 'ultima']
}

HUMOR_KEYWORDS = {
    'sarcasmo': ['seria', 'claro', 'óbvio', 'obvio', 'na vdd', 'na verdade'],
    'gíria': ['kkk', 'haha', 'lol', 'kkkk', 'ué', 'ue', 'mano', 'cara', 'galera', 'galere'],
    'ironia': ['não acredito', 'impossível', 'impossivel', 'brincada', 'zuera', 'zuação'],
}

AUTHORITY_KEYWORDS = {
    'especialista': ['especialista', 'perito', 'doutor', 'dra', 'dr.', 'mestre', 'professor', 'professor'],
    'dados': ['dados', 'análise', 'analise', 'pesquisa', 'estudo', 'estatística', 'estatistica', 'relatório', 'relatorio'],
    'números': ['% ', 'milhões', 'milhoes', 'bilhões', 'bilhoes', '$', 'r$', '€', 'ganhou', 'faturou'],
    'mandatário': ['entendo', 'sabe', 'confirmo', 'garanto', 'afirmo', 'absolutamente']
}


# ==================== FUNÇÕES DE ANÁLISE ====================

def clean_text(text: str) -> str:
    """Limpa e normaliza o texto."""
    if not isinstance(text, str):
        return ""
    text = text.lower()
    text = re.sub(r'[^\w\s\à-ÿ]', ' ', text)  # Remove símbolos
    text = re.sub(r'\s+', ' ', text).strip()  # Remove espaços múltiplos
    return text


def extract_keywords(text: str, keywords_dict: Dict[str, List[str]]) -> Dict[str, List[str]]:
    """Extrai keywords encontradas no texto."""
    text_clean = clean_text(text)
    found = {}
    
    for category, keywords in keywords_dict.items():
        found[category] = []
        for keyword in keywords:
            pattern = r'\b' + re.escape(keyword) + r'\b'
            if re.search(pattern, text_clean):
                found[category].append(keyword)
    
    return {k: v for k, v in found.items() if v}


def classify_theme(title: str, description: str) -> Dict[str, Any]:
    """
    Classifica o tema do vídeo.
    
    Args:
        title: Título do vídeo
        description: Descrição do vídeo
        
    Returns:
        Dict com tema principal, subtema (para bets), confiança e palavras-chave encontradas
    """
    combined_text = f"{title} {description}"
    
    # Verificar se é sobre apostas/bets
    bets_keywords_found = extract_keywords(combined_text, BETS_KEYWORDS)
    
    if bets_keywords_found:
        # Determinar subtema de bets
        subtheme_scores = {}
        for category, keywords in bets_keywords_found.items():
            subtheme_scores[category] = len(keywords)
        
        primary_subtheme = max(subtheme_scores, key=subtheme_scores.get)
        confidence = min(0.95, 0.5 + (len(bets_keywords_found) * 0.1))
        
        return {
            'theme': 'apostas_bets',
            'subtheme': primary_subtheme,
            'confidence': round(confidence, 3),
            'keywords_found': bets_keywords_found,
            'keywords_count': sum(len(v) for v in bets_keywords_found.values())
        }
    
    # Verificar outros temas
    other_keywords_found = extract_keywords(combined_text, OTHER_THEMES)
    
    if other_keywords_found:
        theme_scores = {}
        for category, keywords in other_keywords_found.items():
            theme_scores[category] = len(keywords)
        
        primary_theme = max(theme_scores, key=theme_scores.get)
        confidence = min(0.90, 0.4 + (len(other_keywords_found) * 0.15))
        
        return {
            'theme': primary_theme,
            'subtheme': None,
            'confidence': round(confidence, 3),
            'keywords_found': other_keywords_found,
            'keywords_count': sum(len(v) for v in other_keywords_found.values())
        }
    
    # Tema desconhecido
    return {
        'theme': 'outro',
        'subtheme': None,
        'confidence': 0.0,
        'keywords_found': {},
        'keywords_count': 0
    }


def classify_tone(title: str, description: str) -> Dict[str, Any]:
    """
    Classifica o tom do vídeo em termos de urgência, humor e autoridade.
    
    Args:
        title: Título do vídeo
        description: Descrição do vídeo
        
    Returns:
        Dict com scores de urgência, humor, autoridade e análise de sentimento
    """
    combined_text = f"{title} {description}"
    
    # Extrair keywords de tom
    urgency_found = extract_keywords(combined_text, URGENCY_KEYWORDS)
    humor_found = extract_keywords(combined_text, HUMOR_KEYWORDS)
    authority_found = extract_keywords(combined_text, AUTHORITY_KEYWORDS)
    
    # Calcular scores
    urgency_score = round(min(1.0, sum(len(v) for v in urgency_found.values()) * 0.15), 3)
    humor_score = round(min(1.0, sum(len(v) for v in humor_found.values()) * 0.15), 3)
    authority_score = round(min(1.0, sum(len(v) for v in authority_found.values()) * 0.15), 3)
    
    # Análise de sentimento com TextBlob
    blob = TextBlob(combined_text)
    polarity = blob.sentiment.polarity  # -1 a 1
    subjectivity = blob.sentiment.subjectivity  # 0 a 1
    sentiment_data = {
        'polarity': round(polarity, 3),  # Positivo/Negativo
        'subjectivity': round(subjectivity, 3)  # Objetivo/Subjetivo
    }
    
    # Determinar tom predominante
    tone_scores = {
        'urgência': urgency_score,
        'humor': humor_score,
        'autoridade': authority_score
    }
    
    dominant_tone = max(tone_scores, key=tone_scores.get)
    
    result = {
        'urgency': urgency_score,
        'humor': humor_score,
        'authority': authority_score,
        'dominant_tone': dominant_tone if tone_scores[dominant_tone] > 0.1 else 'neutro',
        'urgency_keywords': urgency_found,
        'humor_keywords': humor_found,
        'authority_keywords': authority_found,
        'sentiment': sentiment_data
    }
    
    return result


def classify_video(video_data: Dict[str, str]) -> Dict[str, Any]:
    """
    Classifica um vídeo completo em tema e tom.
    
    Args:
        video_data: Dicionário contendo pelo menos 'title' e 'description'
        
    Returns:
        Dict com classificação completa
    """
    title = video_data.get('title', '')
    description = video_data.get('description', '')
    
    if not isinstance(title, str):
        title = str(title)
    if not isinstance(description, str):
        description = str(description)
    
    theme_classification = classify_theme(title, description)
    tone_classification = classify_tone(title, description)
    
    return {
        'original_data': {
            'title': title,
            'description': description
        },
        'theme': theme_classification,
        'tone': tone_classification,
        'overall_confidence': round(
            (theme_classification['confidence'] + tone_classification['authority']) / 2, 
            3
        )
    }


def classify_videos(videos: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """
    Classifica uma lista de vídeos.
    
    Args:
        videos: Lista de dicionários contendo 'title' e 'description'
        
    Returns:
        Lista de classificações dos vídeos
    """
    if not isinstance(videos, list):
        raise ValueError("Parâmetro 'videos' deve ser uma lista")
    
    if len(videos) == 0:
        return []
    
    # Validar primeiro item
    first_video = videos[0]
    if not isinstance(first_video, dict):
        raise ValueError("Cada vídeo deve ser um dicionário")
    
    if 'title' not in first_video or 'description' not in first_video:
        raise ValueError("Cada vídeo deve conter campos 'title' e 'description'")
    
    classified_videos = []
    for idx, video in enumerate(videos):
        try:
            classified = classify_video(video)
            classified['index'] = idx
            classified_videos.append(classified)
        except Exception as e:
            classified_videos.append({
                'index': idx,
                'error': str(e),
                'original_data': video
            })
    
    return classified_videos


def get_classification_summary(classified_videos: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Gera um resumo das classificações.
    
    Args:
        classified_videos: Lista de vídeos classificados
        
    Returns:
        Resumo estatístico das classificações
    """
    themes = []
    tones_urgency = []
    tones_humor = []
    tones_authority = []
    
    for video in classified_videos:
        if 'theme' in video:
            themes.append(video['theme']['theme'])
            tones_urgency.append(video['tone']['urgency'])
            tones_humor.append(video['tone']['humor'])
            tones_authority.append(video['tone']['authority'])
    
    if not themes:
        return {'error': 'Nenhum vídeo foi classificado com sucesso'}
    
    return {
        'total_videos': len(classified_videos),
        'successful_classifications': len(themes),
        'theme_distribution': dict(Counter(themes)),
        'average_urgency': round(sum(tones_urgency) / len(tones_urgency), 3),
        'average_humor': round(sum(tones_humor) / len(tones_humor), 3),
        'average_authority': round(sum(tones_authority) / len(tones_authority), 3),
        'bets_videos_count': sum(1 for t in themes if t == 'apostas_bets'),
        'bets_percentage': round(
            (sum(1 for t in themes if t == 'apostas_bets') / len(themes) * 100), 2
        ) if themes else 0
    }


def export_to_json(classified_videos: List[Dict[str, Any]], filepath: str = None) -> str:
    """
    Exporta classificações para JSON.
    
    Args:
        classified_videos: Lista de vídeos classificados
        filepath: Caminho para salvar (opcional)
        
    Returns:
        String JSON das classificações
    """
    json_str = json.dumps(classified_videos, ensure_ascii=False, indent=2)
    
    if filepath:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(json_str)
        print(f"Classificações exportadas para: {filepath}")
    
    return json_str


# ==================== EXEMPLO DE USO ====================

if __name__ == "__main__":
    # Exemplo de dados
    sample_videos = [
        {
            "title": "APROVEITA! Bônus de 100% Agora na Bet - Saque em 24h",
            "description": "Ganha bônus absurdo + free spins! Odds incríveis no futebol. Promoção limitada, corre!"
        },
        {
            "title": "Como Ganhar Dinheiro com Estratégia no Crash",
            "description": "Dica profissional de especialista. Análise de dados mostra 95% de sucesso em aviator"
        },
        {
            "title": "Curso Grátis de Python - Aula 5",
            "description": "Aprenda programação do zero. Tutorial completo com exercícios práticos"
        },
        {
            "title": "Kkkkk Receita Fácil - Bolo de Chocolate",
            "description": "Zuação mas é sério! Aprenda fazendo em casa. Cara, fica maravilhoso!"
        }
    ]
    
    # Classificar videos
    print("=" * 80)
    print("CLASSIFICAÇÃO DE VÍDEOS")
    print("=" * 80)
    
    classified = classify_videos(sample_videos)
    
    # Exibir resultados
    for video in classified:
        if 'error' not in video:
            print(f"\n📺 Vídeo: {video['original_data']['title'][:60]}...")
            print(f"   Tema: {video['theme']['theme']} (confiança: {video['theme']['confidence']})")
            
            if video['theme']['subtheme']:
                print(f"   Subtema: {video['theme']['subtheme']}")
            
            tone = video['tone']
            print(f"   Tom Dominante: {tone['dominant_tone']}")
            print(f"   - Urgência: {tone['urgency']}")
            print(f"   - Humor: {tone['humor']}")
            print(f"   - Autoridade: {tone['authority']}")
    
    # Resumo
    print("\n" + "=" * 80)
    print("RESUMO GERAL")
    print("=" * 80)
    summary = get_classification_summary(classified)
    for key, value in summary.items():
        print(f"{key}: {value}")
    
    # Exportar para JSON
    export_to_json(classified, "classificacoes_videos.json")
