// Section 1.3. A case-study fragment in TypeScript (structural typing, discriminated union).
// Run: node order.ts (Node.js ≥ 22.18 strips type annotations); type check: tsc --noEmit --strict.

class Money {                                     // equality by value only via a method of one's own
  readonly kopiykas: number;
  readonly currency: string;
  constructor(kopiykas: number, currency: string = "UAH") {
    this.kopiykas = kopiykas;
    this.currency = currency;
    Object.freeze(this);
  }
  plus(other: Money): Money {
    if (other.currency !== this.currency) throw new Error("different currencies");
    return new Money(this.kopiykas + other.kopiykas, this.currency);
  }
  minus(other: Money): Money { return this.plus(new Money(-other.kopiykas, other.currency)); }
  multiply(n: number): Money { return new Money(this.kopiykas * n, this.currency); }
  share(percent: number): Money { return new Money(Math.trunc(this.kopiykas * percent / 100), this.currency); }
  equals(other: Money): boolean { return this.kopiykas === other.kopiykas && this.currency === other.currency; }
  toString(): string {
    return `${Math.trunc(this.kopiykas / 100)}.${String(this.kopiykas % 100).padStart(2, "0")} ${this.currency}`;
  }
}
const ZERO = new Money(0);

const OrderStatus = { DRAFT: "draft", PLACED: "placed", PAID: "paid" } as const;
type OrderStatus = (typeof OrderStatus)[keyof typeof OrderStatus];

interface DiscountRule { discount(total: Money): Money; }     // open hierarchy, structural

class ThresholdDiscount implements DiscountRule {
  readonly threshold: Money;
  readonly percent: number;
  constructor(threshold: Money, percent: number) { this.threshold = threshold; this.percent = percent; }
  discount(total: Money): Money {
    return total.kopiykas >= this.threshold.kopiykas ? total.share(this.percent) : ZERO;
  }
}
const noDiscount: DiscountRule = { discount: () => ZERO };   // an object without a class is also a subtype

type Payment =                                    // closed hierarchy: a discriminated union
  | { kind: "card"; mask: string }
  | { kind: "cash" }
  | { kind: "points"; qty: number };

function describe(payment: Payment): string {
  switch (payment.kind) {
    case "card": return `card ${payment.mask}`;
    case "cash": return "cash to the courier";
    case "points": return `${payment.qty} points`;
    default: { const completeness: never = payment; return completeness; }   // exhaustiveness check
  }
}
const canRefund = (payment: Payment): boolean => payment.kind !== "cash";

interface Item { readonly name: string; readonly price: Money; readonly qty: number; }

class Order {
  readonly #number: string;
  #items: Item[] = [];
  #status: OrderStatus = OrderStatus.DRAFT;
  constructor(number: string) { this.#number = number; }
  add(it: Item): void {
    if (this.#status !== OrderStatus.DRAFT) throw new Error("the order has already been placed");
    this.#items.push(it);
  }
  place(): void {
    if (this.#items.length === 0) throw new Error("empty order");
    this.#status = OrderStatus.PLACED;
  }
  total(): Money {
    return this.#items.reduce((s, it) => s.plus(it.price.multiply(it.qty)), ZERO);
  }
  amountDue(rule: DiscountRule): Money {
    const s = this.total();
    return s.minus(rule.discount(s));
  }
}

const yesNo = (b: boolean): string => (b ? "yes" : "no");
const order = new Order("1024");
order.add({ name: "Borshch", price: new Money(15000), qty: 2 });
order.add({ name: "Pampushky", price: new Money(8500), qty: 1 });
order.place();
console.log(`Total: ${order.total()}`);
console.log(`Amount due (threshold discount): ${order.amountDue(new ThresholdDiscount(new Money(30000), 10))}`);
console.log(`Amount due (no discount): ${order.amountDue(noDiscount)}`);
try {
  order.add({ name: "Uzvar", price: new Money(4000), qty: 1 });
  console.log("Change after placing: allowed");
} catch {
  console.log("Change after placing: rejected");
}
const payments: Payment[] = [{ kind: "card", mask: "**** 4242" }, { kind: "cash" }, { kind: "points", qty: 500 }];
for (const p of payments) console.log(`${describe(p)} | refund: ${yesNo(canRefund(p))}`);
console.log(`Money equal by value: ${yesNo(new Money(100).equals(new Money(100)))}`);
