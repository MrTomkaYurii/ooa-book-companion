// Section 1.3. Parametric polymorphism in Rust: trait bounds; monomorphization.
#![allow(non_snake_case, mixed_script_confusables, uncommon_codepoints)]
use std::collections::BTreeMap;

trait Identifiable { fn id(&self) -> &str; }

struct Courier { id: String, name: String }
struct Merchant { id: String, name: String }
impl Identifiable for Courier { fn id(&self) -> &str { &self.id } }
impl Identifiable for Merchant { fn id(&self) -> &str { &self.id } }

struct Repository<T: Identifiable> { records: BTreeMap<String, T> }   // template with bound T

impl<T: Identifiable> Repository<T> {
    fn new_() -> Self { Repository { records: BTreeMap::new() } }
    fn save(&mut self, obj: T) { self.records.insert(obj.id().to_string(), obj); }
    fn find(&self, id: &str) -> Option<&T> { self.records.get(id) }
}

fn main() {
    let mut couriers: Repository<Courier> = Repository::new_();   // a separate copy of the code for Courier
    couriers.save(Courier { id: "k-1".into(), name: "Olena".into() });
    let mut merchants: Repository<Merchant> = Repository::new_(); // and a separate one for Merchant
    merchants.save(Merchant { id: "p-1".into(), name: "Varenychka".into() });
    println!("{}", couriers.find("k-1").map(|k| k.name.as_str()).unwrap_or("—"));
    println!("Merchants: {}, first: {}", merchants.records.len(), merchants.find("p-1").map(|it| it.name.as_str()).unwrap_or("—"));
}
