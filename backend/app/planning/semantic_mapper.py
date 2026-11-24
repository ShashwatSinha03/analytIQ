"""Semantic column mapping from natural language user terms to actual dataset columns."""

import re
from typing import Dict, List, Optional, Set
from app.schemas.planning import SemanticColumnMapping
from app.schemas.profiling import ColumnProfile

# Common domain synonyms for analytical terminology
COMMON_SYNONYMS: Dict[str, List[str]] = {
    "sales": ["revenue", "turnover", "gross_sales", "net_sales", "total_sales", "amount"],
    "revenue": ["sales", "turnover", "amount", "gross_income", "total_revenue"],
    "profit": ["net_profit", "gross_profit", "margin", "earnings", "net_income"],
    "cost": ["expense", "expenses", "spend", "spending", "total_cost", "cogs"],
    "spend": ["cost", "expense", "expenses", "spending", "budget"],
    "price": ["unit_price", "rate", "cost_per_unit", "amount"],
    "quantity": ["units", "qty", "volume", "count", "items"],
    "client": ["customer", "user"],
    "user": ["customer", "client"],
    "customer": ["client", "user"],
    "date": ["timestamp", "time", "day"],
    "month": ["date", "timestamp"],
    "year": ["date", "timestamp"],
    "country": ["region", "nation", "territory", "location"],
    "product": ["item", "product_name", "sku", "product_id"],
}


