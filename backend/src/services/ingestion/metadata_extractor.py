"""
Academic PDF Metadata Extraction
Uses LLM (Groq) for accurate structured extraction from first-page text
Falls back to regex if LLM is unavailable
"""
import re
import json
from typing import Dict, List, Optional


class MetadataExtractor:

    def extract(self, text: str, filename: str) -> Dict:
        # Use first 3000 chars — title + authors always appear here
        first_page = text[:3000]

        # Skip license/permission block (common in ACL/NeurIPS papers)
        if any(w in first_page[:500].lower() for w in ['permission', 'attribution', 'copyright', 'license']):
            first_page = text[500:3500]

        result = self._extract_with_llm(first_page, filename)
        if result:
            return result

        return self._extract_with_regex(text, filename)

    # ── LLM EXTRACTION ───────────────────────────────────────────────────────

    def _extract_with_llm(self, text: str, filename: str) -> Optional[Dict]:
        try:
            try:
                from ..llm.client import chat
            except ImportError:
                from llm.client import chat

            # ✅ Shorter prompt = less tokens = no truncation
            prompt = f"""Extract metadata from this academic paper. Return ONLY valid JSON.

Text:
{text[:2000]}

JSON format:
{{"title":"full title","authors":["First Last","First Last"],"year":2023,"venue":"NeurIPS","abstract":"first 150 chars of abstract"}}

Rules:
- authors: real human names only (2-4 words each, e.g. "Jacob Devlin"), never institutions
- year: integer or null
- venue: NeurIPS/ICML/ICLR/CVPR/ACL/EMNLP/arXiv/AAAI or null
- Return ONLY the JSON object, nothing else"""

            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=600  # ✅ raised from 400
            )

            # ✅ Robust JSON extraction — handles markdown fences + trailing text
            clean = response.strip()
            clean = re.sub(r'^```json\s*|^```\s*', '', clean, flags=re.MULTILINE)
            clean = re.sub(r'```\s*$', '', clean, flags=re.MULTILINE)

            # Find the JSON object even if there's text around it
            json_match = re.search(r'\{.*\}', clean, re.DOTALL)
            if not json_match:
                raise ValueError("No JSON object found in response")

            data = json.loads(json_match.group())

            # ── Clean authors ──────────────────────────────────────────────
            authors = data.get("authors", [])
            if isinstance(authors, list):
                authors = [
                    a for a in authors
                    if isinstance(a, str)
                    and 2 <= len(a.split()) <= 4
                    and not self._is_institution(a)
                ]
            else:
                authors = []

            # ── Clean year ─────────────────────────────────────────────────
            year = data.get("year")
            try:
                year = int(year) if year else None
                if year and not (1990 <= year <= 2026):
                    year = None
            except (ValueError, TypeError):
                year = None

            # ── Clean title ────────────────────────────────────────────────
            title = str(data.get("title") or "").strip()
            # Reject titles that look like license text or are too short
            if (len(title) < 10
                    or any(w in title.lower() for w in ['permission', 'attribution', 'copyright'])
                    or title.lower().startswith('published as')):
                title = filename.replace('.pdf', '').replace('_', ' ').title()

            # ── Clean venue ────────────────────────────────────────────────
            venue = str(data.get("venue") or "").strip() or None
            if venue and len(venue) > 30:
                venue = None  # Too long = probably not a venue name

            return {
                "title":    title[:200],
                "authors":  authors[:12],
                "year":     year,
                "venue":    venue,
                "keywords": [],
                "abstract": str(data.get("abstract") or "").strip()[:600] or None,
            }

        except Exception as e:
            print(f"   ⚠️  LLM metadata failed: {str(e)[:80]}, using regex fallback")
            return None

    def _is_institution(self, name: str) -> bool:
        """Return True if this looks like an institution rather than a person name."""
        BAD_WORDS = {
            'university', 'department', 'institute', 'research', 'laboratory',
            'learning', 'language', 'neural', 'model', 'network', 'attention',
            'conference', 'proceedings', 'published', 'submitted', 'google',
            'microsoft', 'meta', 'openai', 'deepmind', 'figure', 'table',
            'foundation', 'tuned', 'chat', 'brain', 'lab', 'center', 'school',
            'college', 'faculty', 'division', 'group', 'team', 'corp', 'inc',
        }
        return any(w in name.lower() for w in BAD_WORDS)

    # ── REGEX FALLBACK ───────────────────────────────────────────────────────

    def _extract_with_regex(self, text: str, filename: str) -> Dict:
        lines = [l.strip() for l in text.split('\n') if l.strip() and len(l.strip()) > 3]
        return {
            "title":    self._regex_title(lines, filename),
            "authors":  self._regex_authors(text),
            "year":     self._extract_year(text),
            "venue":    self._extract_venue(text),
            "keywords": [],
            "abstract": self._extract_abstract(text),
        }

    def _regex_title(self, lines: List[str], filename: str) -> str:
        skip = ['page', '---', 'arxiv', 'preprint', 'submitted',
                'permission', 'attribution', 'copyright', 'published as',
                'journal', 'conference', 'proceedings']
        for line in lines[:30]:
            if len(line) < 10 or len(line) > 250:
                continue
            if any(w in line.lower() for w in skip):
                continue
            if '@' in line or 'http' in line.lower():
                continue
            alpha = sum(c.isalpha() or c.isspace() for c in line) / len(line)
            if alpha < 0.7:
                continue
            return ' '.join(line.split())[:200]
        return filename.replace('.pdf', '').replace('_', ' ').title()

    def _regex_authors(self, text: str) -> List[str]:
        abstract_match = re.search(
            r'\n\s*(abstract|introduction)\s*[\n:]', text[:5000], re.IGNORECASE
        )
        zone = text[:abstract_match.start()] if abstract_match else text[:1500]

        zone = re.sub(r'[*†‡§¶0-9]+', '', zone)
        zone = re.sub(r'\S+@\S+', '', zone)
        zone = re.sub(r'https?://\S+', '', zone)

        raw = re.split(r',|;|\band\b|\n', zone, flags=re.IGNORECASE)
        authors, seen = [], set()

        for candidate in raw:
            name = re.sub(r'^[\s,;.\-()]+|[\s,;.\-()]+$', '', candidate.strip())
            name = ' '.join(name.split())
            words = name.split()
            if not (2 <= len(words) <= 4):
                continue
            if not all(w.isupper() for w in words if w):
                continue
            if self._is_institution(name):
                continue
            if name not in seen:
                seen.add(name)
                authors.append(name)
            if len(authors) >= 12:
                break

        return authors

    def _extract_year(self, text: str) -> Optional[int]:
        years = re.findall(r'\b(199\d|200\d|201\d|202[0-6])\b', text[:6000])
        if years:
            from collections import Counter
            return int(Counter(years).most_common(1))
        return None

    def _extract_venue(self, text: str) -> Optional[str]:
        venues = {
            'neurips': 'NeurIPS', 'nips': 'NeurIPS',
            'icml': 'ICML', 'iclr': 'ICLR',
            'cvpr': 'CVPR', 'iccv': 'ICCV',
            'acl': 'ACL', 'emnlp': 'EMNLP',
            'arxiv': 'arXiv', 'aaai': 'AAAI',
        }
        text_lower = text[:6000].lower()
        for key, name in venues.items():
            if key in text_lower:
                return name
        return None

    def _extract_abstract(self, text: str) -> Optional[str]:
        match = re.search(
            r'abstract[\s\n:]+(.{100,1000}?)(?:\n\s*\n|introduction|keywords)',
            text[:10000], re.IGNORECASE | re.DOTALL
        )
        if match:
            return ' '.join(match.group(1).strip().split())[:600]
        return None
