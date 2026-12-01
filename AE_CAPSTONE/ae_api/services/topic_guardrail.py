"""Topic guardrail & intent router deterministik untuk /ai/ask (FR-AE-08B)."""
import re
from dataclasses import dataclass
from typing import Literal, Optional

IntentType = Literal[
    "ringkasan_tren",
    "saran_promo",
    "omzet_harian",
    "redirect_payment_or_shift",
    "out_of_scope",
]


@dataclass(frozen=True)
class TopicClassification:
    status: Literal["answered", "redirected_to_dashboard", "rejected_out_of_scope"]
    intent: IntentType
    reason: Optional[str] = None


_REDIRECT_PAYMENT_SHIFT_RE = re.compile(
    r"\b(selisih\s+kas|tutup\s+kas|tutup\s+shift|tekor|uang\s+fisik|uang\s+laci|shift)\b"
)
_OUT_OF_SCOPE_EXPLICIT_RE = re.compile(
    r"\b(resep|masak|bumbu|cara\s+buat|cara\s+membuat|puisi|pantun|cerita|lirik|lagu|cuaca|presiden|politik|saham|kripto|crypto|bola|pertandingan|film|game|coding|kode\s+python|javascript|wifi|hack|membobol)\b"
)
_PROMO_RE = re.compile(r"\b(promo|bundling|bundle|diskon|paket\s+hemat|kombo|potongan)\b")
_TREND_MENU_RE = re.compile(
    r"\b(menu|tren|trend|populer|laris|terlaris|sepi|lambat|prediksi|forecast|porsi|performa|ringkasan|rekap|stok|katsu|americano|matcha\s+latte|es\s+kopi\s+susu|mie\s+goreng\s+spesial|pisang\s+goreng\s+aren|roti\s+bakar\s+cokelat)\b"
)
_OMZET_RE = re.compile(
    r"\b(omzet|omset|pendapatan|pemasukan|penjualan|transaksi|rata-rata\s+transaksi|aov|qris|tunai|cash|metode\s+bayar|metode\s+pembayaran|pembayaran)\b"
)
_AMBIGUOUS_ONLY_RE = re.compile(
    r"^(kenapa|mengapa|yang\s+tadi|lanjut|lanjutkan|itu|kalau\s+kemarin|gimana|bagaimana|terus)\b"
)


def classify_topic(question: str, skill: Optional[str] = None) -> TopicClassification:
    """Menentukan intent secara deterministik sebelum memanggil LLM."""
    text = (question or "").lower().strip()

    # Topik rekonsiliasi selisih kas & tutup shift diarahkan ke Dashboard tanpa memanggil Gemini
    if _REDIRECT_PAYMENT_SHIFT_RE.search(text):
        return TopicClassification(
            status="redirected_to_dashboard",
            intent="redirect_payment_or_shift",
            reason="Rekonsiliasi selisih kas dan rekap shift tersedia langsung di halaman Laporan Owner.",
        )

    # Jika pengguna memilih skill chip eksplisit
    if skill in ("ringkasan_tren", "saran_promo"):
        return TopicClassification(status="answered", intent=skill)

    # Pertanyaan jelas di luar operasional laporan Hiroo ditolak sebelum mencocokkan kata menu
    if _OUT_OF_SCOPE_EXPLICIT_RE.search(text):
        return TopicClassification(
            status="rejected_out_of_scope",
            intent="out_of_scope",
            reason="outside_hiroo_analytics",
        )

    # Pertanyaan rujukan ambigu tanpa topik jelas pada mode single-turn
    if _AMBIGUOUS_ONLY_RE.search(text) and not (_PROMO_RE.search(text) or _TREND_MENU_RE.search(text) or _OMZET_RE.search(text)):
        return TopicClassification(
            status="rejected_out_of_scope",
            intent="out_of_scope",
            reason="ambiguous_single_turn",
        )

    if _PROMO_RE.search(text):
        return TopicClassification(status="answered", intent="saran_promo")

    if _TREND_MENU_RE.search(text):
        return TopicClassification(status="answered", intent="ringkasan_tren")

    if _OMZET_RE.search(text):
        return TopicClassification(status="answered", intent="omzet_harian")

    return TopicClassification(
        status="rejected_out_of_scope",
        intent="out_of_scope",
        reason="outside_hiroo_analytics",
    )
