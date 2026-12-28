"""
matcher.py - Lightweight local semantic job-description matcher.
Uses ONNX Runtime + HuggingFace tokenizers (all-MiniLM-L6-v2 quantized, ~23 MB!)
instead of PyTorch, so the entire app stays well under 1 GB and runs fast on CPU.

Falls back cleanly to TF-IDF + bigram cosine similarity if the ONNX model is
missing and the machine is offline.
"""

import math
import os
import re
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from core.extractor import TECH_SKILLS_LIST, extract_skills_from_text
from core.paths import find_model_dir, get_cache_models_dir

MODEL_FOLDER_NAME = "all-MiniLM-L6-v2-onnx"
HF_BASE_URL = "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main"
MODEL_FILES = {
    "model_quantized.onnx": f"{HF_BASE_URL}/onnx/model_quantized.onnx",
    "tokenizer.json": f"{HF_BASE_URL}/tokenizer.json",
}

_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "for", "of",
    "to", "in", "on", "at", "by", "with", "from", "as", "is", "are", "was",
    "were", "be", "been", "being", "have", "has", "had", "do", "does", "did",
    "will", "would", "shall", "should", "can", "could", "may", "might", "must",
    "we", "you", "your", "our", "they", "their", "this", "that", "these", "those",
    "who", "what", "when", "where", "why", "how", "all", "any", "both", "each",
    "few", "more", "most", "other", "some", "such", "no", "not", "only", "own",
    "same", "so", "than", "too", "very", "just", "about", "into", "over", "after",
    "before", "between", "under", "again", "further", "once", "here", "there",
    "work", "working", "role", "position", "team", "company", "candidate",
    "experience", "years", "year", "strong", "good", "great", "plus", "preferred",
    "required", "requirements", "responsibilities", "ability", "skills", "skill",
    "knowledge", "understanding", "familiarity", "etc", "job", "description",
    "looking", "seeking", "join", "help", "build", "using", "across", "within",
    "including", "related", "field", "degree", "minimum", "bonus", "opportunity",
    "day", "days", "week", "month", "well", "also", "like", "make", "new",
    "hands", "proven", "excellent", "passionate", "environment", "fast", "paced",
}

_ONNX_SESSION = None
_TOKENIZER = None
_LOAD_ERROR = ""


def get_semantic_engine_status() -> Dict[str, Any]:
    """Report whether the local ONNX semantic model is ready on disk."""
    model_dir = _locate_complete_model_dir()
    if model_dir:
        size_mb = sum(
            (model_dir / name).stat().st_size for name in MODEL_FILES if (model_dir / name).exists()
        ) / (1024 * 1024)
        return {
            "available": True,
            "model_dir": str(model_dir),
            "size_mb": round(size_mb, 1),
            "backend": "ONNX Runtime (all-MiniLM-L6-v2)",
        }
    return {
        "available": False,
        "model_dir": "",
        "size_mb": 0.0,
        "backend": "TF-IDF fallback (offline)",
    }


def _locate_complete_model_dir() -> Optional[Path]:
    d = find_model_dir(MODEL_FOLDER_NAME)
    if d and all((d / fname).exists() for fname in MODEL_FILES):
        return d
    return None


def download_model_if_missing(progress_callback=None) -> Optional[Path]:
    """Ensure ONNX MiniLM model exists locally (downloads ~24 MB once if missing)."""
    existing = _locate_complete_model_dir()
    if existing:
        return existing

    target_dir = get_cache_models_dir() / MODEL_FOLDER_NAME
    target_dir.mkdir(parents=True, exist_ok=True)
    for fname, url in MODEL_FILES.items():
        dest = target_dir / fname
        if dest.exists() and dest.stat().st_size > 1024:
            continue
        if progress_callback:
            progress_callback(f"Downloading {fname}...")
        tmp = dest.with_suffix(dest.suffix + ".part")
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(dest)
    return target_dir


