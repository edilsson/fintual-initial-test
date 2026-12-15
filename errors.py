class RebalanceError(Exception):
    """Custom exception for rebalance errors."""


class InvalidAmountError(RebalanceError):
    """Raised when a holding has an amount value less than or equal to zero."""


class InvalidHoldingError(RebalanceError):
    """Raised when the total value of holdings is zero."""


class InvalidAllocationError(RebalanceError):
    """Raised when an allocation is non-positive or when the sum of allocations != 1."""


class InvalidPriceError(RebalanceError):
    """Raised when a stock price is non-positive or when a stock price is None."""
