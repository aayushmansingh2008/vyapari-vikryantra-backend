"""Indian digit grouping for presentation only."""
from decimal import Decimal, ROUND_FLOOR, ROUND_CEILING, localcontext


def indian_number(value, places=2):
    if value is None:
        return "N/A"
    text = format(Decimal(str(value)), f".{places}f")
    sign = "-" if text.startswith("-") else ""
    whole, dot, fraction = text.lstrip("-").partition(".")
    tail = whole[-3:]
    head = whole[:-3]
    while head:
        tail = head[-2:] + "," + tail
        head = head[:-2]
    return sign + tail + dot + fraction


def indian_ticks(axis, values, *, integers=False):
    """Keep numeric coordinates; supply explicit readable axis tick labels."""
    values = [Decimal(str(v)) for v in values if v is not None]
    if not values:
        return
    with localcontext() as ctx:
        ctx.prec = 40
        low, high = min(Decimal(0), min(values)), max(Decimal(0), max(values))
        span = high - low
        if not span:
            return
        target = span / 6
        base = Decimal(10) ** target.adjusted()
        step = next(base * n for n in map(Decimal, ("1", "2", "2.5", "5", "10")) if base * n >= target)
        if integers:
            step = max(Decimal(1), step.to_integral_value(rounding=ROUND_CEILING))
        start = int((low / step).to_integral_value(rounding=ROUND_FLOOR))
        end = int((high / step).to_integral_value(rounding=ROUND_CEILING))
        ticks = [step * i for i in range(start, end + 1)]
        places = max(0, -step.normalize().as_tuple().exponent)
        axis.update(tickmode="array", tickvals=[float(t) for t in ticks],
                    ticktext=[indian_number(t, places) for t in ticks])
