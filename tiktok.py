import os
import json
import time
import pandas as pd
from pathlib import Path
from playwright.sync_api import sync_playwright
from classificacao import classify_video, export_to_json

try:
    import yt_dlp
    YT_DLP_DISPONIVEL = True
except ImportError:
    YT_DLP_DISPONIVEL = False

class TikTokCollector:
    def __init__(self, output_dir: str = "downloads"):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.output_dir = os.path.join(base_dir, output_dir)

    @staticmethod
    def _normalizar_contagem(text: str):
        if not text:
            return None
        t = text.strip().lower().replace('\xa0', '').replace(' ', '')
        multiplier = 1
        if t.endswith('k'):
            multiplier = 1_000
            t = t[:-1]
        elif t.endswith('m'):
            multiplier = 1_000_000
            t = t[:-1]
        t = t.replace('.', '').replace(',', '.')
        try:
            return int(float(t) * multiplier)
        except Exception:
            digits = ''.join(ch for ch in text if ch.isdigit())
            return int(digits) if digits else None

    @staticmethod
    def _find_item_module(obj):
        if isinstance(obj, dict):
            if 'ItemModule' in obj:
                return obj['ItemModule']
            for v in obj.values():
                res = TikTokCollector._find_item_module(v)
                if res:
                    return res
        elif isinstance(obj, list):
            for el in obj:
                res = TikTokCollector._find_item_module(el)
                if res:
                    return res
        return None

    def _collect_links(self, page, user: str, limite: int) -> list:
        for url in [
            f"https://www.tiktok.com/tag/{user}?lang=pt-BR",
            f"https://www.tiktok.com/@{user}?lang=pt-BR",
        ]:
            page.goto(url, wait_until="domcontentloaded")
            time.sleep(2)

            links = set()
            tentativas = 0

            while len(links) < limite and tentativas < 20:
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(2000)
                for a in page.query_selector_all("a[href*='/video/']"):
                    href = a.get_attribute("href") or ""
                    if "/video/" in href:
                        # garante que sempre tem o domínio completo
                        if href.startswith("/"):
                            href = "https://www.tiktok.com" + href
                        links.add(href.split("?")[0])
                tentativas += 1

            if links:
                return sorted(links)[:limite]

        return []

    def _scrape_video(self, page, url: str) -> dict:
        view_count = None

        def handle_response(response):
            nonlocal view_count
            if "api/item/detail" in response.url or "itemInfo" in response.url:
                try:
                    data = response.json()
                    item = data.get("itemInfo", {}).get("itemStruct", {})
                    stats = item.get("stats", {})
                    if stats.get("playCount"):
                        view_count = stats["playCount"]
                except Exception:
                    pass

        page.on("response", handle_response)
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)
        page.remove_listener("response", handle_response)

        description = None
        meta = page.query_selector("meta[property='og:description']")
        if meta:
            description = meta.get_attribute("content")

        like_count = None

        try:
            script = (
                page.query_selector("script#SIGI_STATE")
                or page.query_selector("script[type='application/json']")
            )
            if script:
                raw = script.inner_text()
                start = raw.find('{')
                if start != -1:
                    data = json.loads(raw[start:])
                    vid = url.rstrip('/').split('/')[-1]
                    item_module = self._find_item_module(data)
                    if item_module and vid in item_module:
                        stats = item_module[vid].get('stats') or {}
                        like_count = stats.get('diggCount') or stats.get('likeCount')
                        if not view_count:
                            view_count = stats.get('playCount')
        except Exception:
            pass

        if not view_count:
            try:
                els = page.query_selector_all("strong.efpxn6t2")
                numeros = []
                for el in els:
                    val = self._normalizar_contagem((el.inner_text() or "").strip())
                    if val is not None:
                        numeros.append(val)
                if len(numeros) >= 4:
                    like_count = like_count or numeros[0]
                    view_count = numeros[3]
                elif numeros:
                    view_count = numeros[-1]
            except Exception:
                pass

        if not view_count:
            for sel in ["strong[data-e2e='video-views']", "div[data-e2e='video-views']"]:
                try:
                    el = page.query_selector(sel)
                    if el:
                        view_count = self._normalizar_contagem(el.inner_text())
                        break
                except Exception:
                    pass

        if like_count is None:
            for sel in [
                "strong[data-e2e='like-count']",
                "span[data-e2e='like-count']",
                "div[data-e2e='like-count']",
            ]:
                try:
                    els = page.query_selector_all(sel)
                    for el in els:
                        val = self._normalizar_contagem((el.inner_text() or "").strip())
                        if val is not None:
                            like_count = val
                            break
                    if like_count is not None:
                        break
                except Exception:
                    continue

        return {
            "plataforma": "TikTok",
            "url":        url,
            "descrição":  description or "",
            "views":      view_count,
            "likes":      like_count,
        }

    def _download_video(self, url: str) -> dict:
        if not YT_DLP_DISPONIVEL:
            return {"success": False, "error": "yt-dlp não instalado", "file_path": None, "file_size_mb": None}

        try:
            Path(self.output_dir).mkdir(parents=True, exist_ok=True)
            video_id = url.rstrip('/').split('/')[-1]

            ydl_opts = {
                'format': 'best[ext=mp4]/best',
                'outtmpl': os.path.join(self.output_dir, f"{video_id}.mp4"),
                'quiet': False,
                'no_warnings': False,
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Referer': 'https://www.tiktok.com/',
                }
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.extract_info(url, download=True)
                real_path = os.path.join(self.output_dir, f"{video_id}.mp4")

            return {
                "success":      True,
                "file_path":    os.path.abspath(real_path),
                "file_size_mb": round(os.path.getsize(real_path) / (1024 * 1024), 2) if os.path.exists(real_path) else None,
                "error":        None,
            }
        except Exception as e:
            print(f"  [ERRO DOWNLOAD] {e}")
            return {"success": False, "file_path": None, "file_size_mb": None, "error": str(e)}

    def collect_tiktok_videos(
        self,
        user: str,
        limite: int = 10,
        baixar: bool = False,
    ) -> pd.DataFrame:
        resultados = []

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=False,
                args=["--disable-blink-features=AutomationDetection"]
            )
            page = browser.new_context().new_page()

            print(f"Coletando links para '{user}' (máx {limite})...")
            links = self._collect_links(page, user, limite)
            print(f"{len(links)} links encontrados.")

            for i, link in enumerate(links, 1):
                print(f"[{i}/{len(links)}] {link}")
                try:
                    dados = self._scrape_video(page, link)
                    print("DEBUG scrape:", dados)  # adicione temporariamente
                    # ── Classificação ──────────────────────────────────────
                    try:
                        classificacao = classify_video({
                            "title":       dados.get("titulo", dados.get("descrição", "")),
                            "description": dados.get("descrição", ""),
                        })
                        dados["tema"]             = classificacao["theme"]["theme"]
                        dados["subtema"]          = classificacao["theme"].get("subtheme")
                        dados["confianca_tema"]   = classificacao["theme"]["confidence"]
                        dados["tom_dominante"]    = classificacao["tone"]["dominant_tone"]
                        dados["score_urgencia"]   = classificacao["tone"]["urgency"]
                        dados["score_humor"]      = classificacao["tone"]["humor"]
                        dados["score_autoridade"] = classificacao["tone"]["authority"]
                    except Exception as e:
                        print(f"  Aviso: erro na classificação - {e}")
                        dados["tema"] = dados["subtema"] = dados["confianca_tema"] = None
                        dados["tom_dominante"] = dados["score_urgencia"] = None
                        dados["score_humor"] = dados["score_autoridade"] = None
                    # ───────────────────────────────────────────────────────

                    if baixar:
                        print("  → Baixando vídeo...")
                        download_info = self._download_video(link)
                        dados["download_path"]    = download_info.get("file_path")
                        dados["download_size_mb"] = download_info.get("file_size_mb")
                        dados["download_erro"]    = download_info.get("error")
                        status = "✓" if download_info["success"] else "✗"
                        print(f"  {status} {download_info.get('file_size_mb', '')} MB")

                    resultados.append(dados)
                    print(f"  ✓ views={dados['views']} likes={dados['likes']} tema={dados['tema']}")

                except Exception as e:
                    print(f"  Erro: {e}")

                time.sleep(1.5)

            browser.close()

        output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "classificações")
        os.makedirs(output_dir, exist_ok=True)
        df = pd.DataFrame(resultados if resultados else [])
        export_to_json(resultados, os.path.join(output_dir, "classificacoes_tiktok.json"))
        return df