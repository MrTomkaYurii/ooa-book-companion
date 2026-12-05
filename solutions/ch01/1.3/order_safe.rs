// Exercise 1.3-6. Two ways to remove `.unwrap()` from `total`/`amount_due` of the order.rs implementation (1.3.5).
//   Solution A — pass the error to the client: `Result<Money, MoneyError>` and the `?` operator.
//   Solution B — a type `Hryvnia`, in which the "different currencies" error is impossible by construction: total operations.
// The discussion is in solutions/ch01/1.3.md.
#![allow(non_snake_case, mixed_script_confusables, uncommon_codepoints, dead_code)]

// ---------- Solution A: Result ----------
mod solution_a {
    use std::fmt;

    #[derive(Debug, Clone, PartialEq, Eq)]
    pub enum MoneyError { CurrencyMismatch { left: String, right: String } }

    #[derive(Debug, Clone, PartialEq, Eq)]
    pub struct Money { minor: i64, currency: String }

    impl Money {
        pub fn of(minor: i64, currency: &str) -> Self { Money { minor, currency: currency.into() } }
        pub fn uah(minor: i64) -> Self { Money::of(minor, "UAH") }
        pub fn plus(&self, other: &Money) -> Result<Money, MoneyError> {
            if other.currency != self.currency {
                return Err(MoneyError::CurrencyMismatch { left: self.currency.clone(), right: other.currency.clone() });
            }
            Ok(Money { minor: self.minor + other.minor, currency: self.currency.clone() })
        }
        pub fn minus(&self, other: &Money) -> Result<Money, MoneyError> {
            self.plus(&Money { minor: -other.minor, currency: other.currency.clone() })
        }
        pub fn multiply(&self, n: i64) -> Money { Money { minor: self.minor * n, ..self.clone() } }
        pub fn share(&self, pct: i64) -> Money { Money { minor: self.minor * pct / 100, ..self.clone() } }
        pub fn minor(&self) -> i64 { self.minor }
    }
    impl fmt::Display for Money {
        fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
            write!(f, "{}.{:02} {}", self.minor / 100, self.minor % 100, self.currency)
        }
    }

    pub trait DiscountRule { fn discount(&self, total: &Money) -> Money; }
    pub struct ThresholdDiscount { pub threshold: Money, pub percent: i64 }
    impl DiscountRule for ThresholdDiscount {
        fn discount(&self, s: &Money) -> Money {
            if s.minor() >= self.threshold.minor() { s.share(self.percent) } else { Money::uah(0) }
        }
    }
    pub struct NoDiscount;
    impl DiscountRule for NoDiscount { fn discount(&self, _: &Money) -> Money { Money::uah(0) } }

    pub struct Item { pub price: Money, pub qty: i64 }
    pub struct Order { items: Vec<Item> }
    impl Order {
        pub fn new() -> Self { Order { items: Vec::new() } }
        pub fn add(&mut self, it: Item) { self.items.push(it) }
        // The signature says honestly that the total may not exist (items in different currencies).
        pub fn total(&self) -> Result<Money, MoneyError> {
            self.items.iter().try_fold(Money::uah(0), |s, it| s.plus(&it.price.multiply(it.qty)))
        }
        pub fn amount_due(&self, rule: &dyn DiscountRule) -> Result<Money, MoneyError> {
            let s = self.total()?;
            s.minus(&rule.discount(&s))
        }
    }
}

// ---------- Solution B: a separate type for hryvnia amounts ----------
mod solution_b {
    use std::fmt;
    use std::ops::{Add, Mul, Sub};

    #[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Default)]
    pub struct Hryvnia(i64);                         // kopiykas; the currency is part of the TYPE, not of the value

    impl Hryvnia {
        pub const ZERO: Hryvnia = Hryvnia(0);
        pub fn from_minor(k: i64) -> Self { Hryvnia(k) }
        pub fn share(self, percent: i64) -> Self { Hryvnia(self.0 * percent / 100) }
    }
    impl Add for Hryvnia { type Output = Hryvnia; fn add(self, i: Hryvnia) -> Hryvnia { Hryvnia(self.0 + i.0) } }
    impl Sub for Hryvnia { type Output = Hryvnia; fn sub(self, i: Hryvnia) -> Hryvnia { Hryvnia(self.0 - i.0) } }
    impl Mul<i64> for Hryvnia { type Output = Hryvnia; fn mul(self, n: i64) -> Hryvnia { Hryvnia(self.0 * n) } }
    impl fmt::Display for Hryvnia {
        fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result { write!(f, "{}.{:02} UAH", self.0 / 100, self.0 % 100) }
    }

    pub trait DiscountRule { fn discount(&self, total: Hryvnia) -> Hryvnia; }
    pub struct ThresholdDiscount { pub threshold: Hryvnia, pub percent: i64 }
    impl DiscountRule for ThresholdDiscount {
        fn discount(&self, s: Hryvnia) -> Hryvnia { if s >= self.threshold { s.share(self.percent) } else { Hryvnia::ZERO } }
    }
    pub struct NoDiscount;
    impl DiscountRule for NoDiscount { fn discount(&self, _: Hryvnia) -> Hryvnia { Hryvnia::ZERO } }

    pub struct Item { pub price: Hryvnia, pub qty: i64 }
    pub struct Order { items: Vec<Item> }
    impl Order {
        pub fn new() -> Self { Order { items: Vec::new() } }
        pub fn add(&mut self, it: Item) { self.items.push(it) }
        // Total operations: no Result and no unwrap.
        pub fn total(&self) -> Hryvnia { self.items.iter().map(|it| it.price * it.qty).fold(Hryvnia::ZERO, Add::add) }
        pub fn amount_due(&self, rule: &dyn DiscountRule) -> Hryvnia { let s = self.total(); s - rule.discount(s) }
    }
}

fn main() -> Result<(), solution_a::MoneyError> {
    use solution_a as a;
    let mut o = a::Order::new();
    o.add(a::Item { price: a::Money::uah(15000), qty: 2 });
    o.add(a::Item { price: a::Money::uah(8500), qty: 1 });
    println!("A  Total: {}", o.total()?);
    println!("A  Amount due (threshold discount): {}", o.amount_due(&a::ThresholdDiscount { threshold: a::Money::uah(30000), percent: 10 })?);
    println!("A  Amount due (no discount): {}", o.amount_due(&a::NoDiscount)?);
    o.add(a::Item { price: a::Money::of(500, "EUR"), qty: 1 });
    match o.amount_due(&a::NoDiscount) {
        Ok(s) => println!("A  Mixed currencies: {s}"),
        Err(e) => println!("A  Mixed currencies: the error is passed to the client without crashing: {e:?}"),
    }

    use solution_b as b;
    let mut o = b::Order::new();
    o.add(b::Item { price: b::Hryvnia::from_minor(15000), qty: 2 });
    o.add(b::Item { price: b::Hryvnia::from_minor(8500), qty: 1 });
    println!("B  Total: {}", o.total());
    println!("B  Amount due (threshold discount): {}", o.amount_due(&b::ThresholdDiscount { threshold: b::Hryvnia::from_minor(30000), percent: 10 }));
    println!("B  Amount due (no discount): {}", o.amount_due(&b::NoDiscount));
    println!("B  Mixed currencies: cannot be expressed — an item in EUR does not have the type Hryvnia (compile error E0308)");
    Ok(())
}
