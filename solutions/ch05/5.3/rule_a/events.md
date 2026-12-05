| Event | Publisher | Consumers | Data |
| --- | --- | --- | --- |
| OrderPaid | Orders | Delivery | number, address, window |
| DeliveryCompleted | Delivery | Orders | number, time |
| DeliveryAttemptFailed | Delivery | Customers (notification) | number, reason, attempt No. |
| DeliveryNotCompleted | Delivery | Orders, Payments | number, reason, delivery fee |
