"""Tests for the OneNoteHTMLParser."""

import pytest

from app.services.microsoft.html_parser import OneNoteHTMLParser
from app.schemas.onenote import ContentBlockType


@pytest.fixture
def parser() -> OneNoteHTMLParser:
    """Provide a OneNoteHTMLParser instance."""
    return OneNoteHTMLParser()


class TestOneNoteHTMLParserBasic:
    """Test basic HTML parsing into content blocks."""

    def test_parse_headings(self, parser: OneNoteHTMLParser):
        """Headings (h1-h6) are parsed into heading blocks."""
        html = """
        <html><body>
            <h1>Main Title</h1>
            <h2>Subtitle</h2>
            <h3>Section</h3>
        </body></html>
        """
        blocks = parser.parse(html)

        heading_blocks = [b for b in blocks if b.type == ContentBlockType.HEADING]
        assert len(heading_blocks) == 3
        assert heading_blocks[0].content == "Main Title"
        assert heading_blocks[0].metadata["level"] == 1
        assert heading_blocks[1].content == "Subtitle"
        assert heading_blocks[1].metadata["level"] == 2
        assert heading_blocks[2].content == "Section"
        assert heading_blocks[2].metadata["level"] == 3

    def test_parse_paragraphs(self, parser: OneNoteHTMLParser):
        """Paragraphs are parsed into text blocks."""
        html = """
        <html><body>
            <p>First paragraph of text.</p>
            <p>Second paragraph with more content.</p>
        </body></html>
        """
        blocks = parser.parse(html)

        text_blocks = [b for b in blocks if b.type == ContentBlockType.TEXT]
        assert len(text_blocks) == 2
        assert text_blocks[0].content == "First paragraph of text."
        assert text_blocks[1].content == "Second paragraph with more content."

    def test_parse_code_block_pre(self, parser: OneNoteHTMLParser):
        """Pre-formatted code blocks are parsed into code blocks."""
        html = """
        <html><body>
            <pre>def hello():
    print("world")</pre>
        </body></html>
        """
        blocks = parser.parse(html)

        code_blocks = [b for b in blocks if b.type == ContentBlockType.CODE]
        assert len(code_blocks) == 1
        assert "def hello():" in code_blocks[0].content
        assert 'print("world")' in code_blocks[0].content

    def test_parse_code_block_monospace_style(self, parser: OneNoteHTMLParser):
        """Paragraphs with monospace font-family are detected as code blocks."""
        html = """
        <html><body>
            <p style="font-family: Consolas, monospace;">const x = 42;</p>
        </body></html>
        """
        blocks = parser.parse(html)

        code_blocks = [b for b in blocks if b.type == ContentBlockType.CODE]
        assert len(code_blocks) == 1
        assert "const x = 42;" in code_blocks[0].content

    def test_parse_images(self, parser: OneNoteHTMLParser):
        """Image elements are parsed into image blocks."""
        html = """
        <html><body>
            <p><img src="https://example.com/image.png" alt="Architecture diagram" /></p>
        </body></html>
        """
        blocks = parser.parse(html)

        image_blocks = [b for b in blocks if b.type == ContentBlockType.IMAGE]
        assert len(image_blocks) == 1
        assert "Architecture diagram" in image_blocks[0].content
        assert image_blocks[0].metadata["src"] == "https://example.com/image.png"

    def test_parse_tables(self, parser: OneNoteHTMLParser):
        """Tables are parsed into table blocks with headers and rows."""
        html = """
        <html><body>
            <table>
                <tr><th>Name</th><th>Value</th></tr>
                <tr><td>CPU</td><td>4 cores</td></tr>
                <tr><td>RAM</td><td>16 GB</td></tr>
            </table>
        </body></html>
        """
        blocks = parser.parse(html)

        table_blocks = [b for b in blocks if b.type == ContentBlockType.TABLE]
        assert len(table_blocks) == 1
        metadata = table_blocks[0].metadata
        assert metadata["headers"] == ["Name", "Value"]
        assert len(metadata["rows"]) == 2
        assert metadata["rows"][0] == ["CPU", "4 cores"]
        assert metadata["rows"][1] == ["RAM", "16 GB"]

    def test_parse_lists(self, parser: OneNoteHTMLParser):
        """Ordered and unordered lists are parsed into list blocks."""
        html = """
        <html><body>
            <ul>
                <li>Item A</li>
                <li>Item B</li>
                <li>Item C</li>
            </ul>
            <ol>
                <li>First step</li>
                <li>Second step</li>
            </ol>
        </body></html>
        """
        blocks = parser.parse(html)

        list_blocks = [b for b in blocks if b.type == ContentBlockType.LIST]
        assert len(list_blocks) == 2

        # Unordered list
        ul_block = list_blocks[0]
        assert ul_block.metadata["ordered"] is False
        assert ul_block.metadata["item_count"] == 3
        assert "Item A" in ul_block.content

        # Ordered list
        ol_block = list_blocks[1]
        assert ol_block.metadata["ordered"] is True
        assert ol_block.metadata["item_count"] == 2

    def test_parse_blockquote(self, parser: OneNoteHTMLParser):
        """Blockquotes are parsed into quote blocks."""
        html = """
        <html><body>
            <blockquote>This is an important note about the architecture.</blockquote>
        </body></html>
        """
        blocks = parser.parse(html)

        quote_blocks = [b for b in blocks if b.type == ContentBlockType.QUOTE]
        assert len(quote_blocks) == 1
        assert "important note about the architecture" in quote_blocks[0].content


