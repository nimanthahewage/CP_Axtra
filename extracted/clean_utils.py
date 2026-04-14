# Converted from Databricks notebook: match_freshfood/clean_utils.python
# Original file: match_freshfood.dbc


# COMMAND ----------
# Cell 1

import re
from typing import Optional
from pyspark.sql import functions as F
from pyspark.sql import DataFrame
from pyspark.sql.types import StringType

# Accept numbers with optional thousands separators/decimals
NUM = r'(?:\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)'
THAI_BLOCK = r'\u0E00-\u0E7F'

# Allow Thai short letters only immediately after a digit (avoid false positives)
G_SHORT = rf'(?:(?<=\d)\s*ก(?![{THAI_BLOCK}]))'   # gram short "ก"
L_SHORT = rf'(?:(?<=\d)\s*ล(?![{THAI_BLOCK}]))'   # liter short "ล"

# include ซซ (Thai "cc")
UNIT_TOKEN = rf'(?:' \
             rf'KG|กก\.?|กก|' \
             rf'GRAMS?|G|\bG\b|กรัม|ก\.|{G_SHORT}|' \
             rf'LITR?E?|\bL\b|ลิตร|{L_SHORT}|' \
             rf'ML|\bML\b|มล|ซีซี|ซซ|CC|OZ' \
             rf')'

# ----------------- Patterns to REMOVE -----------------

# (SALE) remove "ลด", "ลด_", "ลดราคา" anywhere (not just word-bounded)
_pat_sale_word = re.compile(r'ลด(?:[_-]?)ราคา?|ลด_', re.IGNORECASE)

# strip one or more trailing underscore tags at end-of-string (e.g., ..._R, ..._MI_F)
_pat_underscore_tag = re.compile(r'(?:_[A-Za-z0-9]{1,4})+\s*$', re.IGNORECASE)

# remove percentage expressions like "30%" or "15 %"
_pat_percent = re.compile(rf'(?<!\w){NUM}\s*%', re.IGNORECASE)

# remove "DISCOUNT" and standalone "DIS" (word-bounded)
_pat_discount_words = re.compile(r'\b(?:DISCOUNT|DIS)\b', re.IGNORECASE)

_pat_package_words = re.compile(r'(ถุงใหญ่|ถุงเล็ก)', re.IGNORECASE)

# remove codes like "ST13", "st14", "ST.10", "st.16"
_pat_st_code = re.compile(r'\bST\.?\s*\d+\b', re.IGNORECASE)

# (#) remove hash codes like "# 120" or "#120"
_pat_hash_any = re.compile(r'#\s*\d+')

# Remove specific tokens "(ST)" and "ยกลัง"
_pat_tokens = re.compile(r'\(ST\)|ยกลัง', re.IGNORECASE)

# Remove purely numeric ranges in parentheses like "(61-65)" or "(1.2-1.4)"
_pat_paren_range_only = re.compile(r'\(\s*' + NUM + r'\s*[-–]\s*' + NUM + r'\s*\)')

# Remove parenthesized numeric/size blobs like "(15x250G)" or "(10 KG UP)" ONLY
_pat_paren_numeric_blob = re.compile(
    rf'\(\s*(?=[^)]*\d)(?=[^)]*(?:{UNIT_TOKEN}|UP|[xX×]))[^)]*\)',
    re.IGNORECASE
)

# (UP) remove "10 กก ขึ้น/ขึ้นไป/UP" tails
_pat_up_qualifier = re.compile(
    rf'{NUM}\s*{UNIT_TOKEN}\s*(?:UP|ขึ้นไป|ขึ้น)\b', re.IGNORECASE
)

# dimension rectangles such as "4*4นิ้ว", "20x30 ซม.", "10×15CM", "5x7 มม."
_pat_dims_rect = re.compile(
    rf'{NUM}\s*[xX×*]\s*{NUM}\s*(?:นิ้ว|INCH(?:ES)?|CM|ซม\.?|MM|มม\.?)',
    re.IGNORECASE
)

# numeric range + (unit or Thai piece) + required Xpack, e.g. "170-220ก.X10", "700-1000ตัวX1"
_pat_range_piece_then_pack = re.compile(
    rf'{NUM}\s*[-–]\s*{NUM}\s*(?:{UNIT_TOKEN}|ตัว|ต|ชิ้น|ลูก|ฟอง|แผ่น|ก้อน)\s*[\.\-_/]*\s*[*xX×]\s*{NUM}\b',
    re.IGNORECASE
)

# numeric range with unit, e.g., "5-6กก.", "1.21-1.40 KG"
_pat_range_unit = re.compile(
    rf'{NUM}\s*[-–]\s*{NUM}\s*{UNIT_TOKEN}\b',
    re.IGNORECASE
)

# numeric range with unit then "/ตัว" etc.: "2.7-4.5 กก/ตัว", "1.21-1.40 KG/ตัว"
_pat_range_unit_per_piece = re.compile(
    rf'{NUM}\s*[-–]\s*{NUM}\s*{UNIT_TOKEN}\s*/\s*(?:ตัว|ต|ชิ้น|ลูก|ฟอง|แผ่น|ก้อน)\b',
    re.IGNORECASE
)

