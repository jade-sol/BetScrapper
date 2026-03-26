import os
import re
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

class YouTubeCollector:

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
    def _find_key(obj, key):
        if isinstance(obj, dict):
            if key in obj:
                return obj[key]
            for v in obj.values():
                res = YouTubeCollector._find_key(v, key)
                if res is not None:
                    return res
        elif isinstance(obj, list):
            for el in obj:
                res = YouTubeCollector._find_key(el, key)
                if res is not None:
                    return res
        return None

    def _collect_links(self, page, hashtag: str, limite: int) -> list:
        page.goto(
            f"https://www.youtube.com/hashtag/{hashtag}",
            wait_until="domcontentloaded"
        )
        page.wait_for_timeout(3000)

        links = set()
        tentativas = 0

        while len(links) < limite and tentativas < 20:
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(2000)

            for a in page.query_selector_all("a#video-title, a#thumbnail"):
                href = a.get_attribute("href") or ""
                if "/watch?v=" in href:
                    links.add("https://www.youtube.com" + href.split("&")[0])

            tentativas += 1

        return sorted(links)[:limite]

    def _scrape_video(self, page, url: str) -> dict:
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_timeout(2000)

        page.evaluate("window.scrollBy(0, 500)")
        page.wait_for_timeout(1500)

        description = None
        meta = page.query_selector("meta[property='og:description']")
        if meta:
            description = meta.get_attribute("content")

        title = None
        meta_title = page.query_selector("meta[property='og:title']")
        if meta_title:
            title = meta_title.get_attribute("content")

        view_count    = None
        like_count    = None
        comment_count = None

        try:
            content = page.content()
            match = re.search(r'var ytInitialData\s*=\s*(\{.*?\});</script>', content, re.DOTALL)
            if match:
                data = json.loads(match.group(1))
                view_raw = self._find_key(data, "viewCount")
                if isinstance(view_raw, dict):
                    view_text = view_raw.get("videoViewCountRenderer", {}).get("viewCount", {}).get("simpleText", "")
                else:
                    view_text = str(view_raw or "")
                view_count = self._normalizar_contagem(re.sub(r"[^\d,.]", "", view_text)) if view_text else None
        except Exception as e:
            print(f"  Erro ao parsear ytInitialData: {e}")

        if view_count is None:
            try:
                el = page.query_selector("span.view-count, .ytd-video-view-count-renderer")
                if el:
                    view_count = self._normalizar_contagem(re.sub(r"[^\d,.]", "", el.inner_text()))
            except Exception:
                pass

        try:
            page.wait_for_selector(
                "button.yt-spec-button-shape-next--segmented-start",
                timeout=5000
            )
            for btn in page.query_selector_all("button.yt-spec-button-shape-next--segmented-start"):
                aria = btn.get_attribute("aria-label") or ""
                if "com mais" in aria:
                    digits = re.sub(r"[^\d]", "", aria.split("com mais")[-1].split("pessoas")[0])
                    like_count = int(digits) if digits else None
                    break
                elif "with" in aria:
                    digits = re.sub(r"[^\d]", "", aria.split("with")[-1].split("other")[0])
                    like_count = int(digits) if digits else None
                    break
        except Exception:
            pass

        try:
            span = page.query_selector("yt-formatted-string.count-text span.style-scope")
            if span:
                digits = re.sub(r"[^\d]", "", (span.inner_text() or "").strip())
                comment_count = int(digits) if digits else None
        except Exception:
            pass

        return {
            "plataforma":  "YouTube",
            "url":         url,
            "titulo":      title or "",
            "descrição":   description or "",
            "views":       view_count,
            "likes":       like_count,
            "comentarios": comment_count,
        }

    def _download_video(self, url: str, output_dir: str) -> dict:
        if not YT_DLP_DISPONIVEL:
            return {"success": False, "error": "yt-dlp não instalado", "file_path": None, "file_size_mb": None}

        try:
            Path(output_dir).mkdir(parents=True, exist_ok=True)
            video_id = url.split("v=")[-1]

            ydl_opts = {
                'format': 'best[ext=mp4]/best',
                'outtmpl': os.path.join(output_dir, f"{video_id}.mp4"),
                'quiet': False,
                'no_warnings': False,
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.extract_info(url, download=True)
                real_path = os.path.join(output_dir, f"{video_id}.mp4")

            return {
                "success":      True,
                "file_path":    os.path.abspath(real_path),
                "file_size_mb": round(os.path.getsize(real_path) / (1024 * 1024), 2) if os.path.exists(real_path) else None,
                "error":        None,
            }
        except Exception as e:
            print(f"  [ERRO DOWNLOAD] {e}")
            return {"success": False, "file_path": None, "file_size_mb": None, "error": str(e)}

    def collect_youtube_videos(
        self,
        hashtag: str,
        limite: int = 10,
        baixar: bool = False,
    ) -> pd.DataFrame:
        limite = min(limite, 20)
        resultados = []

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=False,
                args=["--disable-blink-features=AutomationDetection"]
            )
            page = browser.new_context().new_page()

            print(f"Coletando links da hashtag: #{hashtag} (máx {limite})...")
            links = self._collect_links(page, hashtag, limite)
            print(f"{len(links)} vídeos encontrados.")

            for i, link in enumerate(links, 1):
                print(f"[{i}/{len(links)}] {link}")
                try:
                    dados = self._scrape_video(page, link)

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
                        download_info = self._download_video(link, self.output_dir)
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
        export_to_json(resultados, os.path.join(output_dir, "classificacoes_youtube.json"))
        return df