// Section 1.3. A case-study fragment in C# 14 / .NET 10 (record, switch expression, encapsulation).
using System;
using System.Collections.Generic;

Order order = new("1024");
order.Add(new Item("Borshch", Money.Uah(15000), 2));
order.Add(new Item("Pampushky", Money.Uah(8500), 1));
order.Place();
Console.WriteLine($"Total: {order.Total()}");
Console.WriteLine($"Amount due (threshold discount): {order.AmountDue(new ThresholdDiscount(Money.Uah(30000), 10))}");
Console.WriteLine($"Amount due (no discount): {order.AmountDue(new NoDiscount())}");
try
{
    order.Add(new Item("Uzvar", Money.Uah(4000), 1));
    Console.WriteLine("Change after placing: allowed");
}
catch (InvalidOperationException)
{
    Console.WriteLine("Change after placing: rejected");
}
foreach (Payment p in new Payment[] { new Card("**** 4242"), new Cash(), new LoyaltyPoints(500) })
    Console.WriteLine($"{Payments.Describe(p)} | refund: {Payments.YesNo(Payments.Refundable(p))}");
Console.WriteLine($"Money equal by value: {Payments.YesNo(Money.Uah(100) == Money.Uah(100))}");

record Money(long Kopiykas, string Currency)                      // data type: == by value
{
    public static readonly Money Zero = new(0, "UAH");
    public static Money Uah(long kopiykas) => new(kopiykas, "UAH");
    public Money Plus(Money other) => other.Currency == Currency
        ? this with { Kopiykas = Kopiykas + other.Kopiykas }
        : throw new ArgumentException("different currencies");
    public Money Minus(Money other) => Plus(other with { Kopiykas = -other.Kopiykas });
    public Money Multiply(int n) => this with { Kopiykas = Kopiykas * n };
    public Money Share(int percent) => this with { Kopiykas = Kopiykas * percent / 100 };
    public override string ToString() => $"{Kopiykas / 100}.{Kopiykas % 100:00} {Currency}";
}

enum OrderStatus { Draft, Placed, Paid }

interface DiscountRule { Money Discount(Money total); }          // open hierarchy

record ThresholdDiscount(Money Threshold, int Percent) : DiscountRule
{
    public Money Discount(Money total) => total.Kopiykas >= Threshold.Kopiykas ? total.Share(Percent) : Money.Zero;
}

sealed class NoDiscount : DiscountRule
{
    public Money Discount(Money total) => Money.Zero;
}

abstract record Payment;                                         // "closedness" only by convention
sealed record Card(string Mask) : Payment;
sealed record Cash : Payment;
sealed record LoyaltyPoints(int Qty) : Payment;

static class Payments
{
    public static string Describe(Payment payment) => payment switch
    {
        Card k => $"card {k.Mask}",
        Cash => "cash to the courier",
        LoyaltyPoints b => $"{b.Qty} points",
        _ => throw new ArgumentOutOfRangeException(nameof(payment))   // exhaustiveness not checked
    };
    public static bool Refundable(Payment payment) => payment is not Cash;
    public static string YesNo(bool b) => b ? "yes" : "no";
}

record Item(string Name, Money Price, int Qty);

sealed class Order(string number)
{
    private readonly List<Item> items = new();
    public string Number { get; } = number;
    public OrderStatus Status { get; private set; } = OrderStatus.Draft;

    public void Add(Item it)
    {
        if (Status != OrderStatus.Draft) throw new InvalidOperationException("the order has already been placed");
        items.Add(it);
    }
    public void Place()
    {
        if (items.Count == 0) throw new InvalidOperationException("empty order");
        Status = OrderStatus.Placed;
    }
    public Money Total()
    {
        var s = Money.Zero;
        foreach (var it in items) s = s.Plus(it.Price.Multiply(it.Qty));
        return s;
    }
    public Money AmountDue(DiscountRule rule)
    {
        var s = Total();
        return s.Minus(rule.Discount(s));
    }
}