# qty+unit x pack, allow punctuation/whitespace between unit and multiplier:
# "55กรัม*48ชิ้น", "1 KG x 12", "30ก.*6ชิ้น", "1000 CC.*1", "900G.X1"
_pat_qty_unit_pack = re.compile(
    rf'{NUM}\s*{UNIT_TOKEN}\s*[\.\-_/]*\s*[*xX×]\s*{NUM}\s*(?:ชิ้น|แพ็ค|แพค|PACK|PCS|PC)?\b',
    re.IGNORECASE
)

# simple qty+unit, e.g., "980ก", "2,000 กรัม", "700ซีซี", "1 L", "1 กก", "30ก."
_pat_qty_unit = re.compile(
    rf'{NUM}\s*{UNIT_TOKEN}\.?',
    re.IGNORECASE
)

# piece counts in Thai words (remove "10 ชิ้น"/"50 ลูก"/"2 ก้อน" etc.; with or without space)
# includes shorthand "ต" (ตัว)
_pat_piece_count = re.compile(
    r'(?<!\d)\d+\s*(?:ชิ้น|ฟอง|ลูก|ตัว|ต|แผ่น|ก้อน)\b', re.IGNORECASE
)

# trailing "x10" etc. (standalone)
_pat_trailing_x_pack = re.compile(r'\b[xX×*]\s*\d+\b')

# "10 PCS"/"10 PC"
_pat_pcs_plain = re.compile(r'(?<!\d)\d+\s*(?:PCS|PC)\b', re.IGNORECASE)

# per-KG phrases (pricing markers)
_pat_perkg = re.compile(r'กก\.?\s*ละ\b', re.IGNORECASE)

# pieces-per-kg markers: "ตัว/กก.", "ลูก/กก.", shorthand "ต/กก."
_pat_piece_per_kg = re.compile(r'(?:ตัว|ชิ้น|ลูก|ฟอง|แผ่น|ก้อน|ต)\s*/\s*กก\.?', re.IGNORECASE)

# shorthand pack-per notation: "ต/ถX1" — drop the whole indicator
_pat_t_per_tho = re.compile(r'ต\s*/\s*ถ(?:\s*[*xX×]\s*\d+)?', re.IGNORECASE)

# per-pack words "แพ็คละ/แพคละ/ต่อแพ็ค" (no number)
_pat_per_pack_word = re.compile(r'(?:แพ็คละ|แพคละ|ต่อ\s*แพ็ค|ต่อ\s*แพค)\b', re.IGNORECASE)

# any lingering " - แพค 10"
_pat_hash_pack_only = re.compile(r'\s*[-–]\s*แพค?\s*\d+\b', re.IGNORECASE)

# lone pack words with number: "แพ็ค 10"/"แพค 6"/"PACK 12" / shorthand "ถX1"
_pat_pack_word_with_num = re.compile(r'\b(?:แพ็ค|แพค|PACK)\s*\d+\b|\bถ\s*[*xX×]?\s*\d+\b', re.IGNORECASE)

# piece-each words without number: "ลูกละ", "ชิ้นละ", "ก้อนละ", "ฟองละ", "ตัวละ", "แผ่นละ"
_pat_piece_each = re.compile(r'\b(?:ลูก|ชิ้น|ก้อน|ฟอง|ตัว|แผ่น|ต)\s*ละ\b', re.IGNORECASE)

# RANGE + XPACK with no unit (anywhere), e.g., "170-220X10"
_pat_range_xpack_nounit = re.compile(
    rf'{NUM}\s*[-–]\s*{NUM}\s*[xX×]\s*{NUM}'
)

# number + XPACK with no unit (e.g., "20X1") — treat as pack annotation, remove
_pat_num_xpack_nounit = re.compile(
    rf'(?<!\d){NUM}\s*[xX×]\s*{NUM}(?!\w)'
)

# remove stray standalone unit tokens at end (e.g., trailing "กก", "KG", "ML", "ตัว", "แพค/แพ็ค")
_pat_unit_token_only = re.compile(
    r'(?:^|\s+)(?:KG|กก|G|กรัม|ก|L|ลิตร|ล|ML|มล|ซีซี|ซซ|CC|ตัว|แพค|แพ็ค)\.?(?:[\s\)\]\.,;:!?-]*)$',
    re.IGNORECASE
)

# remove one or more trailing parenthetical tags like (E), (MS), (P5)
_pat_trailing_paren_tags = re.compile(r'(?:\([A-Za-z0-9]{1,4}\)\s*)+$')

def _tidy_spaces(s: str) -> str:
    s = re.sub(r'\s*([*xX×\-–/])\s*', ' ', s)
    s = re.sub(r'\s{2,}', ' ', s).strip()
    s = re.sub(r'[\-–/*xX×.,]+$', '', s).strip()
    s = re.sub(r'\(\s+\)', '', s)
    s = re.sub(r'\s+\)', ')', s)
    s = re.sub(r'\(\s+', '(', s)
    s = re.sub(r'\s+([),.])', r'\1', s)
    return s

