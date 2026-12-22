"""Convert quoted prices into a paper portfolio's accounting currency."""

from decimal import Decimal


class CurrencyConverter:
    def __init__(self, provider=None):
        self.provider = provider
        self._rates: dict[tuple[str, str], Decimal] = {}

    def rate(self, source: str, target: str) -> Decimal:
        source, target = source.upper(), target.upper()
        if source == target:
            return Decimal("1")
        key = (source, target)
        if key not in self._rates:
            if self.provider is None or len(source) != 3 or len(target) != 3:
                raise ValueError(f"An FX quote is required for {source}/{target}")
            quote = self.provider.fetch_latest(f"{source}{target}=X")
            rate = Decimal(str(quote["close"]))
            if not rate.is_finite() or rate <= 0:
                raise ValueError(f"Invalid FX quote for {source}/{target}")
            self._rates[key] = rate
        return self._rates[key]

    def convert(self, amount: Decimal, source: str, target: str) -> Decimal:
        return amount * self.rate(source, target)
