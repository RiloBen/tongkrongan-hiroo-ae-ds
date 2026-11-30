"""Date parser deterministik (Asia/Jakarta WIB) dengan validasi tanggal kalender & fallback ref_date."""
import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

INDONESIAN_MONTHS = {
    "januari": 1, "jan": 1,
    "februari": 2, "feb": 2, "pebruari": 2,
    "maret": 3, "mar": 3,
    "april": 4, "apr": 4,
    "mei": 5,
    "juni": 6, "jun": 6,
    "juli": 7, "jul": 7,
    "agustus": 8, "agu": 8, "agt": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "oktober": 10, "okt": 10, "oct": 10,
    "november": 11, "nov": 11,
    "desember": 12, "des": 12, "dec": 12,
}

WEEKDAY_NAMES_ID = {
    "senin": 0,
    "selasa": 1,
    "rabu": 2,
    "kamis": 3,
    "jumat": 4,
    "jum'at": 4,
    "sabtu": 5,
    "minggu": 6,
    "ahad": 6,
}


@dataclass(frozen=True)
class DateResolution:
    valid: bool
    start_date: Optional[date]
    end_date: Optional[date]
    note: str
    error_message: Optional[str] = None


def _try_make_date(year: int, month: int, day: int) -> Optional[date]:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _fmt_id(dt: date) -> str:
    return dt.strftime("%d-%m-%Y")