def clean_product_name(text: Optional[str]) -> str:
    """
    Remove size/unit/pack/range/dimension info, sale words (even inline), hash codes,
    per-pack/per-kg markers, shorthand "ต" (piece) / "ถ" (pack), units including 'ซซ' (Thai 'cc'),
    and leave the product name. Preserves non-numeric parentheticals like “(รวมเครื่องใน)”.
    """
    if not text:
        return ""
    s = text

    # Sale words (inline)
    s = _pat_sale_word.sub('', s)

    # "DISCOUNT" and standalone "DIS"
    s = _pat_discount_words.sub('', s)

    # percentages like "30%" / "15 %"
    s = _pat_percent.sub('', s)

    # percentages like "30%" / "15 %"
    s = _pat_package_words.sub('', s)

    # remove codes like "ST13", "st14", "ST.10", "st.16"
    s = _pat_st_code.sub('', s)

    # remove trailing underscore tags like _MI, _F, _E, _I
    s = _pat_underscore_tag.sub('', s)

    # Remove tokens like (ST), ยกลัง
    s = _pat_tokens.sub('', s)

    # Remove hash codes like "# 120"
    s = _pat_hash_any.sub('', s)

    # Remove pure numeric ranges in parentheses e.g. "(61-65)"
    s = _pat_paren_range_only.sub('', s)

    # Remove parenthesized numeric/size blobs like "(15x250G)" / "(10 KG UP)"
    s = _pat_paren_numeric_blob.sub('', s)

    # Remove UP/ขึ้น qualifiers after qty+unit
    s = _pat_up_qualifier.sub('', s)

    # Remove dimension rectangles like "4*4นิ้ว"
    s = _pat_dims_rect.sub('', s)

    # IMPORTANT: remove range + (unit|piece) + xpack FIRST to avoid leftovers
    s = _pat_range_piece_then_pack.sub('', s)

    # Remove range + Xpack without unit (e.g., "170-220X10")
    s = _pat_range_xpack_nounit.sub('', s)

    # Remove range with unit then "/ตัว" etc.: "2.7-4.5 กก/ตัว"
    s = _pat_range_unit_per_piece.sub('', s)

    # Remove ranges with units (e.g., "1.21-1.40 KG")
    s = _pat_range_unit.sub('', s)

    # Remove generic qty+unit × pack (handles "G.X1", "กรัม*8", etc.)
    s = _pat_qty_unit_pack.sub('', s)

    # Remove simple qty+unit (with/without spaces, allow trailing dot)
    s = _pat_qty_unit.sub('', s)

    # Remove bare number X pack (e.g., "20X1")
    s = _pat_num_xpack_nounit.sub('', s)

    # Remove piece counts (e.g., "25ลูก", "10 ชิ้น", incl. shorthand "ต")
    s = _pat_piece_count.sub('', s)

    # Remove standalone trailing "x10" style packs (run twice for stubborn leftovers)
    s = _pat_trailing_x_pack.sub('', s)
    s = _pat_trailing_x_pack.sub('', s)

    # Remove "10 PCS" / "10 PC"
    s = _pat_pcs_plain.sub('', s)

    # Remove per-KG markers and piece-per-kg markers
    s = _pat_perkg.sub('', s)
    s = _pat_piece_per_kg.sub('', s)

    # Remove shorthand "ต/ถX1" (piece per pack)
    s = _pat_t_per_tho.sub('', s)

    # Remove per-pack words and hash-pack tails
    s = _pat_per_pack_word.sub('', s)
    s = _pat_hash_pack_only.sub('', s)

    # Remove "แพ็ค 10"/"แพค 6"/"PACK 12" and shorthand "ถX1"
    s = _pat_pack_word_with_num.sub('', s)

    # Remove piece-each markers ("ลูกละ"/"ชิ้นละ"/"ก้อนละ"...)
    s = _pat_piece_each.sub('', s)

    # Remove stray trailing unit tokens (including ตัว / แพค / แพ็ค), then tidy spaces
    for _ in range(2):
        s = _pat_unit_token_only.sub('', s).strip()

    # remove one or more trailing parenthetical tags like (E), (MS), (P5)
    s = _pat_trailing_paren_tags.sub('', s)

    s = _tidy_spaces(s)
    return s

# -------- Spark UDF and DataFrame helper --------

clean_name_udf = F.udf(clean_product_name, StringType())

def add_clean_name_column(
    df: DataFrame,
    text_col: str,
    cleaned_col: str = "name_clean",
) -> DataFrame:
    """
    Append a cleaned name column with units/sizes/pack/range info and sale/hash decorations removed.
    Overwrites `cleaned_col` if it already exists.
    """
    return df.withColumn(cleaned_col, clean_name_udf(F.col(text_col)))



# COMMAND ----------
# Cell 2