def _load_onnx_model(allow_download: bool = False) -> Tuple[Any, Any]:
    global _ONNX_SESSION, _TOKENIZER, _LOAD_ERROR
    if _ONNX_SESSION is not None and _TOKENIZER is not None:
        return _ONNX_SESSION, _TOKENIZER

    model_dir = _locate_complete_model_dir()
    if model_dir is None and allow_download:
        try:
            model_dir = download_model_if_missing()
        except Exception as exc:
            _LOAD_ERROR = str(exc)
            return None, None
    if model_dir is None:
        _LOAD_ERROR = "Local ONNX semantic model not found."
        return None, None

    try:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        tok = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        if hasattr(tok, "enable_padding") and hasattr(tok, "enable_truncation"):
            # tokenizers 0.x API
            tok.enable_padding(pad_id=0, pad_token="[PAD]")
            tok.enable_truncation(max_length=256)
            compiled_tok = tok
        elif hasattr(tok, "compile"):
            # tokenizers 1.x API (already has padding/truncation baked into tokenizer.json;
            # bump truncation/padding to 256 if available)
            try:
                from tokenizers import Padding, Truncation
                tok.truncation = Truncation(max_length=256, strategy="longest_first", direction="right")
                tok.padding = Padding(direction="right", pad_id=0, pad_type_id=0, pad_token="[PAD]")
            except Exception:
                pass
            compiled_tok = tok.compile()
        else:
            compiled_tok = tok

        sess_opts = ort.SessionOptions()
        sess_opts.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2)))
        sess = ort.InferenceSession(
            str(model_dir / "model_quantized.onnx"),
            sess_options=sess_opts,
            providers=["CPUExecutionProvider"],
        )
        _ONNX_SESSION = sess
        _TOKENIZER = compiled_tok
        _LOAD_ERROR = ""
        return sess, compiled_tok
    except Exception as exc:
        _LOAD_ERROR = str(exc)
        return None, None


def _encode_onnx(texts: List[str], allow_download: bool = False) -> Optional[np.ndarray]:
    """Encode texts into L2-normalized MiniLM sentence embeddings."""
    sess, tok = _load_onnx_model(allow_download=allow_download)
    if sess is None or tok is None:
        return None
    encodings = tok.encode_batch(texts)
    input_ids = np.array([e.ids for e in encodings], dtype=np.int64)
    attention_mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)

    input_names = {inp.name for inp in sess.get_inputs()}
    feeds: Dict[str, np.ndarray] = {
        "input_ids": input_ids,
        "attention_mask": attention_mask,
    }
    if "token_type_ids" in input_names:
        feeds["token_type_ids"] = np.zeros_like(input_ids, dtype=np.int64)

    token_embeddings = sess.run(None, feeds)[0]  # (batch, seq, hidden)
    mask_expanded = np.expand_dims(attention_mask, axis=-1).astype(np.float32)
    summed = np.sum(token_embeddings * mask_expanded, axis=1)
    counts = np.clip(np.sum(mask_expanded, axis=1), a_min=1e-9, a_max=None)
    embeddings = summed / counts
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    return embeddings / np.clip(norms, a_min=1e-9, a_max=None)


