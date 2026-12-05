| Event | Publisher | Consumers | Data |
| --- | --- | --- | --- |
| OrderPaid | Orders | Delivery | number, address, window |
| DeliveryCompleted | Delivery | Orders | number, time |
| DeliveryNotCompleted | Delivery | Orders, Payments | number, reason |
