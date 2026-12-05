// Exercise 9.3-1. The contract of placeOrder (contracts_v6.ct) as an action def. NOT checked by a SysML v2 tool.
package OrderPlacement {
    import Delivery::*;   // part def and attribute def from out/domain_v6.sysml (align the package name)

    item def CartLine {
        ref part product : Product;
        attribute qty : Integer;
    }
    part def OrderRegistry {
        ref part all : Order[0..*];
    }

    action def PlaceOrder {
        in ref customer : Customer;
        in ref merchant : Merchant;
        in item items : CartLine[1..*] ordered;
        in attribute address : Address;
        in attribute paymentMethod : PaymentMethod;
        inout ref registry : OrderRegistry;
        out ref result : Order[1];
        // snapshot of the registry "before" (replaces @pre and oclIsNew)
        in ref knownBefore : Order[0..*];

        assert constraint R0_snapshot { knownBefore == registry.all }   // the state at the start of the action
        assert constraint R1_notEmpty { items->notEmpty() }
        assert constraint R2_oneMerchant { items->forAll {in e; e.product.merchant == merchant} }
        assert constraint R3_positiveQty { items->forAll {in e; e.qty > 0} }
        assert constraint R4_minOrder {
            sum(items->collect {in e; e.product.price.total * e.qty}) >= merchant.minOrder.total }

        // Effect: the sequence of creating and linking actions is left as an implementation decision;
        // only the observable result is fixed.
        assert constraint Q1_newOrder {
            not knownBefore->includes(result) and registry.all->includes(result)
            and result.status == OrderStatus::created }
        assert constraint Q2_itemsFromCart { size(result.items) == size(items) }
        assert constraint Q3_historicalPrices {
            result.items->forAll {in i; i.price.total == i.product.price.total and i.price.currency == i.product.price.currency} }
        assert constraint Q4_deliveryWithoutCourier {
            result.delivery.address == address and result.delivery.courier == null }
        assert constraint Q5_links {
            result.customer == customer and result.merchant == merchant and customer.order->includes(result) }
        // Effect beyond the postconditions
        assert constraint E_fields {
            result.paymentMethod == paymentMethod and result.delivery != null }
    }
}
