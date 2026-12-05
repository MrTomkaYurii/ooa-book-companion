// Exercise 1.1-3. The object version (listing 1.2) in a language without classes — Rust.
// The DiscountRule abstraction -> a trait; the Money value object -> a Copy struct with overloaded operators;
// the Order entity -> a struct with a private item field and methods in an impl block.
use std::ops::{Add, Sub};

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
enum Currency { UAH }

// Value object: immutable, compared by value, copied; minor units instead of Decimal.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Money { minor: i64, currency: Currency }

impl Money {
    fn uah(total: i64) -> Self { Money { minor: total * 100, currency: Currency::UAH } }
    fn zero() -> Self { Money { minor: 0, currency: Currency::UAH } }
    fn multiply_ratio(self, num: i64, den: i64) -> Self {
        Money { minor: self.minor * num / den, currency: self.currency }
    }
}

impl Add for Money {
    type Output = Money;
    fn add(self, other: Money) -> Money {
        assert_eq!(self.currency, other.currency, "Cannot add amounts in different currencies");
        Money { minor: self.minor + other.minor, currency: self.currency }
    }
}

impl Sub for Money {
    type Output = Money;
    fn sub(self, other: Money) -> Money {
        assert_eq!(self.currency, other.currency, "Cannot subtract amounts in different currencies");
        Money { minor: self.minor - other.minor, currency: self.currency }
    }
}

struct OrderItem { price: Money, qty: i64 }

impl OrderItem {
    fn subtotal(&self) -> Money { Money { minor: self.price.minor * self.qty, currency: self.price.currency } }
}

// The "what, not how" abstraction: a trait instead of an abstract class.
trait DiscountRule { fn discount(&self, total: Money) -> Money; }

struct ThresholdDiscount { threshold: Money, percent: i64 }
impl DiscountRule for ThresholdDiscount {
    fn discount(&self, total: Money) -> Money {
        if total.minor >= self.threshold.minor { total.multiply_ratio(self.percent, 100) } else { Money::zero() }
    }
}

struct NoDiscount;
impl DiscountRule for NoDiscount { fn discount(&self, _: Money) -> Money { Money::zero() } }

// Entity: the item field is private to the module and changes only through add(), which guards the invariant.
struct Order { number: String, pickup: bool, items: Vec<OrderItem> }

impl Order {
    fn new(number: &str, pickup: bool) -> Self { Order { number: number.into(), pickup, items: vec![] } }
    fn add(&mut self, item: OrderItem) -> Result<(), String> {
        if item.qty <= 0 { return Err("Quantity must be positive".into()); }
        self.items.push(item);
        Ok(())
    }
    fn total(&self) -> Money { self.items.iter().fold(Money::zero(), |a, it| a + it.subtotal()) }
    // Dynamic dispatch through &dyn — the counterpart of the polymorphic call in Python.
    fn amount_due(&self, rule: &dyn DiscountRule, delivery: Money, threshold: Money) -> Money {
        let after_discount = self.total() - rule.discount(self.total());
        if self.pickup || after_discount.minor >= threshold.minor { after_discount } else { after_discount + delivery }
    }
}

fn main() {
    let data: [(&str, Vec<(i64, i64)>, bool); 3] = [
        ("1024", vec![(150, 2), (85, 1)], false),
        ("1025", vec![(160, 3), (85, 2)], false),
        ("1026", vec![(120, 2)], true),
    ];
    let rule = ThresholdDiscount { threshold: Money::uah(500), percent: 10 };
    for (number, items, pickup) in data.iter() {
        let mut order = Order::new(number, *pickup);
        for (price, q) in items { order.add(OrderItem { price: Money::uah(*price), qty: *q }).unwrap(); }
        let r = order.amount_due(&rule, Money::uah(49), Money::uah(500));
        println!("{}: amount due {}.{:02} UAH (without discount: {})", order.number, r.minor / 100, r.minor % 100,
                 order.amount_due(&NoDiscount, Money::uah(49), Money::uah(500)).minor / 100);
    }
}