def resolve_period_from_question(
    question: str,
    intent: str,
    ref_date: date,
    explicit_start: Optional[date] = None,
    explicit_end: Optional[date] = None,
) -> DateResolution:
    """Mengubah frasa periode/tanggal menjadi rentang tanggal valid atau default berbasis ref_date."""
    text = (question or "").lower().strip()

    # 1. Deteksi tanggal numerik ISO: YYYY-MM-DD atau YYYY/MM/DD
    iso_matches = re.findall(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b", text)
    if iso_matches:
        parsed: list[date] = []
        for y_s, m_s, d_s in iso_matches[:2]:
            dt = _try_make_date(int(y_s), int(m_s), int(d_s))
            if dt is None:
                return DateResolution(
                    valid=False,
                    start_date=None,
                    end_date=None,
                    note="Tanggal pada pertanyaan tidak valid.",
                    error_message=f"Tanggal kalender '{y_s}-{m_s}-{d_s}' tidak valid. Periksa kembali tanggalnya.",
                )
            parsed.append(dt)
        s_dt, e_dt = (parsed[0], parsed[0]) if len(parsed) == 1 else (min(parsed), max(parsed))
        if (e_dt - s_dt).days > 366:
            return DateResolution(
                valid=False,
                start_date=None,
                end_date=None,
                note="Rentang tanggal melebihi 367 hari.",
                error_message="Rentang tanggal maksimal adalah 367 hari.",
            )
        return DateResolution(
            valid=True,
            start_date=s_dt,
            end_date=e_dt,
            note=f"Periode dibaca: {_fmt_id(s_dt)}" + (f" s/d {_fmt_id(e_dt)}." if s_dt != e_dt else "."),
        )

    # 2. Deteksi tanggal numerik DD-MM-YYYY atau DD/MM/YYYY
    dmy_matches = re.findall(r"\b(\d{1,2})[-/](\d{1,2})[-/](\d{4})\b", text)
    if dmy_matches:
        parsed = []
        for d_s, m_s, y_s in dmy_matches[:2]:
            dt = _try_make_date(int(y_s), int(m_s), int(d_s))
            if dt is None:
                return DateResolution(
                    valid=False,
                    start_date=None,
                    end_date=None,
                    note="Tanggal pada pertanyaan tidak valid.",
                    error_message=f"Tanggal kalender '{d_s}-{m_s}-{y_s}' tidak valid. Periksa kembali tanggalnya.",
                )
            parsed.append(dt)
        s_dt, e_dt = (parsed[0], parsed[0]) if len(parsed) == 1 else (min(parsed), max(parsed))
        if (e_dt - s_dt).days > 366:
            return DateResolution(
                valid=False,
                start_date=None,
                end_date=None,
                note="Rentang tanggal melebihi 367 hari.",
                error_message="Rentang tanggal maksimal adalah 367 hari.",
            )
        return DateResolution(
            valid=True,
            start_date=s_dt,
            end_date=e_dt,
            note=f"Periode dibaca: {_fmt_id(s_dt)}" + (f" s/d {_fmt_id(e_dt)}." if s_dt != e_dt else "."),
        )

    # 3. Deteksi tanggal teks Indonesia: mis. "29 November 2026" atau "31 Februari 2026"
    month_pattern = "|".join(INDONESIAN_MONTHS.keys())
    text_date_matches = re.findall(rf"\b(\d{{1,2}})\s+({month_pattern})(?:\s+(\d{{4}}))?\b", text)
    if text_date_matches:
        parsed = []
        for d_s, mon_s, y_s in text_date_matches[:2]:
            year = int(y_s) if y_s else ref_date.year
            month = INDONESIAN_MONTHS[mon_s]
            dt = _try_make_date(year, month, int(d_s))
            if dt is None:
                return DateResolution(
                    valid=False,
                    start_date=None,
                    end_date=None,
                    note="Tanggal pada pertanyaan tidak valid.",
                    error_message=f"Tanggal '{d_s} {mon_s} {year}' tidak ada di kalender.",
                )
            parsed.append(dt)
        s_dt, e_dt = (parsed[0], parsed[0]) if len(parsed) == 1 else (min(parsed), max(parsed))
        return DateResolution(
            valid=True,
            start_date=s_dt,
            end_date=e_dt,
            note=f"Periode dibaca: {_fmt_id(s_dt)}" + (f" s/d {_fmt_id(e_dt)}." if s_dt != e_dt else "."),
        )

    # 4. Frasa relatif "N hari terakhir"
    n_days_match = re.search(r"\b(\d{1,3})\s+hari\s+terakhir\b", text)
    if n_days_match:
        n_days = int(n_days_match.group(1))
        if n_days <= 0 or n_days > 367:
            return DateResolution(
                valid=False,
                start_date=None,
                end_date=None,
                note="Rentang hari tidak valid.",
                error_message="Jumlah hari terakhir harus antara 1 sampai 367 hari.",
            )
        s_dt = ref_date - timedelta(days=n_days - 1)
        return DateResolution(
            valid=True,
            start_date=s_dt,
            end_date=ref_date,
            note=f"Periode dibaca: {_fmt_id(s_dt)} s/d {_fmt_id(ref_date)} ({n_days} hari terakhir).",
        )

    if "hari ini" in text:
        return DateResolution(
            valid=True,
            start_date=ref_date,
            end_date=ref_date,
            note=f"Periode dibaca: {_fmt_id(ref_date)} (data acuan hari ini).",
        )

    if "kemarin" in text:
        yday = ref_date - timedelta(days=1)
        return DateResolution(
            valid=True,
            start_date=yday,
            end_date=yday,
            note=f"Periode dibaca: {_fmt_id(yday)} (kemarin).",
        )

    if any(p in text for p in ("seminggu terakhir", "minggu ini", "pekan ini")):
        s_dt = ref_date - timedelta(days=6)
        return DateResolution(
            valid=True,
            start_date=s_dt,
            end_date=ref_date,
            note=f"Periode dibaca: {_fmt_id(s_dt)} s/d {_fmt_id(ref_date)} (7 hari terakhir).",
        )

    if any(p in text for p in ("minggu lalu", "pekan lalu")):
        e_dt = ref_date - timedelta(days=7)
        s_dt = ref_date - timedelta(days=13)
        return DateResolution(
            valid=True,
            start_date=s_dt,
            end_date=e_dt,
            note=f"Periode dibaca: {_fmt_id(s_dt)} s/d {_fmt_id(e_dt)} (pekan sebelumnya).",
        )

    if "bulan ini" in text or "sebulan terakhir" in text:
        s_dt = ref_date - timedelta(days=29)
        return DateResolution(
            valid=True,
            start_date=s_dt,
            end_date=ref_date,
            note=f"Periode dibaca: {_fmt_id(s_dt)} s/d {_fmt_id(ref_date)} (30 hari terakhir).",
        )

    if "bulan lalu" in text:
        first_this_month = ref_date.replace(day=1)
        last_prev = first_this_month - timedelta(days=1)
        first_prev = last_prev.replace(day=1)
        return DateResolution(
            valid=True,
            start_date=first_prev,
            end_date=last_prev,
            note=f"Periode dibaca: {_fmt_id(first_prev)} s/d {_fmt_id(last_prev)} (bulan lalu).",
        )

    # Hari spesifik mis. "sabtu lalu" / "jumat"
    for w_name, w_idx in WEEKDAY_NAMES_ID.items():
        if re.search(rf"\b{re.escape(w_name)}(\s+lalu)?\b", text):
            diff = (ref_date.weekday() - w_idx) % 7
            if diff == 0 and "lalu" in text:
                diff = 7
            target = ref_date - timedelta(days=diff)
            return DateResolution(
                valid=True,
                start_date=target,
                end_date=target,
                note=f"Periode dibaca: {_fmt_id(target)} ({w_name.capitalize()}).",
            )

    # 5. Jika caller (halaman Laporan utama) mengirim filter eksplisit
    if explicit_start is not None and explicit_end is not None:
        return DateResolution(
            valid=True,
            start_date=explicit_start,
            end_date=explicit_end,
            note=f"Periode dibaca: {_fmt_id(explicit_start)}"
            + (f" s/d {_fmt_id(explicit_end)}." if explicit_start != explicit_end else "."),
        )

    # 6. Default otomatis berbasis ref_date (FR-AE-08B):
    # - omzet_harian -> hari terakhir (ref_date)
    # - ringkasan_tren / saran_promo -> 30 hari terakhir
    if intent == "omzet_harian":
        return DateResolution(
            valid=True,
            start_date=ref_date,
            end_date=ref_date,
            note=f"Periode otomatis (data terbaru): {_fmt_id(ref_date)}.",
        )

    s_dt = ref_date - timedelta(days=29)
    days_in_month = calendar.monthrange(ref_date.year, ref_date.month)[1]
    _ = days_in_month  # eksplisit menjaga rentang 30 hari konsisten
    return DateResolution(
        valid=True,
        start_date=s_dt,
        end_date=ref_date,
        note=f"Periode otomatis (30 hari terakhir): {_fmt_id(s_dt)} s/d {_fmt_id(ref_date)}.",
    )
