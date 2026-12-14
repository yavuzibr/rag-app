import csv
import re
from dataclasses import dataclass
from functools import lru_cache

import frontmatter
from pypdf import PdfReader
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


# ---------- Metadata kataloğu ----------
MANIFEST_PATH = ROOT_DIR / "metadata" / "documents_manifest.csv"


@lru_cache(maxsize=1)
def load_manifest() -> dict[str, dict]:
    """file_path -> {doc_id, title, status, ...}"""
    if not MANIFEST_PATH.exists():
        return {}
    with MANIFEST_PATH.open(encoding="utf-8") as f:
        return {row["file_path"]: row for row in csv.DictReader(f)}


# ---------- Ortak chunk üretici ----------
def chunk_text(content: str, rel_path: str, fmt: str, doc_id: str,
               status: str, last_updated: str, id_prefix: str | None = None) -> list[Chunk]:
    """Markdown biçimindeki metni chunk'lara böler. Tüm formatlar buradan geçer."""
    id_prefix = id_prefix or doc_id
    chunks = []
    for section, body in split_by_headings(content):
        header = f"[{section}]\n"
        # Başlık da token harcar, bütçeden düşülür
        body_budget = CHUNK_MAX_TOKENS - count_tokens(header)

        for piece in split_long_section(body, body_budget, CHUNK_OVERLAP_TOKENS):
            text = header + piece   # Contextual chunk header
            chunks.append(Chunk(
                chunk_id=f"{id_prefix}#{len(chunks):03d}",
                text=text,
                metadata={
                    "doc_id": doc_id,
                    "source_file": rel_path,
                    "section": section,
                    "format": fmt,
                    "status": status,
                    "last_updated": last_updated,
                    "n_tokens": count_tokens(text),
                },
            ))
    return chunks


# ---------- Markdown ----------
def chunk_markdown_file(path) -> list[Chunk]:
    post = frontmatter.load(path)
    meta = post.metadata
    return chunk_text(
        content=post.content,
        rel_path=path.relative_to(ROOT_DIR).as_posix(),
        fmt="md",
        doc_id=meta.get("doc_id", path.stem),
        status=str(meta.get("status", "current")),
        last_updated=str(meta.get("last_updated", "")),
    )


# ---------- PDF ----------
FOOTER = re.compile(r"^Quillstack Inc\. — .+ — [A-Z0-9-]+( Page \d+)?$")
PAGE_NUMBER = re.compile(r"^Page \d+$")
META_LINE = re.compile(r"^doc_id: ")                       # metadata manifest'ten gelecek
BULLET = re.compile(r"^[\x7f\u2022\ue000-\uf8ff]\s*")     # PDF'in garip madde işaretleri
NUMBERED_HEADING = re.compile(r"^(\d+)\.\s+([A-Z].*)$")    # "2. Run logs"


def pdf_to_markdown(path, title: str) -> str:
    """PDF metnini temizler ve Markdown'a çevirir, böylece aynı chunker kullanılabilir."""
    raw = "\n".join(page.extract_text() for page in PdfReader(path).pages)
    lines = [f"# {title}"]
    for line in raw.splitlines():
        line = line.strip()
        if not line or FOOTER.match(line) or PAGE_NUMBER.match(line) or META_LINE.match(line):
            continue
        if line == title:                     # başlık zaten H1 olarak eklendi
            continue
        if NUMBERED_HEADING.match(line):
            lines += ["", f"## {line}"]       # numaralı başlık -> Markdown başlığı
        elif BULLET.match(line):
            lines.append(BULLET.sub("- ", line))
        else:
            lines.append(line)
    return "\n".join(lines)


def chunk_pdf_file(path) -> list[Chunk]:
    rel_path = path.relative_to(ROOT_DIR).as_posix()
    entry = load_manifest().get(rel_path)
    if entry is None:
        print(f"UYARI: {rel_path} manifest'te yok, varsayılan metadata kullanılıyor")
        entry = {"doc_id": path.stem, "title": path.stem, "status": "current",
                 "effective_or_updated": ""}
    return chunk_text(
        content=pdf_to_markdown(path, entry["title"]),
        rel_path=rel_path,
        fmt="pdf",
        doc_id=entry["doc_id"],
        status=entry["status"],
        last_updated=entry["effective_or_updated"],
        # Aynı dokümanın farklı sürümleri aynı doc_id'yi taşır (v1 ve v2 = POL-002).
        # Chunk ID'leri çakışmasın diye sürüm tarihi ID'ye eklenir: POL-002@2025-07-01#000
        id_prefix=f'{entry["doc_id"]}@{entry["effective_or_updated"]}',
    )


# ---------- Tek giriş noktası ----------
CHUNKERS = {".md": chunk_markdown_file, ".pdf": chunk_pdf_file}


def chunk_all_documents() -> list[Chunk]:
    chunks = []
    for path in sorted(DOCS_DIR.rglob("*")):
        chunker = CHUNKERS.get(path.suffix.lower())
        if chunker:
            chunks.extend(chunker(path))
    return chunks


if __name__ == "__main__":
    import sys
    from collections import Counter

    all_chunks = chunk_all_documents()
    per_file = Counter(c.metadata["source_file"] for c in all_chunks)
    for f, n in per_file.items():
        print(f"{n:3} chunk  {f}")

    sizes = [c.metadata["n_tokens"] for c in all_chunks]
    print(f"\nToplam: {len(all_chunks)} chunk | token min {min(sizes)}, ort {sum(sizes) // len(sizes)}, max {max(sizes)}")
    print(f"Limit ({CHUNK_MAX_TOKENS}) aşan chunk: {sum(s > CHUNK_MAX_TOKENS for s in sizes)}")
    print("Status dağılımı:", dict(Counter(c.metadata["status"] for c in all_chunks)))

    # İstersen bir PDF'in Markdown'a çevrilmiş halini gör: python src/chunking.py show
    if len(sys.argv) > 1 and sys.argv[1] == "show":
        pdf = DOCS_DIR / "policies" / "data_retention_policy_v2_2025.pdf"
        title = load_manifest()[pdf.relative_to(ROOT_DIR).as_posix()]["title"]
        print("\n" + pdf_to_markdown(pdf, title))