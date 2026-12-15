import unittest
from unittest.mock import patch

from errors import (
    InvalidAllocationError,
    InvalidAmountError,
    InvalidHoldingError,
    InvalidPriceError,
)
from portfolio import AllocatedStock, Holding, Portfolio, Stock, declare_example_case


class TestRebalanceExample(unittest.TestCase):
    """Each test pins down one of the rebalance decisions documented in the README."""

    def setUp(self) -> None:
        # Example case: AAPL 27066 (25.04%), GOOGL 64666 (59.83%), MSFT 16350 (15.13%)
        # Total value: 108082. Target: AAPL 0.65, GOOGL 0.25, NVDA 0.1
        self.result = declare_example_case().rebalance()
        self.sell = dict(self.result["sell"])
        self.buy = dict(self.result["buy"])

    def test_underweight_stock_is_bought(self):
        # AAPL target: 0.65 * 108082 = 70253.3 -> buy (70253.3 - 27066) / 347
        self.assertNotIn("AAPL", self.sell)
        self.assertAlmostEqual(self.buy["AAPL"], (70253.3 - 27066) / 347)

    def test_overweight_stock_is_sold(self):
        # GOOGL target: 0.25 * 108082 = 27020.5 -> sell (64666 - 27020.5) / 217
        self.assertNotIn("GOOGL", self.buy)
        self.assertAlmostEqual(self.sell["GOOGL"], (64666 - 27020.5) / 217)

    def test_allocated_stock_not_held_is_bought_from_zero(self):
        # NVDA target: 0.1 * 108082 = 10808.2 -> buy 10808.2 / 1266
        self.assertNotIn("NVDA", self.sell)
        self.assertAlmostEqual(self.buy["NVDA"], 10808.2 / 1266)

    def test_held_stock_not_allocated_is_fully_liquidated(self):
        self.assertNotIn("MSFT", self.buy)
        self.assertEqual(self.sell["MSFT"], 150)

    def test_total_value_is_preserved(self):
        prices = {"AAPL": 347, "GOOGL": 217, "MSFT": 109, "NVDA": 1266}
        sold = sum(prices[name] * shares for name, shares in self.result["sell"])
        bought = sum(prices[name] * shares for name, shares in self.result["buy"])
        self.assertAlmostEqual(sold, bought)


class TestPortfolios(unittest.TestCase):
    """Test cases for portfolios that should raise errors or empty results."""

    def test_balanced_portfolio_has_no_operations(self):
        # 217 AAPL * 347 == 347 GOOGL * 217, so a 50/50 target is already met
        aapl, googl = Stock("AAPL"), Stock("GOOGL")
        portfolio = Portfolio(
            [Holding(aapl, 217), Holding(googl, 347)],
            [AllocatedStock(aapl, 0.5), AllocatedStock(googl, 0.5)],
        )
        self.assertEqual(portfolio.rebalance(), {"sell": [], "buy": []})

    def test_portfolio_with_no_holdings_but_allocated_stocks(self):
        # A portfolio with allocated stocks but no holdings should raise an error.
        aapl, googl = Stock("AAPL"), Stock("GOOGL")
        portfolio = Portfolio(
            [],
            [AllocatedStock(aapl, 0.6), AllocatedStock(googl, 0.4)],
        )
        with self.assertRaises(InvalidHoldingError):
            portfolio.rebalance()

    def test_portfolio_with_holdings_but_no_allocated_stocks(self):
        # A portfolio with holdings but no allocated stocks should raise an error.
        aapl, googl = Stock("AAPL"), Stock("GOOGL")
        portfolio = Portfolio(
            [Holding(aapl, 10), Holding(googl, 5)],
            [],
        )
        with self.assertRaises(InvalidAllocationError):
            portfolio.rebalance()


