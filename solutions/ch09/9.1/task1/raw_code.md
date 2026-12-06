```python
def accrued(total):
    return total // 20

def max_redeem(balance, total):
    max_by_total = total * 0.3
    return min(balance, int(max_by_total))

def redeem(balance, total, points):
    if points < 0:
        raise ValueError("Points cannot be negative.")
    if points > balance:
        raise ValueError("Cannot redeem more points than available in the balance.")
    max_redeemable = max_redeem(balance, total)
    if points > max_redeemable:
        raise ValueError("Cannot redeem more points than allowed by the order total.")
    new_balance = balance - points
    amount_to_pay = total - points
    return new_balance, amount_to_pay

def cancel(balance, redeemed):
    return balance + redeemed
```
