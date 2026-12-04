// Section 1.3. A case-study fragment in Rust 2021 (struct + impl, trait, enum, match, module privacy).
#![allow(non_snake_case, mixed_script_confusables, uncommon_codepoints)]
use std::fmt;

#[derive(Debug, Clone, PartialEq, Eq)]           // equality by value is a derived implementation
pub struct Money {
    kopiykas: i64,
    currency: String,
}

impl Money {
    pub fn uah(kopiykas: i64) -> Self { Money { kopiykas, currency: "UAH".to_string() } }
    pub fn zero() -> Self { Money::uah(0) }
    pub fn plus(&self, other: &Money) -> Result<Money, String> {
        if other.currency != self.currency { return Err("different currencies".into()); }
        Ok(Money { kopiykas: self.kopiykas + other.kopiykas, currency: self.currency.clone() })
    }
    pub fn minus(&self, other: &Money) -> Result<Money, String> {
        self.plus(&Money { kopiykas: -other.kopiykas, currency: other.currency.clone() })
    }
    pub fn multiply(&self, n: i64) -> Money { Money { kopiykas: self.kopiykas * n, ..self.clone() } }
    pub fn share(&self, percent: i64) -> Money { Money { kopiykas: self.kopiykas * percent / 100, ..self.clone() } }
}

impl fmt::Display for Money {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "{}.{:02} {}", self.kopiykas / 100, self.kopiykas % 100, self.currency)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OrderStatus { Draft, Placed, Paid }

pub trait DiscountRule { fn discount(&self, total: &Money) -> Money; }   // open hierarchy

pub struct ThresholdDiscount { threshold: Money, percent: i64 }
impl DiscountRule for ThresholdDiscount {
    fn discount(&self, total: &Money) -> Money {
        if total.kopiykas >= self.threshold.kopiykas { total.share(self.percent) } else { Money::zero() }
    }
}

pub struct NoDiscount;
impl DiscountRule for NoDiscount {
    fn discount(&self, _total: &Money) -> Money { Money::zero() }
}

pub enum Payment {                                 // closed hierarchy: an algebraic sum type
    Card { mask: String },
    Cash,
    LoyaltyPoints { qty: u32 },
}

impl Payment {
    pub fn describe(&self) -> String {
        match self {                              // the compiler demands exhaustiveness
            Payment::Card { mask } => format!("card {mask}"),
            Payment::Cash => "cash to the courier".to_string(),
            Payment::LoyaltyPoints { qty } => format!("{qty} points"),
        }
    }
    pub fn can_refund(&self) -> bool { !matches!(self, Payment::Cash) }
}

pub struct Item { name: String, price: Money, qty: i64 }

pub struct Order {                           // fields are private to other modules
    number: String,
    items: Vec<Item>,                        // composition: the vector owns the items
    status: OrderStatus,
}

impl Order {
    pub fn new_(number: &str) -> Self {
        Order { number: number.to_string(), items: Vec::new(), status: OrderStatus::Draft }
    }
    pub fn add(&mut self, it: Item) -> Result<(), String> {
        if self.status != OrderStatus::Draft { return Err("the order has already been placed".into()); }
        self.items.push(it);
        Ok(())
    }
    pub fn place(&mut self) -> Result<(), String> {
        if self.items.is_empty() { return Err("empty order".into()); }
        self.status = OrderStatus::Placed;
        Ok(())
    }
    pub fn total(&self) -> Money {
        self.items.iter().fold(Money::zero(), |s, it| s.plus(&it.price.multiply(it.qty)).unwrap())
    }
    pub fn amount_due(&self, rule: &dyn DiscountRule) -> Money {
        let s = self.total();
        s.minus(&rule.discount(&s)).unwrap()
    }
}

fn yes_no(b: bool) -> &'static str { if b { "yes" } else { "no" } }

fn main() {
    let mut order = Order::new_("1024");
    order.add(Item { name: "Borshch".into(), price: Money::uah(15000), qty: 2 }).unwrap();
    order.add(Item { name: "Pampushky".into(), price: Money::uah(8500), qty: 1 }).unwrap();
    order.place().unwrap();
    println!("Total: {}", order.total());
    println!("Amount due (threshold discount): {}", order.amount_due(&ThresholdDiscount { threshold: Money::uah(30000), percent: 10 }));
    println!("Amount due (no discount): {}", order.amount_due(&NoDiscount));
    match order.add(Item { name: "Uzvar".into(), price: Money::uah(4000), qty: 1 }) {
        Ok(()) => println!("Change after placing: allowed"),
        Err(_) => println!("Change after placing: rejected"),
    }
    for p in [Payment::Card { mask: "**** 4242".into() }, Payment::Cash, Payment::LoyaltyPoints { qty: 500 }] {
        println!("{} | refund: {}", p.describe(), yes_no(p.can_refund()));
    }
    println!("Money equal by value: {}", yes_no(Money::uah(100) == Money::uah(100)));
}
