// Exercise 9.3-3. Uniqueness U1 and U2. NOT checked by a SysML v2 tool.
package Uniqueness {
    import Delivery::*;

    part def DeliveryPlatform {
        // The single place that owns all orders: "the set of all orders" is defined here.
        part orders : Order[0..*];

        assert constraint U1_uniqueNumber {
            orders->forAll {in a; orders->forAll {in b; a === b or a.number != b.number}} }
        assert constraint U2_uniqueCode {
            orders->forAll {in a; orders->forAll {in b; a === b or a.code.value != b.code.value}} }
    }
}
