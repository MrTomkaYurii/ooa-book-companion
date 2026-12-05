// Exercise 7.1-2 (navigating 0..1 ends in a snapshot without the link) and 7.1-3 (collections in aggregates).
//
//   java NavCollections <model.ecore>
//
// In the contract expressions the parameter "order" (or result) is replaced by self; the parameters
// "courier" and "address" are passed as variables of the evaluation environment.
import java.nio.file.Path;
import java.util.List;

import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.*;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.xmi.impl.EcoreResourceFactoryImpl;
import org.eclipse.ocl.ecore.Constraint;
import org.eclipse.ocl.ecore.EcoreFactory;
import org.eclipse.ocl.ecore.OCL;
import org.eclipse.ocl.ecore.Variable;
import org.eclipse.ocl.helper.OCLHelper;

public class NavCollections {
    static EPackage pk;

    static EObject make(String cls) {
        return pk.getEFactoryInstance().create((EClass) pk.getEClassifier(cls));
    }

    static void set(EObject o, String f, Object v) {
        o.eSet(o.eClass().getEStructuralFeature(f), v);
    }

    @SuppressWarnings("unchecked")
    static void add(EObject o, String f, EObject v) {
        ((List<EObject>) o.eGet(o.eClass().getEStructuralFeature(f))).add(v);
    }

    static String eval(EObject self, String text, Object[][] vars) {
        OCL ocl = OCL.newInstance();
        for (Object[] v : vars) {
            Variable var = EcoreFactory.eINSTANCE.createVariable();
            var.setName((String) v[0]);
            var.setType((EClass) pk.getEClassifier((String) v[1]));
            ocl.getEnvironment().addElement((String) v[0], var, true);
            ocl.getEvaluationEnvironment().add((String) v[0], v[2]);
        }
        OCLHelper<EClassifier, EOperation, EStructuralFeature, Constraint> h = ocl.createOCLHelper();
        h.setContext(self.eClass());
        try {
            Object value = ocl.evaluate(self, h.createQuery(text));
            return ocl.isInvalid(value) ? "invalid" : String.valueOf(value);
        } catch (Exception ex) {
            return "error: " + ex.getMessage();
        }
    }

    public static void main(String[] args) {
        ResourceSet rs = new ResourceSetImpl();
        rs.getResourceFactoryRegistry().getExtensionToFactoryMap().put("ecore", new EcoreResourceFactoryImpl());
        Resource r = rs.getResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()), true);
        pk = (EPackage) r.getContents().get(0);
        EPackage.Registry.INSTANCE.put(pk.getNsURI(), pk);

        EObject courier = make("Courier");
        set(courier, "name", "Ostap");
        EObject address = make("Address");
        EObject bare = make("Order");                      // snapshot A: no delivery
        EObject waiting = make("Order");                   // snapshot B: delivery without courier and actual time
        EObject delivery = make("Delivery");
        set(waiting, "delivery", delivery);
        EObject busy = make("Courier");                    // a courier with an unfinished delivery
        set(busy, "name", "Iryna");
        EObject other = make("Order");
        EObject open = make("Delivery");
        set(other, "delivery", open);
        set(open, "courier", busy);

        System.out.println("== Exercise 2. Navigating 0..1 ends");
        String[][] navigation = {
            {"N1", "notAssigned / noCourier / courierReleased", "self.delivery.courier = null"},
            {"N2", "R2_courierAssigned", "self.delivery.courier <> null"},
            {"N3", "R2_ownCourier, Q1_assigned", "self.delivery.courier = courier"},
            {"N4", "Q1_delivered (part)", "self.delivery.actualTime <> null"},
            {"N5", "Q4_deliveryWithoutCourier", "self.delivery.address = address and self.delivery.courier = null"},
            {"N1g", "guarded variant of N1", "self.delivery <> null and self.delivery.courier = null"},
            {"N1a", "guard through oclIsUndefined", "self.delivery.oclIsUndefined() or self.delivery.courier.oclIsUndefined()"},
            {"N2g", "guarded variant of N2", "not self.delivery.oclIsUndefined() and self.delivery.courier <> null"},
        };
        Object[][] vars = {{"courier", "Courier", courier}, {"address", "Address", address}};
        System.out.printf("%-4s %-46s %-68s %-14s %s%n", "", "constraint", "expression", "A: no deliv.", "B: no courier");
        for (String[] n : navigation)
            System.out.printf("%-4s %-46s %-68s %-14s %s%n", n[0], n[1], n[2], eval(bare, n[2], vars),
                              eval(waiting, n[2], vars));
        String[][] courierExpr = {
            {"R3_free", "self.deliveries->forAll(d | d.actualTime <> null)"},
            {"Q2_oneActive", "self.deliveries->select(d | d.actualTime = null)->size() = 1"},
        };
        for (String[] n : courierExpr)
            System.out.println(n[0] + ": courier without deliveries = " + eval(courier, n[1], new Object[0][])
                    + ", courier with an unfinished delivery = " + eval(busy, n[1], new Object[0][]));
        String guard = "self.actualTime <> null implies self.actualTime.value > self.order.createdAt.value";
        System.out.println("D1a without the actual time = " + eval(delivery, guard, new Object[0][]));
        System.out.println("unguarded self.actualTime.value = "
                + eval(delivery, "self.actualTime.value", new Object[0][]));

        System.out.println("== Exercise 3. Two items of ONE product, 2 units each");
        EObject product = make("Product");
        set(product, "name", "Lemonade");
        EObject order = make("Order");
        for (int i = 0; i < 2; i++) {
            EObject line = make("OrderItem");
            set(line, "qty", 2);
            set(line, "product", product);
            add(order, "items", line);
        }
        String[][] queries = {
            {"distinct1", "self.items.product->asSet()->size()"},
            {"distinct2", "self.items->collect(i | i.product)->asSet()->size()"},
            {"distinct3", "self.items->iterate(i; a : Set(Product) = Set{} | a->including(i.product))->size()"},
            {"trap-d", "self.items.product->size()"},
            {"units1", "self.items.qty->sum()"},
            {"units2", "self.items->collect(i | i.qty)->sum()"},
            {"units3", "self.items->iterate(i; a : Integer = 0 | a + i.qty)"},
            {"trap-u1", "self.items.qty->asSet()->sum()"},
            {"trap-u2", "self.items->collect(i | i.qty)->asSet()->sum()"},
        };
        for (String[] q : queries)
            System.out.printf("%-10s %-90s = %s%n", q[0], q[1], eval(order, q[1], new Object[0][]));
    }
}