def calculate_match_score(
    resume_text: str,
    job_desc: str,
    enable_semantic: bool = True,
    allow_download: bool = True,
) -> Dict[str, Any]:
    """
    Compare resume against a job description.
    Combines skill overlap, domain keyword coverage, and neural semantic similarity.
    """
    if not resume_text.strip() or not job_desc.strip():
        return {}

    jd_skills = extract_skills_from_text(job_desc, TECH_SKILLS_LIST)
    resume_skills = extract_skills_from_text(resume_text, TECH_SKILLS_LIST)

    resume_skill_set = set(resume_skills)
    matched_skills = [s for s in jd_skills if s in resume_skill_set]
    missing_skills = [s for s in jd_skills if s not in resume_skill_set]

    skill_score = (len(matched_skills) / len(jd_skills) * 100.0) if jd_skills else None

    # Domain keyword overlap (helps non-tech resumes too!)
    jd_keywords = _extract_important_keywords(job_desc, top_k=22)
    resume_low = resume_text.lower()
    matched_kw = [kw for kw in jd_keywords if re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", resume_low)]
    missing_kw = [kw for kw in jd_keywords if kw not in matched_kw]
    kw_score = (len(matched_kw) / len(jd_keywords) * 100.0) if jd_keywords else 50.0

    # Semantic similarity (ONNX MiniLM if enabled, else pure-Python TF-IDF cosine)
    semantic_backend = "TF-IDF Cosine"
    semantic_score = 0.0
    used_neural = False

    if enable_semantic:
        neural_sim = _neural_similarity(resume_text, job_desc, allow_download=allow_download)
        if neural_sim is not None:
            semantic_score = neural_sim
            semantic_backend = "all-MiniLM-L6-v2 (ONNX)"
            used_neural = True

    if not used_neural:
        semantic_score = _tfidf_cosine_score(resume_text, job_desc)
        semantic_backend = "TF-IDF Cosine (offline fallback)"

    # Weighted blend
    if skill_score is not None:
        final = skill_score * 0.45 + semantic_score * 0.40 + kw_score * 0.15
    else:
        final = semantic_score * 0.65 + kw_score * 0.35

    final_score = max(0, min(100, int(round(final))))

    return {
        "match_score": final_score,
        "skill_score": int(round(skill_score)) if skill_score is not None else None,
        "semantic_score": int(round(semantic_score)),
        "keyword_score": int(round(kw_score)),
        "semantic_backend": semantic_backend,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills[:20],
        "jd_skills": jd_skills,
        "resume_skills": resume_skills,
        "matched_keywords": matched_kw[:15],
        "missing_keywords": missing_kw[:12],
        "load_error": _LOAD_ERROR if (enable_semantic and not used_neural) else "",
    }


def _neural_similarity(resume_text: str, job_desc: str, allow_download: bool = False) -> Optional[float]:
    # Chunk resume & JD so long resumes don't lose info past 256 tokens
    res_chunks = _chunk_text(resume_text, max_words=170)[:6]
    jd_chunks = _chunk_text(job_desc, max_words=170)[:4]
    if not res_chunks or not jd_chunks:
        return None

    embs = _encode_onnx(res_chunks + jd_chunks, allow_download=allow_download)
    if embs is None:
        return None

    res_embs = embs[: len(res_chunks)]
    jd_embs = embs[len(res_chunks) :]

    # Document-level mean embedding cosine similarity
    res_mean = res_embs.mean(axis=0)
    res_mean /= max(1e-9, float(np.linalg.norm(res_mean)))
    jd_mean = jd_embs.mean(axis=0)
    jd_mean /= max(1e-9, float(np.linalg.norm(jd_mean)))
    doc_cos = float(np.dot(res_mean, jd_mean))

    # Best-chunk alignment (average of top matching resume chunk for each JD chunk)
    sim_matrix = jd_embs @ res_embs.T
    best_per_jd = float(np.mean(np.max(sim_matrix, axis=1)))
    raw_cos = 0.65 * doc_cos + 0.35 * best_per_jd

    # Map typical MiniLM resume↔JD cosine [0.18, 0.78] smoothly into [0, 100]
    normalized = (raw_cos - 0.18) / 0.60 * 100.0
    return max(0.0, min(100.0, normalized))


def _chunk_text(text: str, max_words: int = 170) -> List[str]:
    words = text.split()
    if not words:
        return []
    chunks = []
    step = max_words
    for i in range(0, len(words), step):
        chunk = " ".join(words[i : i + max_words]).strip()
        if chunk:
            chunks.append(chunk)
    return chunks


def _tokenize_simple(text: str) -> List[str]:
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9+#.\-]{1,}", text.lower())
    return [t for t in tokens if t not in _STOPWORDS and len(t) >= 2]


def _extract_important_keywords(text: str, top_k: int = 22) -> List[str]:
    tokens = _tokenize_simple(text)
    if not tokens:
        return []
    counts = Counter(tokens)
    return [w for w, _ in counts.most_common(top_k)]


def _tfidf_cosine_score(text1: str, text2: str) -> float:
    t1 = _tokenize_simple(text1)
    t2 = _tokenize_simple(text2)
    if not t1 or not t2:
        return 0.0
    # Include unigrams + bigrams for stronger offline match
    b1 = [f"{a}_{b}" for a, b in zip(t1, t1[1:])]
    b2 = [f"{a}_{b}" for a, b in zip(t2, t2[1:])]
    c1 = Counter(t1 + b1)
    c2 = Counter(t2 + b2)
    vocab = set(c1) | set(c2)
    v1: Dict[str, float] = {}
    v2: Dict[str, float] = {}
    for term in vocab:
        df = (1 if term in c1 else 0) + (1 if term in c2 else 0)
        idf = math.log((2 + 1) / (df + 1)) + 1.0
        v1[term] = (1 + math.log(c1[term])) * idf if c1[term] else 0.0
        v2[term] = (1 + math.log(c2[term])) * idf if c2[term] else 0.0
    dot = sum(v1[k] * v2[k] for k in vocab)
    n1 = math.sqrt(sum(x * x for x in v1.values()))
    n2 = math.sqrt(sum(x * x for x in v2.values()))
    if n1 == 0 or n2 == 0:
        return 0.0
    raw = dot / (n1 * n2)
    # Rescale typical TF-IDF resume/JD cosine [0.05, 0.55] -> [0, 100]
    return max(0.0, min(100.0, (raw - 0.04) / 0.48 * 100.0))
