from app.rag.chunking import (
    chunk_paragraphs,
    make_chunk_id,
    normalize_text,
    parse_markdown,
    parse_plain_text,
    split_long_paragraph,
)


def test_markdown_uses_h1_title_and_h2_sections() -> None:
    raw = "# 睡眠与失眠\n\n## 常见表现\n\n翻来覆去睡不着。\n\n## 改善方法\n\n保持规律作息。"
    chunks = parse_markdown("guides/sleep.md", raw, max_chars=400)

    assert [chunk.section for chunk in chunks] == ["常见表现", "改善方法"]
    assert all(chunk.title == "睡眠与失眠" for chunk in chunks)
    assert [chunk.section_index for chunk in chunks] == [0, 1]
    assert chunks[0].text == "翻来覆去睡不着。"


def test_markdown_without_h2_uses_whole_body() -> None:
    raw = "# 焦虑\n\n先慢下来，再做下一步。"
    chunks = parse_markdown("anxiety.md", raw)

    assert len(chunks) == 1
    assert chunks[0].section == "焦虑"
    assert chunks[0].text == "先慢下来，再做下一步。"


def test_markdown_without_h1_uses_filename() -> None:
    raw = "## 第一节\n\n内容一\n\n## 第二节\n\n内容二"
    chunks = parse_markdown("notes/plain.md", raw)

    assert all(chunk.title == "plain" for chunk in chunks)
    assert [chunk.section for chunk in chunks] == ["第一节", "第二节"]


def test_duplicate_headings_get_unique_ids() -> None:
    raw = "# 文档\n\n## 常见问题\n\n答案一\n\n## 常见问题\n\n答案二"
    chunks = parse_markdown("faq.md", raw)

    assert len(chunks) == 2
    assert chunks[0].section == chunks[1].section == "常见问题"
    assert chunks[0].id != chunks[1].id


def test_long_section_is_split_without_losing_text() -> None:
    paragraph = "这是一句用来测试切块的内容。" * 60
    raw = f"# 长文\n\n## 长节\n\n{paragraph}"
    chunks = parse_markdown("long.md", raw, max_chars=100)

    assert len(chunks) > 1
    assert all(len(chunk.text) <= 100 for chunk in chunks)
    assert "".join(chunk.text for chunk in chunks) == paragraph


def test_long_paragraph_without_punctuation_is_hard_split() -> None:
    text = "无标点" * 100
    pieces = split_long_paragraph(text, max_chars=30)

    assert len(pieces) > 1
    assert all(len(piece) <= 30 for piece in pieces)
    assert "".join(pieces) == text


def test_empty_documents_return_no_chunks() -> None:
    assert parse_markdown("empty.md", "") == []
    assert parse_markdown("blank.md", "  \n\n  ") == []
    assert parse_markdown("title.md", "# 只有标题") == []
    assert parse_plain_text("empty.txt", "") == []


def test_code_fence_headings_are_not_sections() -> None:
    raw = "# 文档\n\n```markdown\n## 这是代码里的标题\n```\n\n## 真正的小节\n\n正文"
    chunks = parse_markdown("code.md", raw)

    # 代码块属于 H1 和第一个 H2 之间的引言，会被保留；
    # 但代码里的 "##" 不能变成独立小节。
    assert [chunk.section for chunk in chunks] == ["文档", "真正的小节"]
    assert "## 这是代码里的标题" in chunks[0].text


def test_embedding_text_contains_title_section_and_body() -> None:
    chunks = parse_markdown("a.md", "# 标题\n\n## 小节\n\n正文")
    embedding_text = chunks[0].embedding_text

    assert "标题" in embedding_text
    assert "小节" in embedding_text
    assert "正文" in embedding_text


def test_chunk_ids_are_stable() -> None:
    raw = "# 文档\n\n## 小节\n\n正文"
    first = parse_markdown("a.md", raw)
    second = parse_markdown("a.md", raw)

    assert [chunk.id for chunk in first] == [chunk.id for chunk in second]
    assert make_chunk_id("a.md", 0, 0) == first[0].id


def test_normalize_text_handles_crlf_and_bom() -> None:
    assert normalize_text("﻿# 标题\r\n\r\n正文\r\n") == "# 标题\n\n正文"


def test_chunk_index_increments_within_section() -> None:
    paragraph = "测试句子。" * 40
    raw = f"# 文档\n\n## 小节\n\n{paragraph}"
    chunks = parse_markdown("x.md", raw, max_chars=80)

    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))


def test_chunk_paragraphs_merges_small_paragraphs() -> None:
    text = "第一段。\n\n第二段。\n\n第三段。"
    chunks = chunk_paragraphs(text, max_chars=100)

    assert chunks == ["第一段。\n\n第二段。\n\n第三段。"]