class TestInvalidAllocations(unittest.TestCase):
    def test_allocation_with_float_rounding_is_accepted(self):
        # 0.06 + 0.57 + 0.37 == 0.9999999999999999 in floating point
        aapl, googl, msft = Stock("AAPL"), Stock("GOOGL"), Stock("MSFT")
        portfolio = Portfolio(
            [Holding(aapl, 10)],
            [
                AllocatedStock(aapl, 0.06),
                AllocatedStock(googl, 0.57),
                AllocatedStock(msft, 0.37),
            ],
        )
        portfolio.rebalance()

    def test_allocation_not_summing_to_one_is_rejected(self):
        aapl, googl = Stock("AAPL"), Stock("GOOGL")
        portfolio = Portfolio(
            [Holding(aapl, 10)],
            [AllocatedStock(aapl, 0.5), AllocatedStock(googl, 0.4)],
        )
        with self.assertRaises(InvalidAllocationError):
            portfolio.rebalance()

    def test_allocation_with_invalid_value_is_rejected(self):
        aapl, googl = Stock("AAPL"), Stock("GOOGL")
        for invalid_allocation in (-0.5, 0, None):
            with self.subTest(allocation=invalid_allocation):
                portfolio = Portfolio(
                    [Holding(aapl, 10)],
                    [
                        AllocatedStock(aapl, 1.5),
                        AllocatedStock(googl, invalid_allocation),
                    ],
                )
                with self.assertRaises(InvalidAllocationError):
                    portfolio.rebalance()


class TestInvalidPrices(unittest.TestCase):
    def test_stock_with_invalid_price_is_rejected(self):
        aapl, googl = Stock("AAPL"), Stock("GOOGL")
        for invalid_price in (-1, 0, None):
            for position in ("holding", "allocated"):
                with self.subTest(price=invalid_price, position=position):
                    if position == "holding":
                        portfolio = Portfolio(
                            [Holding(aapl, 10), Holding(googl, 10)],
                            [AllocatedStock(aapl, 1.0)],
                        )
                    else:
                        portfolio = Portfolio(
                            [Holding(aapl, 10)],
                            [AllocatedStock(aapl, 0.5), AllocatedStock(googl, 0.5)],
                        )
                    with (
                        patch.object(
                            Stock,
                            "get_current_price",
                            lambda self: invalid_price if self.name == "GOOGL" else 1,
                        ),
                        self.assertRaises(InvalidPriceError),
                    ):
                        portfolio.rebalance()


class TestHolding(unittest.TestCase):
    def test_non_positive_amount_is_rejected(self):
        aapl = Stock("AAPL")
        for val in (-10, 0, -0.5):
            with self.subTest(value=val):
                with self.assertRaises(InvalidAmountError):
                    Holding(aapl, val)


class TestRebalanceRules(unittest.TestCase):
    def test_rebalance_applied_twice_results_in_same_operations(self):
        # Rebalancing a portfolio twice should give same results if no external changes occur.
        aapl, googl = Stock("AAPL"), Stock("GOOGL")
        portfolio = Portfolio(
            [Holding(aapl, 100), Holding(googl, 50)],
            [AllocatedStock(aapl, 0.6), AllocatedStock(googl, 0.4)],
        )
        result1 = portfolio.rebalance()  # First rebalance
        result2 = portfolio.rebalance()  # Second rebalance
        self.assertEqual(result1, result2)

    def test_rebalance_after_applying_changes_results_in_no_operations(self):
        # After applying rebalance changes, rebalancing again should result in no operations.
        aapl, googl, nvda, msft = (
            Stock("AAPL"),
            Stock("GOOGL"),
            Stock("NVDA"),
            Stock("MSFT"),
        )
        portfolios = {
            "portfolio1": Portfolio(
                [Holding(aapl, 100), Holding(googl, 50)],
                [AllocatedStock(aapl, 0.6), AllocatedStock(googl, 0.4)],
            ),
            "portfolio2": Portfolio(
                [Holding(aapl, 30.5)],
                [AllocatedStock(aapl, 0.6), AllocatedStock(googl, 0.4)],
            ),
            "portfolio3": Portfolio(
                [Holding(aapl, 100), Holding(googl, 50)],
                [AllocatedStock(googl, 1)],
            ),
            "portfolio4": Portfolio(
                [Holding(aapl, 100), Holding(googl, 50)],
                [AllocatedStock(nvda, 0.66), AllocatedStock(msft, 0.34)],
            ),
            "portfolio5": Portfolio(
                [Holding(aapl, 7), Holding(googl, 3), Holding(msft, 11)],
                [
                    AllocatedStock(aapl, 0.06),
                    AllocatedStock(googl, 0.57),
                    AllocatedStock(msft, 0.37),
                ],
            ),
        }
        for port_key in portfolios:
            with self.subTest(name=port_key):
                rebalance_result = portfolios[port_key].rebalance()
                portfolios[port_key].set_rebalance_changes(rebalance_result)
                self.assertEqual(
                    portfolios[port_key].rebalance(),
                    {"sell": [], "buy": []},
                )


if __name__ == "__main__":
    unittest.main()
