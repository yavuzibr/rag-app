import re
from dataclasses import dataclass
from functools import lru_cache

import frontmatter
from transformers import AutoTokenizer

from config import (DOCS_DIR, ROOT_DIR, EMBEDDING_MODELS, ACTIVE_EMBEDDING,
                    CHUNK_MAX_TOKENS, CHUNK_OVERLAP_TOKENS)


@lru_cache(maxsize=1)
def get_tokenizer():
    # Embedding modelinin KENDİ tokenizer'ı: limit bu modele göre ölçülmeli
    return AutoTokenizer.from_pretrained(EMBEDDING_MODELS[ACTIVE_EMBEDDING])


def count_tokens(text: str) -> int:
    return len(get_tokenizer().encode(text, add_special_tokens=False))


def split_paragraphs(body: str) -> list[str]:
    """Boş satırlardan böler, ama kod bloklarının içindeki boş satırları yok sayar."""
    paragraphs, buffer, in_code_block = [], [], False
    for line in body.splitlines():
        if line.strip().startswith("```"):
            in_code_block = not in_code_block
        if not line.strip() and not in_code_block:
            if buffer:
                paragraphs.append("\n".join(buffer))
                buffer = []
        else:
            buffer.append(line)
    if buffer:
        paragraphs.append("\n".join(buffer))
    return paragraphs


def split_long_section(body: str, max_tokens: int, overlap_tokens: int) -> list[str]:
    """Uzun bir bölümü paragraf sınırlarından parçalara böler.
    Her yeni parça, bir öncekinin son paragraf(lar)ıyla başlar (overlap).
    """
    paragraphs = split_paragraphs(body)
    pieces, current, current_len = [], [], 0

    for p in paragraphs:
        p_len = count_tokens(p)
        if current and current_len + p_len > max_tokens:
            pieces.append("\n\n".join(current))
            # Overlap: sığdığı kadar son paragrafı yeni parçaya taşı
            carry, carry_len = [], 0
            for prev in reversed(current):
                prev_len = count_tokens(prev)
                if carry_len + prev_len > overlap_tokens:
                    break
                carry.insert(0, prev)
                carry_len += prev_len
            current, current_len = carry, carry_len
        current.append(p)
        current_len += p_len

    if current:
        pieces.append("\n\n".join(current))
    return pieces


@dataclass
class Chunk:
    chunk_id: str
    text: str
    metadata: dict


HEADING = re.compile(r"^(#{1,3})\s+(.*)")


def split_by_headings(content: str) -> list[tuple[str, str]]:
    """Markdown metnini başlıklardan böler.
    Döner: [(bölüm_yolu, bölüm_metni), ...]  örn. ("API Rate Limits > Response headers", "...")
    """
    sections = []
    titles = {1: None, 2: None, 3: None}   # o anki H1, H2, H3 başlıkları
    buffer = []
    in_code_block = False

    def flush():
        body = "\n".join(buffer).strip()
        if body:
            path = " > ".join(t for t in titles.values() if t)
            sections.append((path, body))
        buffer.clear()

    for line in content.splitlines():
        # Kod bloğunun içindeki "# yorum" satırları başlık sanılmasın
        if line.strip().startswith("```"):
            in_code_block = not in_code_block

        match = None if in_code_block else HEADING.match(line)
        if match:
            flush()                              # önceki bölümü kaydet
            level = len(match.group(1))
            titles[level] = match.group(2).strip()
            for deeper in range(level + 1, 4):   # alt başlıkları sıfırla
                titles[deeper] = None
        else:
            buffer.append(line)

    flush()                                      # son bölümü kaydet
    return sections


def chunk_markdown_file(path) -> list[Chunk]:
    post = frontmatter.load(path)
    meta = post.metadata
    rel_path = path.relative_to(ROOT_DIR).as_posix()
    doc_id = meta.get("doc_id", path.stem)

    chunks = []
    for section, body in split_by_headings(post.content):
        header = f"[{section}]\n"
        # Başlık da token harcar, bütçeden düşülür
        body_budget = CHUNK_MAX_TOKENS - count_tokens(header)

        for piece in split_long_section(body, body_budget, CHUNK_OVERLAP_TOKENS):
            text = header + piece   # Contextual chunk header
            chunks.append(Chunk(
                chunk_id=f"{doc_id}#{len(chunks):03d}",
                text=text,
                metadata={
                    "doc_id": doc_id,
                    "source_file": rel_path,
                    "section": section,
                    "format": "md",
                    "status": str(meta.get("status", "current")),
                    "last_updated": str(meta.get("last_updated", "")),
                    "n_tokens": count_tokens(text),
                },
            ))
    return chunks


if __name__ == "__main__":
    all_chunks = []
    for path in sorted(DOCS_DIR.rglob("*.md")):
        chunks = chunk_markdown_file(path)
        all_chunks.extend(chunks)
        print(f"{path.name}: {len(chunks)} chunk")

    sizes = [c.metadata["n_tokens"] for c in all_chunks]
    print(f"\nToplam: {len(all_chunks)} chunk")
    print(f"Token -> min: {min(sizes)}, ortalama: {sum(sizes) // len(sizes)}, max: {max(sizes)}")
    print(f"Limit ({CHUNK_MAX_TOKENS}) aşan chunk: {sum(s > CHUNK_MAX_TOKENS for s in sizes)}")

    # Demo: bölme mantığını görmek için küçük bir limitle dene
    print("\n--- Demo: 'Signature verification' bölümü 60 token limitle ---")
    section, body = [s for s in split_by_headings(
        frontmatter.load(DOCS_DIR / "product/webhooks.md").content)
        if s[0].endswith("Signature verification")][0]
    for k, piece in enumerate(split_long_section(body, max_tokens=60, overlap_tokens=30), 1):
        print(f"\n[Parça {k} | {count_tokens(piece)} token]\n{piece}")