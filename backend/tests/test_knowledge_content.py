import re
from pathlib import Path

from app.safety import CRISIS_CHAT_REPLY, CRISIS_CHAT_RESOURCES

KNOWLEDGE_DIR = Path(__file__).resolve().parents[1] / "knowledge"
ARTICLES = sorted(KNOWLEDGE_DIR.glob("[0-9][0-9]-*.md"))


def test_exactly_ten_articles() -> None:
    assert len(ARTICLES) == 10


def test_each_article_has_title_and_disclaimer() -> None:
    for article in ARTICLES:
        text = article.read_text(encoding="utf-8")
        lines = text.splitlines()
        assert lines[0].startswith("# "), article.name
        header = "\n".join(lines[:6])
        assert "自助参考" in header, article.name
        assert "12356" in header or "120" in header, article.name


def test_each_article_has_professional_help_section() -> None:
    keywords = ("专业帮助", "专业资源", "找真人", "危机", "立即危险")
    for article in ARTICLES:
        headings = [
            line for line in article.read_text(encoding="utf-8").splitlines()
            if line.startswith("## ")
        ]
        assert any(keyword in heading for heading in headings for keyword in keywords), article.name


def test_articles_do_not_include_dosage_numbers() -> None:
    pattern = re.compile(r"\d+\s*(?:mg|毫克)", re.IGNORECASE)
    for article in ARTICLES:
        assert not pattern.search(article.read_text(encoding="utf-8")), article.name


def test_attribution_discloses_no_professional_review() -> None:
    text = (KNOWLEDGE_DIR / "ATTRIBUTION.md").read_text(encoding="utf-8")
    assert "未经专业" in text


def test_chat_reply_phones_are_declared_as_resources() -> None:
    phones = {phone for _, phone in CRISIS_CHAT_RESOURCES}
    for phone in ("12356", "120", "110"):
        assert phone in CRISIS_CHAT_REPLY
        assert phone in phones
