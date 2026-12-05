workspace "Delivery platform" "Exercise 2.4-4: the C4 system context and container levels from Fig. 2.15" {

    !identifiers flat

    model {
        client = person "Customer" "Places and pays orders"
        seller = person "Merchant" "Accepts and prepares orders"
        courier = person "Courier" "Picks up and hands over orders"
        psp = softwareSystem "Payment provider" "Processes payments" "External"

        platform = softwareSystem "Delivery platform" "Food ordering and delivery" {
            customers = container "Customers" "Bounded context"
            catalog = container "Catalog" "Bounded context"
            orders = container "Order" "Bounded context"
            payments = container "Payments" "Bounded context"
            delivery = container "Delivery" "Bounded context"
        }

        client -> customers "Places orders"
        seller -> orders "Accepts orders"
        courier -> delivery "Updates delivery status"
        payments -> psp "Processes the payment"

        customers -> orders "Ordering"
        orders -> catalog "ProductSearch"
        orders -> payments "Payments"
        orders -> delivery "CourierAssignment"
        # the dependency of a subscriber on a publisher points the same way as in Fig. 2.15
        orders -> payments "subscription: OrderPaid" "" "Event"
        orders -> delivery "subscription: DeliveryCompleted" "" "Event"
    }

    views {
        systemContext platform "Context" {
            include *
            autolayout lr
        }
        container platform "Containers" {
            include *
            autolayout tb
        }
    }
}
