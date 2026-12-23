"""Living costs in the visitor's currency.

Staff enter living costs in ngultrum (Nu.). The server fetches the day's rates for 1 Nu. from ExchangeRate-API's
free open service (https://www.exchangerate-api.com, no key; its terms ask for the "Rates By Exchange Rate API" link,
shown under the costs) at most once every 12 hours, and keeps them in `CurrencyRates`. Visitors' browsers never
contact the service: the page carries the converted amounts and `site.js` switches between them. If the service
can't be reached, the last rates are kept; with none at all only Nu. and Indian rupees are shown (the ngultrum is
pegged one to one to the Indian rupee). Tests never contact the service (`CURRENCY_RATES_URL` is empty in tests)."""

import json
import sys
import logging
import urllib.request
from datetime import datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

# (code, symbol, name): the currencies offered, Nu. first (decided: Bhutan, then where most students come from).
CURRENCIES = [
    ("BTN", "Nu.", "Bhutanese ngultrum"),
    ("INR", "₹", "Indian rupees"),
    ("BDT", "Tk", "Bangladeshi taka"),
    ("NPR", "Rs", "Nepalese rupees"),
    ("USD", "US$", "US dollars"),
    ("AUD", "A$", "Australian dollars"),
]
PEGGED = {"BTN": 1.0, "INR": 1.0}  # always known: the ngultrum is pegged 1:1 to the Indian rupee
REFRESH = timedelta(hours=12)
RETRY = timedelta(hours=1)


def _row():
    from .models import CurrencyRates
    row = CurrencyRates.objects.first()
    return row or CurrencyRates.objects.create()


def refresh(force=False):
    """Fetch new rates if ours are older than REFRESH (and we haven't tried in the last RETRY). Never raises."""
    url = getattr(settings, "CURRENCY_RATES_URL", "")
    row = _row()
    now = timezone.now()
    if not url or (not force and ((row.fetched_at and now - row.fetched_at < REFRESH)
                                  or (row.tried_at and now - row.tried_at < RETRY))):
        return row
    row.tried_at = now
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "study-in-bhutan-site"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read(200_000).decode("utf-8"))
        got = data.get("rates") or {}
        if data.get("result") != "success" or data.get("base_code") != "BTN":
            raise ValueError("unexpected answer")
        rates = {code: float(got[code]) for code, _s, _n in CURRENCIES if isinstance(got.get(code), (int, float))
                 and got[code] > 0}
        if "USD" not in rates:
            raise ValueError("no US dollar rate")
        row.rates = rates
        row.fetched_at = now
        ts = data.get("time_last_update_unix")
        row.rates_date = datetime.fromtimestamp(ts, tz=dt_timezone.utc) if isinstance(ts, int) else now
    except Exception:  # the service is down or changed: keep the last rates
        logger.warning("Currency rates not updated: %s", sys.exc_info()[1])
    row.save()
    return row


def current_rates():
    """{code: rate for 1 Nu.} for every currency we can show now, and the date of the rates (or None)."""
    row = refresh()
    rates = {**{k: v for k, v in (row.rates or {}).items()}, **PEGGED}
    return rates, row.rates_date


def nice(value):
    """Round to a figure people use for a rough guide (12, 65, 340, 1,250, 13,400, ...)."""
    for limit, step in ((20, 1), (100, 5), (1000, 10), (10000, 50), (100000, 100)):
        if value < limit:
            return max(1, int(round(value / step) * step))
    return int(round(value / 1000) * 1000)


def fmt(n):
    return f"{n:,}"


def amounts(nu_from, nu_to, rates=None):
    """{code: "60 to 120"} for each currency we have a rate for. Nu. and rupees are shown as entered."""
    rates = rates if rates is not None else current_rates()[0]
    out = {}
    for code, _sym, _name in CURRENCIES:
        r = rates.get(code)
        if r is None:
            continue
        conv = (lambda v: int(v)) if code in PEGGED else (lambda v: nice(v * r))
        a = conv(nu_from)
        b = conv(nu_to) if nu_to is not None else None
        out[code] = fmt(a) if b is None or b == a else f"{fmt(a)} to {fmt(b)}"
    return out


def options(rates):
    """The currency buttons to show: [(code, symbol, name)] we have a rate for."""
    return [c for c in CURRENCIES if c[0] in rates]
