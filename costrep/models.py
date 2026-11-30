'''Data structures for usage and pricing.'''

from dataclasses import dataclass


@dataclass(frozen=True)
class UsageRecord:
    '''One usage row from a JSONL log.'''

    day: str
    model: str
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class Price:
    '''Rates in USD per million tokens.'''

    input_per_million: float
    output_per_million: float

    def cost_for(self, record: UsageRecord) -> float:
        return (
            record.input_tokens * self.input_per_million
            + record.output_tokens * self.output_per_million
        ) / 1_000_000


@dataclass(frozen=True)
class CostRow:
    '''Aggregated usage and cost for one day/model pair.'''

    day: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float

    def as_dict(self) -> dict[str, object]:
        return {
            'day': self.day,
            'model': self.model,
            'input_tokens': self.input_tokens,
            'output_tokens': self.output_tokens,
            'cost_usd': round(self.cost_usd, 6),
        }


@dataclass(frozen=True)
class TotalRow:
    '''Usage totals for a day or a model.'''

    label: str
    input_tokens: int
    output_tokens: int
    cost_usd: float

    def as_dict(self) -> dict[str, object]:
        return {
            'label': self.label,
            'input_tokens': self.input_tokens,
            'output_tokens': self.output_tokens,
            'cost_usd': round(self.cost_usd, 6),
        }