class TestOneNoteHTMLParserEmpty:
    """Test parsing empty or minimal HTML."""

    def test_empty_html_returns_empty_blocks(self, parser: OneNoteHTMLParser):
        """Empty HTML body returns an empty list of blocks."""
        html = "<html><body></body></html>"
        blocks = parser.parse(html)
        assert blocks == []

    def test_whitespace_only_html(self, parser: OneNoteHTMLParser):
        """HTML with only whitespace returns empty blocks."""
        html = "<html><body>   \n\n   </body></html>"
        blocks = parser.parse(html)
        assert blocks == []

    def test_empty_paragraphs_skipped(self, parser: OneNoteHTMLParser):
        """Empty paragraphs do not produce blocks."""
        html = """
        <html><body>
            <p></p>
            <p>   </p>
            <p>Real content here.</p>
        </body></html>
        """
        blocks = parser.parse(html)
        # Only the non-empty paragraph should produce a block
        text_blocks = [b for b in blocks if b.type == ContentBlockType.TEXT]
        assert len(text_blocks) == 1
        assert text_blocks[0].content == "Real content here."


class TestOneNoteHTMLParserImages:
    """Test image extraction functionality."""

    def test_extract_images(self, parser: OneNoteHTMLParser):
        """extract_images() returns ImageReference objects for all non-ink images."""
        html = """
        <html><body>
            <img src="https://graph.microsoft.com/v1.0/users/.../onenote/resources/img1" alt="Photo 1" />
            <img src="https://example.com/diagram.png" alt="Diagram" />
        </body></html>
        """
        images = parser.extract_images(html)
        assert len(images) == 2
        assert images[0].alt == "Photo 1"
        assert images[1].alt == "Diagram"

    def test_extract_images_skips_ink(self, parser: OneNoteHTMLParser):
        """extract_images() skips ink drawing elements."""
        html = """
        <html><body>
            <img src="https://example.com/photo.png" alt="Photo" />
            <img src="https://example.com/ink.png" class="ink" alt="Ink" />
        </body></html>
        """
        images = parser.extract_images(html)
        # Only the non-ink image should be returned
        assert len(images) == 1
        assert images[0].alt == "Photo"

    def test_extract_images_empty_src_skipped(self, parser: OneNoteHTMLParser):
        """Images with empty src are skipped."""
        html = """
        <html><body>
            <img src="" alt="No source" />
            <img src="https://example.com/real.png" alt="Real" />
        </body></html>
        """
        images = parser.extract_images(html)
        assert len(images) == 1
        assert images[0].alt == "Real"


