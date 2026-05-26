import json
import os
import logging
from collections import Counter
from src.crawlers.kcc_crawler import KccCrawler
from src.crawlers.nsp_crawler import NspCrawler
from src.crawlers.mbc_crawler import MbcCrawler
from src.crawlers.nodong_crawler import NodongCrawler
from src.crawlers.related_news_crawler import RelatedNewsCrawler
from src.utils.logger import get_logger
from src.utils.progress import ProgressBar

logger = get_logger("Main")
OUTPUT_PATH = "sampledata/crawled_data.json"
CRAWL_LIMIT = 1000

def run_all_crawlers(show_progress=True):
    crawlers = [
        KccCrawler(),
        NspCrawler(),
        MbcCrawler(),
        NodongCrawler(),
        RelatedNewsCrawler()
    ]
    
    all_results = []
    progress = ProgressBar() if show_progress else None
    
    for index, crawler in enumerate(crawlers, start=1):
        try:
            if show_progress:
                crawler.logger.setLevel(logging.WARNING)
                progress.update(
                    crawler.source_name,
                    0,
                    CRAWL_LIMIT,
                    f"source {index}/{len(crawlers)}",
                )
            else:
                logger.info(f"--- Starting {crawler.__class__.__name__} ---")

            def on_progress(current, total, status=""):
                if progress:
                    progress.update(
                        crawler.source_name,
                        current,
                        total,
                        f"source {index}/{len(crawlers)} {status}".strip(),
                    )

            results = crawler.crawl(limit=CRAWL_LIMIT, progress_callback=on_progress)
            all_results.extend(results)
            if progress:
                progress.finish(
                    crawler.source_name,
                    len(results),
                    max(CRAWL_LIMIT, len(results)),
                    f"done, collected {len(results)}",
                )
            else:
                logger.info(f"Collected {len(results)} items from {crawler.source_name}")
        except Exception as e:
            if progress:
                progress.finish(crawler.source_name, 0, CRAWL_LIMIT, "failed")
            logger.error(f"Critical error in {crawler.__class__.__name__}: {e}")
            
    return all_results

def load_existing_results(filename=OUTPUT_PATH):
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError as e:
        logger.warning(f"Could not parse existing result file: {e}")
        return []

def make_dedupe_keys(item):
    keys = []

    detail_url = item.get("detail_url")
    if detail_url:
        keys.append(f"url:{detail_url.strip()}")

    doc_id = item.get("doc_id")
    if doc_id:
        keys.append(f"doc:{doc_id.strip()}")

    title = item.get("title") or ""
    date = item.get("date") or ""
    source = item.get("source") or ""
    if title:
        keys.append(f"title:{source}:{date}:{title.strip()}")

    return keys

def dedupe_results(results):
    deduped = []
    seen = set()

    for item in results:
        keys = make_dedupe_keys(item)
        if any(key in seen for key in keys):
            continue

        for key in keys:
            seen.add(key)
        deduped.append(item)

    return deduped

def save_results(results, filename=OUTPUT_PATH):
    os.makedirs(os.path.dirname(filename), exist_ok=True)

    existing_results = load_existing_results(filename)
    merged_results = dedupe_results(existing_results + results)
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(merged_results, f, ensure_ascii=False, indent=2)
    
    skipped_count = len(existing_results) + len(results) - len(merged_results)
    logger.info(f"Saved {len(merged_results)} unique results to {filename}")
    logger.info(f"Skipped {skipped_count} duplicate results")
    return merged_results

def summarize_results(results):
    dates = [item.get("date") for item in results if item.get("date")]
    source_counts = Counter(item.get("source") for item in results)

    print("\n--- CRAWL SUMMARY ---")
    print(f"Total unique results: {len(results)}")
    print(f"Date range: {min(dates) if dates else 'N/A'} ~ {max(dates) if dates else 'N/A'}")
    print(f"Dated: {len(dates)} / Undated: {len(results) - len(dates)}")
    print("Sources:")
    for source, count in source_counts.most_common():
        print(f"- {source}: {count}")

if __name__ == "__main__":
    logger.info("Starting Web Crawling Agent...")
    results = run_all_crawlers()
    
    # 결과 요약 출력
    logger.info(f"Total results collected: {len(results)}")
    
    # 파일 저장
    saved_results = save_results(results)
    summarize_results(saved_results)
