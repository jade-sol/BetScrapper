import sys
import asyncio
import pandas as pd
import concurrent.futures
from playwright.async_api import async_playwright

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

class ReclameAquiCollector:

    # ------------------------------------------------------------------
    # Utilitários
    # ------------------------------------------------------------------

    @staticmethod
    def _e_reclamacao_real(c: dict) -> bool:
        keys = set(c.keys())
        if "image" in keys or "highlightOrder" in keys:
            return False
        if "status" in keys and "description" in keys:
            return True
        return False

    @staticmethod
    def _extrair_complains(data) -> list:
        if isinstance(data, list):
            return data
        if not isinstance(data, dict):
            return []

        cr = data.get("complainResult", {})
        if isinstance(cr, dict):
            c = cr.get("complains", {})
            if isinstance(c, dict) and c.get("data"):
                return c["data"]
            if isinstance(c, list):
                return c

        d = data.get("data")
        if isinstance(d, list):
            return d
        if isinstance(d, dict):
            return d.get("complains") or d.get("data") or []

        c = data.get("complains", [])
        if isinstance(c, list):
            return c

        return []

    # ------------------------------------------------------------------
    # Coleta assíncrona
    # ------------------------------------------------------------------

    async def _coletar_async(self, empresa: str, limite: int) -> list:
        reclamacoes = []
        api_data = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationDetection", "--no-sandbox"]
            )
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                locale="pt-BR",
            )
            page = await context.new_page()

            async def capturar_api(response):
                url = response.url
                if (
                    ("reclameaqui" in url or "raichu" in url or "iosearch" in url)
                    and response.status == 200
                ):
                    try:
                        data = await response.json()
                        api_data.append(data)
                    except Exception:
                        pass

            page.on("response", capturar_api)

            await page.goto(
                f"https://www.reclameaqui.com.br/empresa/{empresa}/",
                wait_until="networkidle",
                timeout=30000
            )
            await asyncio.sleep(4)

            for scroll in [300, 600, 900]:
                await page.evaluate(f"window.scrollTo(0, {scroll})")
                await asyncio.sleep(1)

            await asyncio.sleep(2)
            await browser.close()

        for data in api_data:
            for c in self._extrair_complains(data):
                if not isinstance(c, dict):
                    continue
                if not self._e_reclamacao_real(c):
                    continue

                reclamacoes.append({
                    "plataforma": "ReclameAqui",
                    "id":         c.get("id"),
                    "titulo":     (c.get("title") or "").strip(),
                    "comentario": (c.get("description") or "").strip(),
                    "status":     c.get("status"),
                    "data":       c.get("created"),
                    "url":        "https://www.reclameaqui.com.br/reclamacao/" + c.get("url", ""),
                })

                if len(reclamacoes) >= limite:
                    return reclamacoes

        return reclamacoes

    # ------------------------------------------------------------------
    # Chamada principal
    # ------------------------------------------------------------------

    def collect_reclamacoes(self, empresa: str, limite: int = 8) -> pd.DataFrame:
        """
        Coleta reclamações de uma empresa no Reclame Aqui.

        Args:
            empresa: slug da empresa na URL, ex: 'betnacional'
            limite:  máximo de reclamações a coletar

        Returns:
            pd.DataFrame com as reclamações coletadas
        """
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(asyncio.run, self._coletar_async(empresa, limite))
            try:
                dados = future.result(timeout=60)
            except Exception as e:
                print(f"Erro ao coletar ReclameAqui: {e}")
                dados = []

        return pd.DataFrame(dados if dados else [])