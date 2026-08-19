import unicodedata
from typing import Any


def is_english_script(text: str) -> bool:
    """Accept Latin-script text and reject headlines containing other scripts."""
    letters = [character for character in text if character.isalpha()]
    if not letters:
        return True
    return all("LATIN" in unicodedata.name(character, "") for character in letters)


def filter_english_articles(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep English headlines; remove a non-English summary when no translator is available."""
    filtered: list[dict[str, Any]] = []
    for original in articles:
        if not is_english_script(original.get("title", "")):
            continue
        article = original.copy()
        if article.get("summary") and not is_english_script(article["summary"]):
            article["summary"] = ""
        filtered.append(article)
    return filtered

