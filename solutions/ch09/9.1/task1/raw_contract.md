```plantuml
operation placeOrder(customer : Customer, merchant : Merchant, items : Sequence(Tuple(product : Product, qty : Integer)), address : Address, paymentMethod : PaymentMethod, pointsToRedeem : Integer) : Order
  use case: UC1, steps 3–5
  requirements: SR-01, SR-02, SR-03
  actor: Customer
  changes: Order, OrderItem, Delivery, Customer
  event: place
  pre R1_notEmpty: items->notEmpty()
  pre R2_oneMerchant: items->forAll(e | e.product.merchant = merchant)
  pre R3_positiveQty: items->forAll(e | e.qty > 0)
  pre R4_minOrder: items->collect(e | e.product.price.total * e.qty)->sum() >= merchant.minOrder.total
  pre R5_validPoints: pointsToRedeem >= 0 and pointsToRedeem <= customer.pointsBalance
  pre R6_pointsLimit: pointsToRedeem <= (items->collect(e | e.product.price.total * e.qty)->sum() * 0.3)
  effect:
    create o : Order
    set o.number := newNumber()
    set o.code := newCode()
    set o.createdAt := now()
    set o.paymentMethod := paymentMethod
    set o.status := OrderStatus::created
    link o.customer := customer
    link o.merchant := merchant
    for e in items:
      create i : OrderItem
      set i.qty := e.qty
      set i.price := e.product.price
      link i.product := e.product
      link o.items += i
    create d : Delivery
    set d.address := address
    set d.plannedTime := inMinutes(45)
    link o.delivery := d
    set o.pointsRedeemed := pointsToRedeem
    set customer.pointsBalance := customer.pointsBalance - pointsToRedeem
    result := o
  post Q1_newOrder: result.oclIsNew() and result.status = OrderStatus::created
  post Q2_itemsFromCart: result.items->size() = items->size()
  post Q3_historicalPrices: result.items->forAll(i | i.price.total = i.product.price.total and i.price.currency = i.product.price.currency)
  post Q4_deliveryWithoutCourier: result.delivery.address.city = address.city and result.delivery.address.street = address.street and result.delivery.address.building = address.building and result.delivery.courier = null
  post Q5_links: result.customer = customer and result.merchant = merchant and customer.order->includes(result)
  post Q6_pointsRedeemed: result.pointsRedeemed = pointsToRedeem
  post Q7_customerPoints: customer.pointsBalance = customer.pointsBalance@pre - pointsToRedeem
end
```
