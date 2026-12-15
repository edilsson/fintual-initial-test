# Portfolio Rebalancing Module

A small module that models a personal investment portfolio and recommends the buy/sell operations needed to bring current holdings in line with a target allocation.

## Problem

Given a portfolio of stock holdings and a target allocation, determine which stocks must be **sold** and which must be **bought** so the portfolio matches its target distribution.

## Model

The design separates three distinct concepts:

- **`Stock`**: a stock's identity plus its current price. The price is exposed through a method on `Stock`, as the brief requires. The current implementation is a stub; see *Price source* below.
- **`Holding`**: a position, meaning a `Stock` plus the number of shares owned. Amounts may be fractional but must be greater than 0.
- **`AllocatedStock`**: a target, meaning a `Stock` plus its desired weight in the portfolio, as a fraction (e.g. `0.65`).

`Portfolio` holds a list of holdings and a list of target allocations, and exposes `rebalance()`.

### Why `AllocatedStock` references a `Stock`

To price a target you don't own yet (buying a stock from zero), the rebalance needs a `Stock` instance to ask for the price. Because the allocation references a `Stock`, every price goes through `Stock.get_current_price()`.

## Rebalance logic

`rebalance()` **recommends** trades. It doesn't change the portfolio, so calling it twice gives the same result.

1. **Validate everything first** (see *Validation*). If anything is invalid, the whole rebalance is rejected with an error. No partial result is ever returned.
2. Compute `total_value`, the sum of every position's current value (price × amount).
3. For each holding whose stock **is** in the allocation, compare its current value with its target value (`allocation × total_value`):
   - equal within floating-point rounding (`math.isclose`) → no trade
   - overweight → sell the difference
   - underweight → buy the difference
4. For each holding whose stock is **not** in the allocation, treat the target as 0% and sell all of it.
5. For each allocation whose stock is **not** held, buy it from zero.

Trade sizes are returned as share quantities:

```python
{"sell": [(name, shares), ...], "buy": [(name, shares), ...]}
```

## Validation

All rules raise a subclass of `RebalanceError` (in `errors.py`), so a caller can catch one type or handle each rule separately.

| Rule | Checked | Error |
|---|---|---|
| Every allocation is greater than 0 (0, negative and `None` are rejected) | start of `rebalance()` | `InvalidAllocationError` |
| Allocations sum to 1.0, compared with `math.isclose` | start of `rebalance()` | `InvalidAllocationError` |
| Every stock in play, held or allocated, has a price, and that price is greater than 0 | start of `rebalance()`, before any value is computed | `InvalidPriceError` |
| The holdings have some value to redistribute; in practice this rejects an empty holdings list | `rebalance()`, after computing the total | `InvalidHoldingError` |
| A holding's amount is greater than 0 | when a `Holding` is created | `InvalidAmountError` |

**Why the checks live in `rebalance()`.** Earlier, `check_total_allocation()` existed but nothing called it, so a caller could skip it and get a wrong result without any warning. Now `rebalance()` runs every check itself. I considered putting the allocation rules in the constructor. I kept them in `rebalance()` because price checks have to run at rebalance time anyway: prices change, while the allocation doesn't. That way all portfolio-level checks sit in one place and run before any calculation. The amount rule is the exception: a negative or zero amount is invalid in any portfolio, so `Holding` rejects it as soon as it's created.

**Why the price check doesn't rely on the stub.** `get_current_price()` will be replaced by a real price source. If the check lived in the stub, it would disappear with it. Checking in `rebalance()` keeps the rule in place whatever the source is.

## Assumptions

These are deliberate decisions, not omissions.

- **Allocations must sum to 1.0.** A sum below 1.0 could mean "hold the rest as cash", but cash is out of scope, so the allocation is rejected rather than normalized.
- **A held stock that isn't in the allocation is sold off.** Its implicit target is 0%.
- **Fractional shares are allowed,** both in holdings and in the recommended trades. Nothing is rounded to whole shares.
- **Total value is fixed during a rebalance.** The method only redistributes existing value; it doesn't model adding new money. So a portfolio with nothing in it can't be rebalanced: there is no value to redistribute, and buying would need cash the model doesn't have.
- **Prices are stable during a rebalance.** Each price is read when it's checked and again when it's used. With a real price source they could differ; that's out of scope here.
- **Each stock appears at most once** in the holdings and at most once in the allocation. This is assumed, not enforced.
- **Values equal up to floating-point rounding count as on target.** Without this, a portfolio that's already balanced could get recommended trades of around 1e-16 shares.

## Applying a recommendation

`set_rebalance_changes(result)` applies a rebalance result to the portfolio's holdings. Positions sold down to zero are dropped, and the list the caller passed in isn't modified. The brief doesn't ask for it. It exists so the tests can check that a recommendation is complete: after applying it, a new rebalance recommends nothing.

## Price source

`Stock.get_current_price()` is a stub. In a real system the price would come from an external source, such as a market data feed or a database. For this exercise that source is stubbed: the brief only asks for the rebalance method. A stock the stub doesn't know returns `None`, and `rebalance()` rejects it.

## Running

```bash
python portfolio.py
```

This prints the recommendation for an example portfolio, or the error if the input is invalid.

## Testing

The tests use only the standard library (`unittest`), so nothing needs to be installed. From the project root, run:

```bash
python -m unittest test_portfolio.py -v
```

They're grouped by what they prove:

- **`TestRebalanceExample`**: the worked example: an underweight stock is bought, an overweight stock is sold, an allocated stock that isn't held is bought from zero, a held stock that isn't allocated is sold off, and the value sold equals the value bought.
- **`TestPortfolios`**: an already balanced portfolio gives no trades; a portfolio with no holdings, or with no allocation, is rejected.
- **`TestInvalidAllocations`**: a weight of 0, a negative weight, or `None` is rejected; weights that don't sum to 1.0 are rejected; weights that sum to 1.0 only up to rounding (`0.06 + 0.57 + 0.37`) are accepted.
- **`TestInvalidPrices`**: a missing price, a price of 0, and a negative price are rejected, both for a held stock and for a stock that's only allocated. Each combination runs as its own `subTest`.
- **`TestHolding`**: a zero, negative, or fractional negative amount is rejected.
- **`TestRebalanceRules`**: rules that must hold for any valid portfolio, not only one example:
  - rebalancing twice gives the same result, because `rebalance()` changes nothing
  - after applying the recommendation, a new rebalance recommends no trades; this runs over several portfolios, including full liquidation, buying from zero and uneven weights

All test portfolios are built inside each test; only `TestRebalanceExample` shares a fixture.

## LLM usage

Both attempts at this exercise used Claude, and both conversations are in `LLM_usage.md`:

1. **First attempt:** Claude Opus 4.8 on claude.ai, used to understand the domain and to review my code. This conversation is in Spanish.
2. **Second attempt, after Fintual's feedback:** Claude Code with Claude Opus 5.5, in English. At the start I decided that I'd write all the code and tests, and Claude would only review: run the tests, try inputs that break them, and point out problems without writing the fixes. Claude wrote the `.gitignore` and this README from the decisions made in that session, split the commits, and generated `LLM_usage.md`, all at my request.

`LLM_usage.md` was generated by Claude from the conversation logs.
