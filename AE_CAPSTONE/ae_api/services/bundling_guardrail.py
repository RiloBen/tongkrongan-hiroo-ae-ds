"""Kalkulator deterministik & validator guardrail ketat untuk promo bundling (FR-AE-08)."""
import math
import re
from typing import Any, Optional

MAX_DISCOUNT_PCT = 15.0
MAX_DISCOUNT_AMOUNT_IDR = 4000
MIN_HOT_ITEM_MARKUP_IDR = 5000
VALID_FS_ENUMS = {"Kopi", "Non-Kopi", "Makanan", "Cemilan"}
FORBIDDEN_HPP_PATTERN = re.compile(
    r"\b(hpp|cogs|margin|laba\s+bersih|profit\s+margin|harga\s+pokok|modal\s+bahan)\b",
    re.IGNORECASE,
)


def contains_forbidden_hpp_terms(text: str) -> bool:
    """Memastikan teks AI tidak melanggar larangan klaim HPP/margin/laba bersih."""
    return bool(FORBIDDEN_HPP_PATTERN.search(text or ""))


def sanitize_forbidden_text(text: str, replacement: str) -> str:
    if not text or contains_forbidden_hpp_terms(text):
        return replacement
    return text.strip()


def validate_bundle_pricing(
    hero_price_idr: int,
    slow_price_idr: int,
    promo_price_idr: int,
) -> tuple[bool, str]:
    """Memeriksa seluruh aturan guardrail diskon ketat sesuai FR-AE-08."""
    normal_price = hero_price_idr + slow_price_idr
    if promo_price_idr >= normal_price:
        return False, "Harga promo harus lebih rendah dari harga normal."

    discount_amount = normal_price - promo_price_idr
    discount_pct = (discount_amount / normal_price) * 100.0 if normal_price > 0 else 0.0

    if discount_pct > MAX_DISCOUNT_PCT + 1e-9:
        return False, f"Diskon {discount_pct:.1f}% melebihi batas maksimal {MAX_DISCOUNT_PCT:.0f}%."
    if discount_amount > MAX_DISCOUNT_AMOUNT_IDR:
        return False, f"Potongan Rp{discount_amount:,} melebihi batas maksimal Rp{MAX_DISCOUNT_AMOUNT_IDR:,}."
    min_floor = hero_price_idr + MIN_HOT_ITEM_MARKUP_IDR
    if promo_price_idr < min_floor:
        return False, f"Harga paket Rp{promo_price_idr:,} di bawah batas bawah (Hot Item + Rp5.000 = Rp{min_floor:,})."
    return True, "OK"


