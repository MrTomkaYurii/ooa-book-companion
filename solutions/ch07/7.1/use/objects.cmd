!create m1 : Merchant
!create prod2 : Product
!set prod2.price := Money(45, 'UAH')
!insert (m1, prod2) into Offers
!create o1 : Order
!create i1 : OrderItem
!set i1.qty := 2
!set i1.price := Money(45, 'UAH')
!insert (o1, i1) into Contains
!insert (i1, prod2) into RefersTo
!insert (o1, m1) into PlacedWith
!create o2 : Order
? Money(45, 'UAH') = Money(45, 'UAH')
? i1.price = prod2.price
? Money(45, 'UAH') = Money(45, 'EUR')
? o1.delivery.courier = null
? o1.delivery.courier <> null
? o1.delivery
? o1.items.qty->asSet()->sum()
? o1.total = 1

quit
