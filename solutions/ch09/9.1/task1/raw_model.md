```plantuml
class Customer {
  name : String
  phone : String
  +pointBalance : Integer
}

class Order {
  code : OrderCode
  number : String
  createdAt : DateTime
  paymentMethod : PaymentMethod
  status : OrderStatus
  /total : Money
  +redeemedPoints : Integer
}

class OrderStatus <<enumeration>> {
  created
  paid
  preparing
  ready
  handedToCourier
  delivered
  cancelled
}
```
