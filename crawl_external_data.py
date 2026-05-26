import json
import os
from collections import Counter

from src.crawlers.related_news_crawler import RelatedNewsCrawler
from src.utils.logger import get_logger
from src.utils.progress import ProgressBar


logger = get_logger("ExternalData")
OUTPUT_PATH = "external_data/related_news.json"
CRAWL_LIMIT = 1000


def load_existing_results(filename=OUTPUT_PATH):
    try:
        with open(filename, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError as e:
        logger.warning(f"Could not parse existing external data file: {e}")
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

        seen.update(keys)
        deduped.append(item)

    return deduped


def save_results(results, filename=OUTPUT_PATH):
    os.makedirs(os.path.dirname(filename), exist_ok=True)

    existing_results = load_existing_results(filename)
    merged_results = dedupe_results(existing_results + results)

    with open(filename, "w", encoding="utf-8") as f:
        json.dump(merged_results, f, ensure_ascii=False, indent=2)

    skipped_count = len(existing_results) + len(results) - len(merged_results)
    logger.info(f"Saved {len(merged_results)} unique external results to {filename}")
    logger.info(f"Skipped {skipped_count} duplicate external results")
    return merged_results


def summarize_results(results):
    dates = [item.get("date") for item in results if item.get("date")]
    publishers = Counter(item.get("company") or "Unknown" for item in results)
    queries = Counter(
        ref.get("query")
        for item in results
        for ref in item.get("references", [])
        if ref.get("query")
    )

    print("\n--- EXTERNAL DATA SUMMARY ---")
    print(f"Output file: {os.path.abspath(OUTPUT_PATH)}")
    print(f"Total unique external results: {len(results)}")
    print(f"Date range: {min(dates) if dates else 'N/A'} ~ {max(dates) if dates else 'N/A'}")
    print("Queries:")
    for query, count in queries.most_common():
        print(f"- {query}: {count}")
    print("Top publishers:")
    for publisher, count in publishers.most_common(10):
        print(f"- {publisher}: {count}")


def crawl_external_data(show_progress=True):
    crawler = RelatedNewsCrawler()
    progress = ProgressBar() if show_progress else None

    def on_progress(current, total, status=""):
        if progress:
            progress.update(crawler.source_name, current, total, status)

    if progress:
        progress.update(crawler.source_name, 0, CRAWL_LIMIT, "external data")

    results = crawler.crawl(limit=CRAWL_LIMIT, progress_callback=on_progress)

    if progress:
        progress.finish(crawler.source_name, len(results), max(CRAWL_LIMIT, len(results)), "done")

    return results


if __name__ == "__main__":
    logger.info("Starting external data crawl...")
    crawled_results = crawl_external_data()
    saved_results = save_results(crawled_results)
    summarize_results(saved_results)