def compute_safe_bundle_prices(hero_price_idr: int, slow_price_idr: int) -> Optional[dict[str, Any]]:
    """Menghitung harga promo valid secara deterministik sesuai batas 15%, Rp4.000, & Hot Item + Rp5.000."""
    normal_price = hero_price_idr + slow_price_idr
    min_floor = hero_price_idr + MIN_HOT_ITEM_MARKUP_IDR

    max_by_pct = math.floor(normal_price * (MAX_DISCOUNT_PCT / 100.0))
    max_by_floor = normal_price - min_floor
    max_discount = min(max_by_pct, MAX_DISCOUNT_AMOUNT_IDR, max_by_floor)

    if max_discount < 500:
        return None

    if max_discount >= 1000:
        discount_amount = (max_discount // 1000) * 1000
    else:
        discount_amount = (max_discount // 500) * 500
    if discount_amount <= 0:
        discount_amount = max_discount

    promo_price = normal_price - discount_amount
    discount_pct = round((discount_amount / normal_price) * 100.0, 1)
    ok, _ = validate_bundle_pricing(hero_price_idr, slow_price_idr, promo_price)
    if not ok:
        return None

    return {
        "normal_price_idr": normal_price,
        "promo_price_idr": promo_price,
        "discount_amount_idr": discount_amount,
        "discount_pct": discount_pct,
    }


def _short_label(menu_name: str) -> str:
    words = menu_name.split()
    return " ".join(words[:2]) if len(words) > 2 else menu_name


def build_deterministic_bundle_candidates(
    menus: list[dict[str, Any]],
    target_days: list[str],
    max_bundles: int = 2,
) -> list[dict[str, Any]]:
    """Membentuk pasangan hero + slow-moving yang lolos seluruh aturan harga & enum FS."""
    valid_menus = [m for m in menus if int(m.get("price", 0)) > 0]
    if len(valid_menus) < 2:
        return []

    ordered = sorted(valid_menus, key=lambda x: (-int(x.get("units_sold", 0)), int(x["menu_id"])))
    heroes = ordered[:max(3, max_bundles)]
    slow_candidates = [m for m in reversed(ordered) if int(m["price"]) > MIN_HOT_ITEM_MARKUP_IDR]

    bundles: list[dict[str, Any]] = []
    used_ids: set[int] = set()

    for hero in heroes:
        if len(bundles) >= max_bundles:
            break
        hero_id = int(hero["menu_id"])
        if hero_id in used_ids:
            continue

        chosen_slow: Optional[dict[str, Any]] = None
        chosen_pricing: Optional[dict[str, Any]] = None

        for slow in slow_candidates:
            slow_id = int(slow["menu_id"])
            if slow_id == hero_id or slow_id in used_ids:
                continue
            pricing = compute_safe_bundle_prices(int(hero["price"]), int(slow["price"]))
            if pricing is not None:
                chosen_slow = slow
                chosen_pricing = pricing
                break

        if chosen_slow is None or chosen_pricing is None:
            continue

        used_ids.add(hero_id)
        used_ids.add(int(chosen_slow["menu_id"]))

        slow_cat = str(chosen_slow.get("category", "Cemilan"))
        fs_enum = slow_cat if slow_cat in VALID_FS_ENUMS else "Cemilan"

        bundles.append(
            {
                "bundle_title": f"Paket Hemat {_short_label(hero['name'])} & {_short_label(chosen_slow['name'])}",
                "target_days": list(target_days[:2]) if target_days else ["Friday", "Saturday"],
                "paired_items": [
                    {
                        "menu_id": hero_id,
                        "menu_name": hero["name"],
                        "official_price_idr": int(hero["price"]),
                        "role": "hero",
                    },
                    {
                        "menu_id": int(chosen_slow["menu_id"]),
                        "menu_name": chosen_slow["name"],
                        "official_price_idr": int(chosen_slow["price"]),
                        "role": "slow_moving",
                    },
                ],
                "normal_price_idr": chosen_pricing["normal_price_idr"],
                "promo_price_idr": chosen_pricing["promo_price_idr"],
                "discount_amount_idr": chosen_pricing["discount_amount_idr"],
                "discount_pct": chosen_pricing["discount_pct"],
                "fs_category_4enum": fs_enum,
                "strategic_rationale": (
                    f"Memasangkan menu populer '{hero['name']}' ({hero['units_sold']} porsi) dengan "
                    f"'{chosen_slow['name']}' ({chosen_slow['units_sold']} porsi) dengan potongan "
                    f"Rp{chosen_pricing['discount_amount_idr']:,} ({chosen_pricing['discount_pct']:.1f}%) "
                    "berdasarkan harga jual resmi untuk mendorong perputaran stok."
                ),
            }
        )

    return bundles


def apply_llm_bundle_enhancements(
    candidates: list[dict[str, Any]],
    llm_payload: Optional[dict[str, Any]],
) -> tuple[list[dict[str, Any]], bool]:
    """Mengambil judul, hari target, & narasi dari LLM sambil menjaga ketat angka guardrail Python."""
    if not llm_payload or not isinstance(llm_payload.get("promo_bundling_recommendations"), list):
        return candidates, False

    llm_items = llm_payload["promo_bundling_recommendations"]
    updated: list[dict[str, Any]] = []
    any_applied = False

    for idx, base in enumerate(candidates):
        clone = dict(base)
        if idx < len(llm_items) and isinstance(llm_items[idx], dict):
            cand_llm = llm_items[idx]
            title = str(cand_llm.get("bundle_title") or "").strip()
            rationale = str(cand_llm.get("strategic_rationale") or "").strip()
            days = cand_llm.get("target_days")

            if title and not contains_forbidden_hpp_terms(title):
                clone["bundle_title"] = title[:100]
            if rationale and not contains_forbidden_hpp_terms(rationale):
                clone["strategic_rationale"] = rationale
                any_applied = True
            if isinstance(days, list) and all(isinstance(d, str) for d in days) and days:
                clone["target_days"] = days[:3]

            # Jika LLM ikut mengusulkan promo_price_idr, hanya terima jika lolos 100% guardrail ketat
            proposed_price = cand_llm.get("promo_price_idr")
            if isinstance(proposed_price, (int, float)) and not isinstance(proposed_price, bool):
                p_int = int(round(float(proposed_price)))
                hero_p = clone["paired_items"][0]["official_price_idr"]
                slow_p = clone["paired_items"][1]["official_price_idr"]
                ok, _ = validate_bundle_pricing(hero_p, slow_p, p_int)
                if ok:
                    normal_p = hero_p + slow_p
                    disc_amt = normal_p - p_int
                    clone["promo_price_idr"] = p_int
                    clone["discount_amount_idr"] = disc_amt
                    clone["discount_pct"] = round((disc_amt / normal_p) * 100.0, 1)

        updated.append(clone)

    return updated, any_applied
