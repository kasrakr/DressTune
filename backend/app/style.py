"""Rule-based style analysis. Nothing here is learned or universal: every check names its criterion."""
import numpy as np
from PIL import Image

ROLES = {"top": ["shirt, blouse", "top, t-shirt, sweatshirt", "sweater", "vest"], "outer": ["cardigan", "jacket", "coat", "cape"],
         "bottom": ["pants", "shorts", "skirt"], "one-piece": ["dress", "jumpsuit"], "shoes": ["shoe"]}
PATTERNS = {"floral", "stripe", "check", "dot", "paisley", "geometric", "toile de jouy", "camouflage", "leopard", "snakeskin",
            "zebra", "cheetah", "peacock", "crocodile", "giraffe", "plant", "cartoon", "letters, numbers", "abstract",
            "herringbone (pattern)", "houndstooth (pattern)", "argyle"}
SILHOUETTE = {"straight", "a-line", "mermaid", "trumpet", "flare", "peplum", "balloon", "bell", "pencil", "symmetrical", "asymmetrical"}
DEFAULT_AVOID = {"university": [], "casual day": [], "party": [], "workplace": ["shorts"], "interview": ["shorts", "hat"],
                 "formal event": ["shorts", "top, t-shirt, sweatshirt", "hat"]}


def role(category: str) -> str:
    return next((r for r, names in ROLES.items() if category in names), "accessory")


def to_lab(rgb: np.ndarray) -> np.ndarray:
    c = rgb / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]]) / [0.9505, 1, 1.089]
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], 1)


def palette(image: Image.Image, mask: np.ndarray | None = None, k: int = 3) -> list[dict]:
    """Dominant colours by k-means in CIELAB over garment pixels. Deterministic."""
    pixels = np.asarray(image.convert("RGB"), dtype=float).reshape(-1, 3)
    if mask is not None and mask.sum() > 20:
        pixels = pixels[mask.reshape(-1)]
    pixels = pixels[:: max(1, len(pixels) // 4000)]
    lab = to_lab(pixels)
    order = np.argsort(lab[:, 0], kind="stable")
    centers = lab[order[((np.arange(k) + 0.5) * len(order) / k).astype(int)]]
    for _ in range(12):
        owner = ((lab[:, None] - centers[None]) ** 2).sum(2).argmin(1)
        centers = np.array([lab[owner == i].mean(0) if (owner == i).any() else centers[i] for i in range(k)])
    swatches = [{"hex": "#%02x%02x%02x" % tuple(int(v) for v in np.median(pixels[owner == i], 0)), "share": float((owner == i).mean())}
                for i in range(k) if (owner == i).mean() >= 0.08]
    return sorted(swatches, key=lambda s: -s["share"])


def family(hex_color: str) -> str:
    rgb = np.array([[int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]], dtype=float)
    lightness, a, b = to_lab(rgb)[0]
    if np.hypot(a, b) < 14 or (lightness < 30 and b < 0):
        return "neutral"
    r, g, bl = rgb[0] / 255
    top, low = max(r, g, bl), min(r, g, bl)
    d = top - low
    hue = 60 * (((g - bl) / d) % 6 if top == r else (bl - r) / d + 2 if top == g else (r - g) / d + 4)
    return next(n for limit, n in [(15, "red"), (45, "orange"), (70, "yellow"), (165, "green"), (255, "blue"), (320, "purple"), (361, "red")] if hue < limit)


def assess(items: list[dict], context: dict, prefs: dict) -> dict:
    roles = [role(i["category"]) for i in items]
    colours = {family(i["colors"][0]) for i in items if i["colors"]} - {"neutral"}
    patterned = [i["category"] for i in items if PATTERNS & set(i["attributes"]) or "printed" in i["attributes"]]
    facts = [f'{i["category"]}{" (edited by you)" if i["edited"] else " (model prediction)"}'
             + (f': {", ".join(i["attributes"])}' if i["attributes"] else "") for i in items]
    checks, advice = [], []

    def check(key, ok, criterion, evidence):
        if key not in prefs["ignored"]:
            checks.append({"key": key, "ok": bool(ok), "criterion": criterion, "evidence": evidence})

    def advise(text, because):
        advice.append({"text": text, "because": because})

    covered = "one-piece" in roles or ("top" in roles and "bottom" in roles)
    check("coverage", covered, "A base outfit is a one-piece, or a top with a bottom", ", ".join(roles))
    doubled = [r for r in ("bottom", "one-piece", "shoes") if roles.count(r) > (2 if r == "shoes" else 1)]
    check("roles", not doubled and not ("one-piece" in roles and "bottom" in roles), "No competing main pieces", ", ".join(roles))
    if colours:
        check("colour", len(colours) <= 2, "At most two non-neutral colour families", ", ".join(sorted(colours)))
    if any(i["attributes"] for i in items):
        check("pattern", len(patterned) <= 1, "At most one patterned piece", ", ".join(patterned) or "no pattern predicted")

    occasion = context["occasion"]
    avoid = prefs["avoid"].get(occasion, DEFAULT_AVOID.get(occasion, []))
    clash = [i["category"] for i in items if i["category"] in avoid or set(avoid) & set(i["attributes"])]
    if avoid:
        check("occasion", not clash, f"Your dress code for {occasion}: avoid {'; '.join(avoid)}", ", ".join(clash) or "nothing to avoid found")
    if clash:
        advise(f"For {occasion}, consider replacing: {', '.join(clash)}.", "Your dress-code list")

    temp = context.get("temperature")
    cold = temp < 12 if temp is not None else context["season"] == "winter"
    warm = temp > 24 if temp is not None else context["season"] == "summer"
    basis = f"{temp:g} °C entered by you" if temp is not None else f"{context['season']} selected by you"
    layered = "outer" in roles or "sweater" in [i["category"] for i in items]
    if not layered and (cold or (prefs["warmth"] == "cold" and not warm)):
        advise("Add a warm layer such as a coat, jacket or sweater.", f"{basis}; comfort setting: {prefs['warmth']}")
    if "outer" in roles and warm:
        advise("The outer layer may be too warm. Keep it removable or leave it out.", basis)

    shape = [f'{i["category"]}: {a}' for i in items for a in i["attributes"]
             if a in SILHOUETTE or a.endswith(("(fit)", "(length)", " waist"))]
    top = next((i for i in items if i["role"] == "top" and i.get("height")), None)
    bottom = next((i for i in items if i["role"] == "bottom" and i.get("height")), None)
    if top and bottom and top["image_id"] == bottom["image_id"]:
        shape.append(f'visible top to bottom height in the photo: {top["height"] / bottom["height"]:.1f} to 1 (affected by pose and angle)')
    if sum(r in ("top", "outer") for r in roles) > 1:
        shape.append("layered upper body")
    wanted = prefs["fit"]
    other = [i["category"] for i in items if any(a.endswith("(fit)") and not a.startswith(wanted) for a in i["attributes"])]
    if wanted != "no preference" and other:
        advise(f"You prefer a {wanted} fit; these look different: {', '.join(other)}.", "Your fit preference and predicted fit")
    liked = {family(c) for c in prefs["colors"]} - {"neutral"}
    if liked and colours and not liked & colours:
        advise(f"None of your saved colour families appears. You saved: {', '.join(sorted(liked))}.", "Your saved swatches")

    return {"method": "rule-based (no trained compatibility model)", "facts": facts, "silhouette": shape,
            "passed": sum(c["ok"] for c in checks), "total": len(checks), "checks": checks, "advice": advice}
