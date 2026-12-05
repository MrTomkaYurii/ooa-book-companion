workspace "Delivery platform" {
    model {
        client = person "Customer"
        seller = person "Merchant"
        courier = person "Courier"
        support = person "Support operator"
        psp = softwareSystem "Payment provider" "" "External"
        maps = softwareSystem "Map service" "" "External"
        notify = softwareSystem "Notification service" "" "External"
        platform = softwareSystem "Delivery platform" {
            clientApp = container "Customer app" "" "mobile app"
            sellerApp = container "Merchant portal" "" "web app"
            courierApp = container "Courier app" "" "mobile app"
            gateway = container "API gateway" "" "gateway"
            orders = container "Order service" "" "Python" {
                controller = component "CheckoutController" "" "«control» class"
                machine = component "OrderStateMachine" "" "state machine"
                repo = component "OrderRepository" "" "«repository» class"
                catalogClient = component "CatalogClient" "" "adapter"
                paymentEvents = component "PaymentEventHandler" "" "subscriber"
            }
            catalog = container "Catalog service" "" "Python"
            payments = container "Payments service" "" "Python"
            delivery = container "Delivery service" "" "Python"
            customers = container "Customers service" "" "Python"
            broker = container "Event broker" "" "message broker"
            db = container "Service databases" "" "relational DBMS"
        }
        gateway -> controller "place_order, cancel" "HTTP"
        controller -> catalogClient "Checks prices"
        catalogClient -> catalog "Prices and availability" "HTTP"
        controller -> machine "Event place"
        controller -> repo "Stores the order"
        controller -> payments "Initiates payment" "HTTP"
        broker -> paymentEvents "OrderPaid"
        paymentEvents -> machine "Signal paymentConfirmed"
        machine -> repo "Stores the state"
        repo -> db "Reads and writes" "SQL"
        client -> clientApp "Uses"
        seller -> sellerApp "Uses"
        courier -> courierApp "Uses"
        clientApp -> gateway "Requests" "HTTPS/JSON"
        sellerApp -> gateway "Requests" "HTTPS/JSON"
        courierApp -> gateway "Requests" "HTTPS/JSON"
        gateway -> catalog "Product search" "HTTP"
        gateway -> customers "Profiles" "HTTP"
        gateway -> delivery "Assignment" "HTTP"
        payments -> psp "Payments and refunds" "HTTPS"
        payments -> broker "Publishes PaymentConfirmed"
        orders -> broker "Publishes OrderPaid"
        delivery -> broker "Publishes DeliveryCompleted"
        broker -> delivery "Delivers OrderPaid"
        support -> platform "Views and cancels orders"
        psp -> platform "Confirms payment" "webhook"
        platform -> maps "Builds routes" "HTTPS"
        platform -> notify "Sends notifications" "HTTPS"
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
        component orders "OrdersComponents" {
            include *
            autolayout lr
        }
    }
}
