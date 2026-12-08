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
_PROMO_RE = re.compile(r"\b(promonya|promo|bundling|bundle|diskonnya|diskon|paket\s+hemat|kombo|potongan)\b")
_TREND_MENU_RE = re.compile(
    r"\b(menunya|menu|tren|trend|populer|laris|terlaris|sepi|lambat|prediksi|forecast|porsi|performa|"
    r"stoknya|stok|kategorinya|kategori|produk|item|cemilan|camilan|snack|minuman|makanan|"
    r"dimsum|mentai|katsu|americano|matcha|latte|kopi|tubruk|es\s+teh|teh\s+manis|lemon\s+tea|"
    r"air\s+mineral|mie\s+goreng|pisang\s+goreng|kentang\s+goreng|roti\s+bakar|sambal|roti|pisang|kentang)\b"
)
_REPORT_SUMMARY_RE = re.compile(r"\b(ringkasan|rekap)\b")
_OMZET_RE = re.compile(
    r"\b(omzetnya|omzet|omsetnya|omset|pendapatannya|pendapatan|pemasukannya|pemasukan|"
    r"penjualannya|penjualan|transaksinya|transaksi|rata-rata\s+transaksi|aov|qris|tunai|cash|"
    r"metode\s+bayar|metode\s+pembayaran|pembayarannya|pembayaran)\b"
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

    # Pertanyaan jelas di luar operasional laporan Hiroo ditolak sebelum memeriksa skill maupun mencocokkan kata menu
    if _OUT_OF_SCOPE_EXPLICIT_RE.search(text):
        return TopicClassification(
            status="rejected_out_of_scope",
            intent="out_of_scope",
            reason="outside_hiroo_analytics",
        )

    # Jika pengguna memilih skill chip eksplisit
    if skill in ("ringkasan_tren", "saran_promo"):
        return TopicClassification(status="answered", intent=skill)

    # Pertanyaan rujukan ambigu tanpa topik jelas pada mode single-turn
    if _AMBIGUOUS_ONLY_RE.search(text) and not (
        _PROMO_RE.search(text)
        or _TREND_MENU_RE.search(text)
        or _OMZET_RE.search(text)
        or _REPORT_SUMMARY_RE.search(text)
    ):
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

    if _REPORT_SUMMARY_RE.search(text):
        return TopicClassification(status="answered", intent="ringkasan_tren")

    return TopicClassification(
        status="rejected_out_of_scope",
        intent="out_of_scope",
        reason="needs_semantic_check",
    )
