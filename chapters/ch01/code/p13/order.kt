// Section 1.3. A case-study fragment in Kotlin 2.4 (data class, sealed interface, when).

data class Money(val kopiykas: Long, val currency: String = "UAH") {   // equals/hashCode/copy
    operator fun plus(other: Money): Money {
        require(other.currency == currency) { "different currencies" }
        return copy(kopiykas = kopiykas + other.kopiykas)
    }
    operator fun minus(other: Money): Money = this + other.copy(kopiykas = -other.kopiykas)
    operator fun times(n: Int): Money = copy(kopiykas = kopiykas * n)
    fun share(percent: Int): Money = copy(kopiykas = kopiykas * percent / 100)
    override fun toString(): String = "%d.%02d %s".format(kopiykas / 100, kopiykas % 100, currency)

    companion object { val ZERO = Money(0) }
}

enum class OrderStatus { DRAFT, PLACED, PAID }

fun interface DiscountRule { fun discount(total: Money): Money }      // open hierarchy

data class ThresholdDiscount(val threshold: Money, val percent: Int) : DiscountRule {
    override fun discount(total: Money) = if (total.kopiykas >= threshold.kopiykas) total.share(percent) else Money.ZERO
}

object NoDiscount : DiscountRule {                                   // a language-level singleton
    override fun discount(total: Money) = Money.ZERO
}

sealed interface Payment                                              // closed hierarchy
data class Card(val mask: String) : Payment
data object Cash : Payment
data class LoyaltyPoints(val qty: Int) : Payment

fun describe(payment: Payment): String = when (payment) {                  // exhaustiveness is checked
    is Card -> "card ${payment.mask}"
    Cash -> "cash to the courier"
    is LoyaltyPoints -> "${payment.qty} points"
}

fun canRefund(payment: Payment) = payment !is Cash

data class Item(val name: String, val price: Money, val qty: Int)

class Order(val number: String) {
    private val items = mutableListOf<Item>()
    var status = OrderStatus.DRAFT
        private set

    fun add(it: Item) {
        check(status == OrderStatus.DRAFT) { "the order has already been placed" }
        items += it
    }
    fun place() {
        check(items.isNotEmpty()) { "empty order" }
        status = OrderStatus.PLACED
    }
    fun total(): Money = items.fold(Money.ZERO) { s, it -> s + it.price * it.qty }
    fun amountDue(rule: DiscountRule): Money = total().let { s -> s - rule.discount(s) }
}

fun yesNo(b: Boolean) = if (b) "yes" else "no"

fun main() {
    val order = Order("1024")
    order.add(Item("Borshch", Money(15000), 2))
    order.add(Item("Pampushky", Money(8500), 1))
    order.place()
    println("Total: ${order.total()}")
    println("Amount due (threshold discount): ${order.amountDue(ThresholdDiscount(Money(30000), 10))}")
    println("Amount due (no discount): ${order.amountDue(NoDiscount)}")
    try {
        order.add(Item("Uzvar", Money(4000), 1))
        println("Change after placing: allowed")
    } catch (e: IllegalStateException) {
        println("Change after placing: rejected")
    }
    for (p in listOf(Card("**** 4242"), Cash, LoyaltyPoints(500)))
        println("${describe(p)} | refund: ${yesNo(canRefund(p))}")
    println("Money equal by value: ${yesNo(Money(100) == Money(100))}")
}
