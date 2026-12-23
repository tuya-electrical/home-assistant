"""Only create entities from the device's advertised specifications."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class Point:
    code: str
    name: str
    kind: str
    alarm: bool
    unit: str | None
    scale: int
    device_class: str | None
    state_class: str | None

    def parse(self, raw):
        if raw is None:
            return None
        if self.kind == "boolean":
            return {"true": True, "1": True, "false": False, "0": False}.get(
                str(raw).strip().lower()
            )
        if self.kind == "value":
            try:
                number = Decimal(str(raw)).scaleb(-self.scale)
                if number.is_finite() and -100 < number.adjusted() < 100:
                    return float(number)
            except (InvalidOperation, ArithmeticError, ValueError):
                pass
            return None
        return str(raw)[:255]


def points(rows):
    """An ambiguous code, unknown type or compound frame is not a sensor."""
    by_code = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        code = row.get("code")
        spec = row.get("data_spec")
        if not isinstance(code, str) or not code or not isinstance(spec, dict):
            continue
        if code in by_code:
            by_code[code] = None
            continue
        role = row.get("type")
        kind = spec.get("type")
        if role not in ("instant", "alarm", "setting") or row.get("is_disabled"):
            continue
        if kind not in ("value", "boolean", "enum", "string"):
            continue
        if row.get("access") in ("wo", "write_only"):
            continue
        try:
            scale = (
                int(spec.get("scale", 0))
                if row.get("value_encoding") != "display"
                else 0
            )
        except (TypeError, ValueError):
            continue
        if not 0 <= scale <= 12:
            continue
        by_code[code] = Point(
            code,
            str(row.get("name") or code),
            kind,
            role == "alarm",
            str(spec.get("unit") or "").strip() or None,
            scale,
            row.get("device_class"),
            row.get("state_class"),
        )
    return [item for item in by_code.values() if item is not None]