class TestOneNoteHTMLParserCodeDetection:
    """Test code block detection via monospace font-family."""

    def test_consolas_detected_as_code(self, parser: OneNoteHTMLParser):
        """Consolas font in style attribute triggers code detection."""
        html = """
        <html><body>
            <p style="font-family: 'Consolas';">let x = 10;</p>
        </body></html>
        """
        blocks = parser.parse(html)
        code_blocks = [b for b in blocks if b.type == ContentBlockType.CODE]
        assert len(code_blocks) == 1

    def test_courier_new_detected_as_code(self, parser: OneNoteHTMLParser):
        """Courier New font triggers code detection."""
        html = """
        <html><body>
            <p style="font-family: Courier New, monospace;">SELECT * FROM users;</p>
        </body></html>
        """
        blocks = parser.parse(html)
        code_blocks = [b for b in blocks if b.type == ContentBlockType.CODE]
        assert len(code_blocks) == 1
        assert "SELECT * FROM users" in code_blocks[0].content

    def test_monospace_in_child_span_detected(self, parser: OneNoteHTMLParser):
        """Monospace font in child span triggers code detection."""
        html = """
        <html><body>
            <p><span style="font-family: Monaco;">npm install</span></p>
        </body></html>
        """
        blocks = parser.parse(html)
        code_blocks = [b for b in blocks if b.type == ContentBlockType.CODE]
        assert len(code_blocks) == 1

    def test_non_monospace_is_text(self, parser: OneNoteHTMLParser):
        """Non-monospace fonts produce text blocks, not code."""
        html = """
        <html><body>
            <p style="font-family: Arial, sans-serif;">Regular text content.</p>
        </body></html>
        """
        blocks = parser.parse(html)
        code_blocks = [b for b in blocks if b.type == ContentBlockType.CODE]
        text_blocks = [b for b in blocks if b.type == ContentBlockType.TEXT]
        assert len(code_blocks) == 0
        assert len(text_blocks) == 1


class TestOneNoteHTMLParserDivContainers:
    """Test that OneNote div containers are recursed into."""

    def test_div_with_nested_elements(self, parser: OneNoteHTMLParser):
        """Div containers with nested elements produce blocks from children."""
        html = """
        <html><body>
            <div data-id="section-1">
                <h2>Section Title</h2>
                <p>Section content here.</p>
            </div>
        </body></html>
        """
        blocks = parser.parse(html)

        assert len(blocks) >= 2
        heading_blocks = [b for b in blocks if b.type == ContentBlockType.HEADING]
        text_blocks = [b for b in blocks if b.type == ContentBlockType.TEXT]
        assert len(heading_blocks) == 1
        assert heading_blocks[0].content == "Section Title"
        assert len(text_blocks) == 1


class TestOneNoteHTMLParserHeadingDetection:
    """Test heading detection from styled paragraphs."""

    def test_large_font_size_detected_as_heading(self, parser: OneNoteHTMLParser):
        """Paragraphs with large font-size are detected as headings."""
        html = """
        <html><body>
            <p style="font-size: 24pt;">Big Title</p>
        </body></html>
        """
        blocks = parser.parse(html)
        heading_blocks = [b for b in blocks if b.type == ContentBlockType.HEADING]
        assert len(heading_blocks) == 1
        assert heading_blocks[0].metadata["level"] == 1

    def test_bold_short_text_detected_as_heading(self, parser: OneNoteHTMLParser):
        """Short bold paragraphs are detected as headings."""
        html = """
        <html><body>
            <p style="font-weight: bold;">Short Bold Title</p>
        </body></html>
        """
        blocks = parser.parse(html)
        heading_blocks = [b for b in blocks if b.type == ContentBlockType.HEADING]
        assert len(heading_blocks) == 1


class TestOneNoteHTMLParserIndexing:
    """Test that block indices are assigned correctly."""

    def test_blocks_have_sequential_indices(self, parser: OneNoteHTMLParser):
        """Blocks are assigned sequential zero-based indices."""
        html = """
        <html><body>
            <h1>Title</h1>
            <p>Paragraph 1.</p>
            <p>Paragraph 2.</p>
        </body></html>
        """
        blocks = parser.parse(html)
        indices = [b.index for b in blocks]
        assert indices == list(range(len(blocks)))