class SemanticMapper:
    """Resolves natural language entities and phrases to valid dataset columns."""

    def __init__(self, columns: List[ColumnProfile]):
        self.columns = columns
        self.col_names = [col.name for col in columns]
        self.col_map: Dict[str, ColumnProfile] = {col.name: col for col in columns}
        self.normalized_map: Dict[str, str] = {self._normalize(col.name): col.name for col in columns}

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize string to lowercase alphanumeric representation with underscores."""
        cleaned = re.sub(r"[^\w\s]", " ", text.lower())
        return re.sub(r"\s+", "_", cleaned).strip("_")

    def map_term(self, term: str) -> SemanticColumnMapping:
        """Map a single natural language user term to a dataset column.

        Returns:
            SemanticColumnMapping with confidence and ambiguity flags.
        """
        trimmed = term.strip()
        norm_term = self._normalize(trimmed)

        # 1. Exact match (case-insensitive or normalized)
        for col_name in self.col_names:
            if trimmed.lower() == col_name.lower():
                return SemanticColumnMapping(
                    user_term=trimmed,
                    mapped_column=col_name,
                    confidence=1.0,
                    reasoning=f"Exact match on dataset column '{col_name}'.",
                    is_ambiguous=False,
                    candidate_columns=[col_name],
                )

        if norm_term in self.normalized_map:
            col_name = self.normalized_map[norm_term]
            return SemanticColumnMapping(
                user_term=trimmed,
                mapped_column=col_name,
                confidence=1.0,
                reasoning=f"Exact normalized match on dataset column '{col_name}'.",
                is_ambiguous=False,
                candidate_columns=[col_name],
            )

        # 2. Singular/Plural stemming match (e.g. 'customers' -> 'customer')
        stemmed = norm_term.rstrip("s")
        if len(stemmed) >= 3 and stemmed in self.normalized_map:
            col_name = self.normalized_map[stemmed]
            return SemanticColumnMapping(
                user_term=trimmed,
                mapped_column=col_name,
                confidence=0.95,
                reasoning=f"Stemmed match on dataset column '{col_name}'.",
                is_ambiguous=False,
                candidate_columns=[col_name],
            )

        # 3. Known domain synonyms
        synonyms = COMMON_SYNONYMS.get(norm_term, [])
        matching_synonyms: List[str] = []
        for syn in synonyms:
            if syn in self.normalized_map:
                matching_synonyms.append(self.normalized_map[syn])
            else:
                for col_name, norm_col in self.normalized_map.items():
                    if syn in norm_col.split("_"):
                        matching_synonyms.append(norm_col)

        matching_synonyms = list(dict.fromkeys(matching_synonyms))
        if len(matching_synonyms) == 1:
            col = matching_synonyms[0]
            return SemanticColumnMapping(
                user_term=trimmed,
                mapped_column=col,
                confidence=0.85,
                reasoning=f"Mapped '{trimmed}' via domain synonym to column '{col}'.",
                is_ambiguous=False,
                candidate_columns=[col],
            )
        elif len(matching_synonyms) > 1:
            return SemanticColumnMapping(
                user_term=trimmed,
                mapped_column=None,
                confidence=0.5,
                reasoning=f"Ambiguous synonym match: '{trimmed}' could refer to multiple columns: {matching_synonyms}.",
                is_ambiguous=True,
                candidate_columns=matching_synonyms,
            )

        # 4. Substring and token overlap containment
        candidates: List[str] = []
        for norm_col, actual_col in self.normalized_map.items():
            col_tokens = set(norm_col.split("_"))
            term_tokens = set(norm_term.split("_"))
            if term_tokens.issubset(col_tokens) or norm_term in norm_col:
                candidates.append(actual_col)

        if len(candidates) == 1:
            return SemanticColumnMapping(
                user_term=trimmed,
                mapped_column=candidates[0],
                confidence=0.8,
                reasoning=f"Substring containment match on column '{candidates[0]}'.",
                is_ambiguous=False,
                candidate_columns=candidates,
            )
        elif len(candidates) > 1:
            return SemanticColumnMapping(
                user_term=trimmed,
                mapped_column=None,
                confidence=0.4,
                reasoning=f"Ambiguous term: '{trimmed}' matches multiple candidate columns: {candidates}.",
                is_ambiguous=True,
                candidate_columns=candidates,
            )

        # 5. No match found
        return SemanticColumnMapping(
            user_term=trimmed,
            mapped_column=None,
            confidence=0.0,
            reasoning=f"No matching column found in dataset schema for term '{trimmed}'.",
            is_ambiguous=False,
            candidate_columns=[],
        )

    def resolve_llm_mapping(
        self,
        user_term: str,
        proposed_column: Optional[str],
        reasoning: str,
        confidence: float,
        is_ambiguous: bool = False,
        candidate_columns: Optional[List[str]] = None,
    ) -> SemanticColumnMapping:
        """Validate and sanitize an LLM-proposed column mapping against actual dataset columns."""
        candidates = candidate_columns or []

        if not proposed_column:
            # Deterministic check if we can disambiguate or if it remains ambiguous
            det_mapping = self.map_term(user_term)
            if det_mapping.is_ambiguous:
                return det_mapping
            return SemanticColumnMapping(
                user_term=user_term,
                mapped_column=None,
                confidence=confidence,
                reasoning=reasoning or f"No column mapped for '{user_term}'.",
                is_ambiguous=is_ambiguous,
                candidate_columns=candidates,
            )

        # Strict validation: proposed column MUST exist in dataset
        if proposed_column not in self.col_names:
            # Try case-insensitive lookup
            matched_col = None
            for c in self.col_names:
                if c.lower() == proposed_column.lower():
                    matched_col = c
                    break

            if matched_col:
                proposed_column = matched_col
            else:
                return SemanticColumnMapping(
                    user_term=user_term,
                    mapped_column=None,
                    confidence=0.0,
                    reasoning=f"Proposed column '{proposed_column}' does not exist in dataset schema.",
                    is_ambiguous=False,
                    candidate_columns=[],
                )

        # Filter candidate columns to valid columns only
        valid_candidates = [c for c in candidates if c in self.col_names]

        return SemanticColumnMapping(
            user_term=user_term,
            mapped_column=proposed_column,
            confidence=min(max(confidence, 0.0), 1.0),
            reasoning=reasoning or f"Mapped '{user_term}' to '{proposed_column}'.",
            is_ambiguous=is_ambiguous,
            candidate_columns=valid_candidates,
        )
