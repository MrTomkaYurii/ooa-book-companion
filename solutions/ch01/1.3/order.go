// Exercise 1.3-3. The case fragment (figure 1.13) in Go 1.22+ following the "Go" column of table 1.22 (see 1.3.md).
//
//	go run solutions/ch01/1.3/order.go
//
// The output must match the reference of run_all.py for the six languages.
package main

import (
	"errors"
	"fmt"
	"slices"
)

// Money is a data type (DataType): a struct with unexported fields, passed by value;
// == compares the fields, so equality by value is given by the language.
type Money struct {
	minor int64
	currency  string
}

func UAH(minor int64) Money { return Money{minor, "UAH"} }

var ZERO = UAH(0)

var ErrCurrencies = errors.New("different currencies")

// A broken precondition is a second, error value (the Go idiom instead of an exception).
func (m Money) Plus(other Money) (Money, error) {
	if m.currency != other.currency {
		return Money{}, ErrCurrencies
	}
	return Money{m.minor + other.minor, m.currency}, nil
}

func (m Money) Minus(other Money) (Money, error) {
	return m.Plus(Money{-other.minor, other.currency})
}

func (m Money) Multiply(n int64) Money   { return Money{m.minor * n, m.currency} }
func (m Money) Share(percent int64) Money { return Money{m.minor * percent / 100, m.currency} }
func (m Money) String() string {
	return fmt.Sprintf("%d.%02d %s", m.minor/100, m.minor%100, m.currency)
}

// Enumeration: a named integer type and iota constants.
type OrderStatus int

const (
	Draft OrderStatus = iota
	Placed
	Paid
)

// Open hierarchy {incomplete}: an interface, realised without declaration (structural subtyping).
type DiscountRule interface {
	Discount(total Money) Money
}

type ThresholdDiscount struct {
	threshold    Money
	percent int64
}

func (o ThresholdDiscount) Discount(total Money) Money {
	if total.minor >= o.threshold.minor {
		return total.Share(o.percent)
	}
	return ZERO
}

type NoDiscount struct{}

func (NoDiscount) Discount(Money) Money { return ZERO }

// Closed hierarchy {complete, disjoint}: an interface with an unexported marker method.
// It can be implemented only in this package, so the set of variants is closed,
// but the compiler does NOT check the exhaustiveness of a type switch (the go-check-sumtype linter is needed).
//
//sumtype:decl
type Payment interface{ payment() }

type Card struct{ Mask string }
type Cash struct{}
type LoyaltyPoints struct{ Qty int }

func (Card) payment()  {}
func (Cash) payment() {}
func (LoyaltyPoints) payment()  {}

func Describe(p Payment) string {
	switch v := p.(type) {
	case Card:
		return "card " + v.Mask
	case Cash:
		return "cash to the courier"
	case LoyaltyPoints:
		return fmt.Sprintf("%d points", v.Qty)
	}
	panic(fmt.Sprintf("unknown payment method %T", p)) // exhaustiveness only at run time
}

func CanRefund(p Payment) bool { _, cash := p.(Cash); return !cash }

type Item struct {
	Name     string
	Price      Money
	Qty int64
}

// Order is a class with identity: unexported fields (package-level privacy);
// composition is a slice owned by the order; a copy is given outwards.
type Order struct {
	number   string
	items []Item
	status  OrderStatus
}

func NewOrder(number string) *Order {
	return &Order{number: number, status: Draft}
}

func (o *Order) Add(it Item) error {
	if o.status != Draft {
		return errors.New("the order has already been placed")
	}
	o.items = append(o.items, it)
	return nil
}

func (o *Order) Place() error {
	if len(o.items) == 0 {
		return errors.New("empty order")
	}
	o.status = Placed
	return nil
}

func (o *Order) Items() []Item { return slices.Clone(o.items) }

func (o *Order) Total() (Money, error) {
	s := ZERO
	for _, it := range o.items {
		var err error
		if s, err = s.Plus(it.Price.Multiply(it.Qty)); err != nil {
			return Money{}, err
		}
	}
	return s, nil
}

func (o *Order) AmountDue(rule DiscountRule) (Money, error) {
	s, err := o.Total()
	if err != nil {
		return Money{}, err
	}
	return s.Minus(rule.Discount(s))
}

func yesNo(b bool) string {
	if b {
		return "yes"
	}
	return "no"
}

func must(m Money, err error) Money { // for the demonstration scenario only
	if err != nil {
		panic(err)
	}
	return m
}

func main() {
	o := NewOrder("1024")
	_ = o.Add(Item{"Borshch", UAH(15000), 2})
	_ = o.Add(Item{"Pampushky", UAH(8500), 1})
	_ = o.Place()
	fmt.Println("Total:", must(o.Total()))
	fmt.Println("Amount due (threshold discount):", must(o.AmountDue(ThresholdDiscount{UAH(30000), 10})))
	fmt.Println("Amount due (no discount):", must(o.AmountDue(NoDiscount{})))
	if o.Add(Item{"Uzvar", UAH(4000), 1}) != nil {
		fmt.Println("Change after placing: rejected")
	} else {
		fmt.Println("Change after placing: allowed")
	}
	for _, p := range []Payment{Card{"**** 4242"}, Cash{}, LoyaltyPoints{500}} {
		fmt.Printf("%s | refund: %s\n", Describe(p), yesNo(CanRefund(p)))
	}
	fmt.Println("Money equal by value:", yesNo(UAH(100) == UAH(100)))
}
