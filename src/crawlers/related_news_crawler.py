from bs4 import BeautifulSoup
from datetime import datetime, timedelta, timezone
from src.crawlers.base_crawler import BaseCrawler
import math
import urllib.parse


class RelatedNewsCrawler(BaseCrawler):
    def __init__(self, queries=None):
        super().__init__(source_name="Related News")
        self.queries = queries or [
            "방송통신위원회",
            "방송 미디어 정책",
            "언론노조",
            "공영방송",
        ]
        self.rss_url = "https://news.google.com/rss/search"

    def crawl(self, limit=10, progress_callback=None):
        self.logger.info(f"Starting crawl for {self.source_name}")
        results = []
        seen = set()
        per_query_limit = max(1, limit // len(self.queries))
        date_windows = self._date_windows()
        per_window_limit = max(1, math.ceil(per_query_limit / len(date_windows)))

        for query in self.queries:
            query_count = 0
            for start_date, end_date in date_windows:
                if len(results) >= limit or query_count >= per_query_limit:
                    break

                window_count = 0
                params = {
                    "q": f"{query} after:{start_date} before:{end_date}",
                    "hl": "ko",
                    "gl": "KR",
                    "ceid": "KR:ko",
                }
                response = self.fetch_url(self.rss_url, params=params)
                if not response:
                    continue

                soup = BeautifulSoup(response.text, "xml")
                items = soup.select("item")

                for item in items:
                    if (
                        len(results) >= limit
                        or query_count >= per_query_limit
                        or window_count >= per_window_limit
                    ):
                        break

                    try:
                        title = self._text(item, "title")
                        raw_date = self._text(item, "pubDate")
                        detail_url = self._text(item, "link")
                        publisher = self._text(item, "source")
                        summary = self._text(item, "description")

                        if not title or not detail_url:
                            continue
                        if not self.is_recent_date(raw_date, allow_unknown=False):
                            continue
                        if detail_url in seen:
                            continue

                        seen.add(detail_url)
                        query_count += 1
                        window_count += 1
                        results.append(
                            self.make_unified_data(
                                title=title,
                                date=raw_date,
                                content=summary,
                                url=detail_url,
                                company=publisher,
                                summary=summary,
                                references=[
                                    {
                                        "query": query,
                                        "rss_url": self._build_query_url(params),
                                    }
                                ],
                            )
                        )
                        if progress_callback:
                            progress_callback(len(results), limit, query)
                        self.logger.info(f"Successfully crawled related news: {title}")
                    except Exception as e:
                        self.logger.error(f"Error processing related news item: {e}")
                        continue

        return results

    def _date_windows(self):
        today = datetime.now(timezone.utc).date()
        end_date = today + timedelta(days=1)
        oldest_date = today - timedelta(days=365)

        windows = []
        while end_date > oldest_date:
            start_date = max(oldest_date, end_date - timedelta(days=31))
            windows.append((start_date.isoformat(), end_date.isoformat()))
            end_date = start_date

        return windows

    def _text(self, item, selector):
        elem = item.select_one(selector)
        return elem.get_text(strip=True) if elem else None

    def _build_query_url(self, params):
        return f"{self.rss_url}?{urllib.parse.urlencode(params)}"
