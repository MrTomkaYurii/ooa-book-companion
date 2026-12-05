// Section 3.2. OCL on the running case with Eclipse OCL (from the Papyrus distribution).
// Part A: invariants, queries, pre- and postconditions for a fragment of the domain model (level M1),
//            checked on M0 objects; typical expression errors and the parser's response.
// Part B: constraints of the DDDProfile profile written in OCL in the context of UML metaclasses (level M2),
//            checked on the model domain_ddd.uml.
//
// Usage: java OclDemo <domain_ddd.uml>
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.*;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.ocl.ParserException;
import org.eclipse.ocl.ecore.Constraint;
import org.eclipse.ocl.ecore.OCL;
import org.eclipse.ocl.helper.OCLHelper;
import org.eclipse.uml2.uml.Element;
import org.eclipse.uml2.uml.Model;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.Stereotype;
import org.eclipse.uml2.uml.Type;
import org.eclipse.uml2.uml.UMLPackage;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class OclDemo {
    static final EcoreFactory F = EcoreFactory.eINSTANCE;

    static EAttribute attr(EClass c, String n, EClassifier t) {
        EAttribute a = F.createEAttribute(); a.setName(n); a.setEType(t); c.getEStructuralFeatures().add(a); return a;
    }

    static EReference ref(EClass c, String n, EClass t, int up, boolean containment) {
        EReference r = F.createEReference(); r.setName(n); r.setEType(t); r.setUpperBound(up);
        r.setLowerBound(up == 1 ? 1 : 0); r.setContainment(containment); c.getEStructuralFeatures().add(r); return r;
    }

    public static void main(String[] args) throws Exception {
        // ---------- Part A: a fragment of the domain model as Ecore (M1) ----------
        EPackage pk = F.createEPackage();
        pk.setName("delivery"); pk.setNsURI("http://lambert.book/delivery"); pk.setNsPrefix("d");
        EEnum status = F.createEEnum(); status.setName("OrderStatus"); pk.getEClassifiers().add(status);
        int i = 0;
        for (String l : List.of("created", "paid", "preparing", "handedToCourier", "delivered", "cancelled")) {
            EEnumLiteral lit = F.createEEnumLiteral(); lit.setName(l); lit.setValue(i++); status.getELiterals().add(lit);
        }
        EClass merchant = F.createEClass(); merchant.setName("Merchant"); pk.getEClassifiers().add(merchant);
        attr(merchant, "name", EcorePackage.Literals.ESTRING);
        EAttribute minOrder = attr(merchant, "minOrder", EcorePackage.Literals.EDOUBLE);
        EClass item = F.createEClass(); item.setName("OrderItem"); pk.getEClassifiers().add(item);
        EAttribute qty = attr(item, "qty", EcorePackage.Literals.EINT);
        EAttribute price = attr(item, "price", EcorePackage.Literals.EDOUBLE);
        EClass order = F.createEClass(); order.setName("Order"); pk.getEClassifiers().add(order);
        EAttribute number = attr(order, "number", EcorePackage.Literals.ESTRING);
        EAttribute st = attr(order, "status", status);
        EReference items = ref(order, "items", item, -1, true);
        EReference seller = ref(order, "merchant", merchant, 1, false);
        EOperation add = F.createEOperation(); add.setName("addItem"); order.getEOperations().add(add);
        for (Object[] par : new Object[][]{{"qty", EcorePackage.Literals.EINT}, {"price", EcorePackage.Literals.EDOUBLE}}) {
            EParameter p = F.createEParameter(); p.setName((String) par[0]); p.setEType((EClassifier) par[1]);
            add.getEParameters().add(p);
        }

        OCL ocl = OCL.newInstance();
        OCLHelper<EClassifier, EOperation, EStructuralFeature, Constraint> h = ocl.createOCLHelper();
        h.setContext(order);
        Map<String, String> invs = new LinkedHashMap<>();
        invs.put("I1 notEmpty", "self.items->notEmpty()");
        invs.put("I2 positiveQty", "self.items->forAll(i | i.qty > 0)");
        invs.put("I3 nonNegativePrices", "self.items->forAll(i | i.price >= 0)");
        invs.put("B6 minOrder",
                "self.items->collect(i | i.price * i.qty)->sum() >= self.merchant.minOrder");
        Map<String, Constraint> parsed = new LinkedHashMap<>();
        for (var e : invs.entrySet()) parsed.put(e.getKey(), h.createInvariant(e.getValue()));
        var total = ocl.createQuery(h.createQuery("self.items->collect(i | i.price * i.qty)->sum()"));
        System.out.println("A1. Invariants of context Order parsed: " + parsed.size() + "; query /total parsed");

        // M0 objects
        EFactory fac = pk.getEFactoryInstance();
        EObject pizza = fac.create(merchant); pizza.eSet(minOrder, 200.0);
        Object[][] cases = {{"O-1", new double[][]{{2, 150}, {1, 89}}}, {"O-2", new double[][]{}},
                {"O-3", new double[][]{{0, 150}, {2, 100}}}, {"O-4", new double[][]{{1, 120}}}};
        System.out.println("A2. Checking the invariants on M0 objects (merchant minimum order 200.00):");
        System.out.printf("   %-6s %-8s", "object", "/total");
        for (String k : parsed.keySet()) System.out.printf(" %-9s", k.split(" ")[0]);
        System.out.println();
        for (Object[] cs : cases) {
            EObject o1 = fac.create(order); o1.eSet(number, cs[0]); o1.eSet(seller, pizza);
            o1.eSet(st, status.getEEnumLiteral("created").getInstance());
            @SuppressWarnings("unchecked") List<EObject> list = (List<EObject>) o1.eGet(items);
            for (double[] p : (double[][]) cs[1]) {
                EObject o = fac.create(item); o.eSet(qty, (int) p[0]); o.eSet(price, p[1]); list.add(o);
            }
            System.out.printf("   %-6s %-8s", cs[0], String.format("%.2f", ((Number) total.evaluate(o1)).doubleValue()));
            for (Constraint c : parsed.values()) System.out.printf(" %-9s", ocl.check(o1, c) ? "yes" : "VIOLATED");
            System.out.println();
        }

        System.out.println("A3. Pre- and postconditions of operation Order::addItem(qty, price):");
        h.setOperationContext(order, add);
        String pre = "qty > 0 and price >= 0 and self.status = OrderStatus::created";
        String post = "self.items->size() = self.items@pre->size() + 1";
        h.createPrecondition(pre);
        h.createPostcondition(post);
        System.out.println("   pre:  " + pre + "  — parsed");
        System.out.println("   post: " + post + "  — parsed");

        System.out.println("A4. Typical expression errors and the parser's response:");
        h.setContext(order);
        for (String bad : List.of("self.products->notEmpty()",
                "self.items.qty > 0",
                "self.status = OrderStatus::completed",
                "self.items->forAll(i | i.qty > 0")) {
            try { h.createInvariant(bad); System.out.println("   accepted: " + bad); }
            catch (ParserException ex) {
                String m = ex.getMessage().replaceAll("\\s+", " ");
                System.out.println("   «" + bad + "»\n      → " + (m.length() > 110 ? m.substring(0, 110) + "…" : m));
            }
        }

        // ---------- A5: parsing a complete Complete OCL document (listing 3.5) ----------
        EClass dateTime = F.createEClass(); dateTime.setName("DateTime"); pk.getEClassifiers().add(dateTime);
        attr(dateTime, "value", EcorePackage.Literals.ESTRING);
        EClass delivery = F.createEClass(); delivery.setName("Delivery"); pk.getEClassifiers().add(delivery);
        ref(delivery, "plannedTime", dateTime, 1, true);
        EReference actual = ref(delivery, "actualTime", dateTime, 1, true); actual.setLowerBound(0);
        EAttribute totalAttr = attr(order, "total", EcorePackage.Literals.EDOUBLE);
        totalAttr.setDerived(true); totalAttr.setTransient(true); totalAttr.setVolatile(true); totalAttr.setChangeable(false);
        EPackage.Registry.INSTANCE.put(pk.getNsURI(), pk);
        OCL docOcl = OCL.newInstance();
        String doc = java.nio.file.Files.readString(Path.of(args[0]).resolveSibling("delivery.ocl"));
        try {
            List<Constraint> all = docOcl.parse(new org.eclipse.ocl.OCLInput(doc));
            System.out.println("A5. Document delivery.ocl parsed: " + all.size() + " constraints and definitions");
        } catch (ParserException ex) {
            System.out.println("A5. Document delivery.ocl: ERROR — " + ex.getMessage().replaceAll("\s+", " "));
        }

        // ---------- Part B: profile constraints at the metamodel level ----------
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Resource res = rs.getResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()), true);
        Model model = (Model) res.getContents().get(0);
        Package dm = model.getNestedPackage("DomainModel");
        OCL ocl2 = OCL.newInstance();
        OCLHelper<EClassifier, EOperation, EStructuralFeature, Constraint> h2 = ocl2.createOCLHelper();
        h2.setContext(UMLPackage.Literals.CLASS);
        Constraint ka1 = h2.createInvariant(
                "self.getAppliedStereotype('DDDProfile::AggregateRoot') <> null implies " +
                "self.getAssociations()->forAll(a | a.memberEnd->forAll(e | " +
                "e.type = self implies e.aggregation <> AggregationKind::composite))");
        Constraint pp1 = h2.createInvariant(
                "self.getAppliedStereotype('DDDProfile::DomainEvent') <> null implies " +
                "self.ownedAttribute->notEmpty()");
        h2.setContext(UMLPackage.Literals.DATA_TYPE);
        Constraint oz1 = h2.createInvariant(
                "self.getAppliedStereotype('DDDProfile::ValueObject') <> null implies " +
                "self.ownedAttribute->forAll(p | not p.type.oclIsKindOf(Class))");
        System.out.println("B1. Constraints of profile DDDProfile (context: UML metaclasses): 3 parsed");
        report(dm, ocl2, ka1, pp1, oz1);

        System.out.println("B2. Deliberate violation: «AggregateRoot» applied to OrderItem");
        Element part = dm.getOwnedType("OrderItem");
        Stereotype root = part.getApplicableStereotype("DDDProfile::AggregateRoot");
        part.applyStereotype(root);
        report(dm, ocl2, ka1, pp1, oz1);
    }

    static void report(Package dm, OCL ocl, Constraint ka1, Constraint pp1, Constraint oz1) {
        int checked = 0;
        StringBuilder bad = new StringBuilder();
        for (Type t : dm.getOwnedTypes()) {
            if (t.eClass() == UMLPackage.Literals.CLASS) {
                checked += 2;
                if (!ocl.check(t, ka1)) bad.append("      AR1 violated: ").append(t.getName()).append("\n");
                if (!ocl.check(t, pp1)) bad.append("      DE1 violated: ").append(t.getName()).append("\n");
            } else if (t.eClass() == UMLPackage.Literals.DATA_TYPE) {
                checked++;
                if (!ocl.check(t, oz1)) bad.append("      VO1 violated: ").append(t.getName()).append("\n");
            }
        }
        System.out.println("   checks: " + checked + "; violations: " + (bad.length() == 0 ? "0" : ""));
        if (bad.length() > 0) System.out.print(bad);
    }
}
