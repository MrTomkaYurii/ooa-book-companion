```ocl
context Order
inv RedeemedPointsNotExceeding30PercentOfTotal: 
  self.pointsRedeemed <= self.totalValue * 0.3

inv RedeemedPointsNotExceedingBalance: 
  self.pointsRedeemed <= self.customer.pointsBalance

inv PointsRedeemedOnlyForDeliveredOrders: 
  self.status = OrderStatus.delivered implies (self.pointsRedeemed >= 0)
  and (self.pointsRedeemed <= self.totalValue / 20)

inv PointsReturnedOnCancellation: 
  self.status = OrderStatus.cancelled implies (self.customer.pointsBalance = self.customer.pointsBalance@pre + self.pointsRedeemed)

inv MinimumOrderAmountCheckedBeforeRedeemingPoints: 
  self.status = OrderStatus.paid implies (self.totalValue >= self.merchant.minOrder)
```
