// Section 7.1. Type checking the case's OCL expressions with the reference engine Eclipse OCL (from Papyrus).
//
// Usage:
//   java OclTypeCheck <model.ecore> <jobs.txt>   — parses every constraint separately: body type or error;
//   java OclTypeCheck <model.ecore> --demo       — evaluates queries about collections on objects (level M0).
// Jobs file: blocks divided by a line “====”; the first line of a block is “# name”, then the constraint text
// starting with “context ...”.
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.*;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.xmi.impl.EcoreResourceFactoryImpl;
import org.eclipse.ocl.OCLInput;
import org.eclipse.ocl.ParserException;
import org.eclipse.ocl.ecore.Constraint;
import org.eclipse.ocl.ecore.OCL;
import org.eclipse.ocl.helper.OCLHelper;

public class OclTypeCheck {
    static EPackage load(String path) {
        ResourceSet rs = new ResourceSetImpl();
        rs.getResourceFactoryRegistry().getExtensionToFactoryMap().put("ecore", new EcoreResourceFactoryImpl());
        Resource r = rs.getResource(URI.createFileURI(Path.of(path).toAbsolutePath().toString()), true);
        EPackage pk = (EPackage) r.getContents().get(0);
        EPackage.Registry.INSTANCE.put(pk.getNsURI(), pk);
        return pk;
    }

    static String typeName(EClassifier t) {
        if (t == null) return "?";
        return t.getName();
    }

    public static void main(String[] args) throws Exception {
        EPackage pk = load(args[0]);
        if (args.length > 1 && args[1].equals("--demo")) { demo(pk); return; }
        String all = Files.readString(Path.of(args[1])).replace("\r\n", "\n");
        int ok = 0, bad = 0;
        Map<String, Integer> kinds = new LinkedHashMap<>();
        for (String blk : all.split("\n====\n")) {
            blk = blk.strip();
            if (blk.isEmpty()) continue;
            String name = blk.lines().findFirst().orElse("").replaceFirst("^#\\s*", "");
            String text = blk.substring(blk.indexOf('\n') + 1);
            OCL ocl = OCL.newInstance();
            try {
                List<Constraint> cs = ocl.parse(new OCLInput("package " + pk.getName() + "\n" + text + "\nendpackage\n"));
                Constraint c = cs.get(cs.size() - 1);
                EClassifier t = (EClassifier) c.getSpecification().getBodyExpression().getType();
                System.out.println("YES   " + name + "  : " + typeName(t));
                ok++;
            } catch (ParserException ex) {
                String m = ex.getMessage().replaceAll("\\s+", " ");
                System.out.println("ERR   " + name + "\n      " + m);
                String k = m.contains("Unrecognized variable") ? "unknown name"
                        : m.contains("Cannot find operation") ? "no operation for the types"
                        : m.contains("must be a collection") || m.contains("collection") ? "collection / single value"
                        : m.contains("does not conform") || m.contains("conform") ? "type mismatch"
                        : m.contains("Cannot find") ? "no property" : "other";
                kinds.merge(k, 1, Integer::sum);
                bad++;
            }
        }
        System.out.println("\nSummary: parsed without errors " + ok + ", with errors " + bad + " of " + (ok + bad));
        for (var e : kinds.entrySet()) System.out.println("  " + e.getKey() + ": " + e.getValue());
    }

    // ---------------------------------------------------------------- evaluation of queries on objects
    static EObject make(EPackage pk, String cls) {
        return pk.getEFactoryInstance().create((EClass) pk.getEClassifier(cls));
    }

    static void set(EObject o, String f, Object v) {
        o.eSet(o.eClass().getEStructuralFeature(f), v);
    }

    @SuppressWarnings("unchecked")
    static void add(EObject o, String f, EObject v) {
        ((List<EObject>) o.eGet(o.eClass().getEStructuralFeature(f))).add(v);
    }

    static EObject money(EPackage pk, double s) {
        EObject g = make(pk, "Money");
        set(g, "total", s);
        set(g, "currency", "UAH");
        return g;
    }

    static void demo(EPackage pk) throws Exception {
        // Merchant m1, two products with the same price of 45 UAH; an order with two items of these products
        EObject m1 = make(pk, "Merchant");
        set(m1, "name", "Pizzeria \"Terasa\"");
        set(m1, "minOrder", money(pk, 200));
        EObject p2 = make(pk, "Product"); set(p2, "name", "Lemonade"); set(p2, "price", money(pk, 45));
        EObject p4 = make(pk, "Product"); set(p4, "name", "Fruit drink"); set(p4, "price", money(pk, 45));
        add(m1, "products", p2); add(m1, "products", p4);
        EObject o = make(pk, "Order");
        set(o, "number", "O-0007");
        EObject d = make(pk, "Delivery");
        set(o, "delivery", d);
        set(o, "merchant", m1);
        for (EObject p : List.of(p2, p4)) {
            EObject i = make(pk, "OrderItem");
            set(i, "qty", 2);
            set(i, "price", money(pk, 45));
            set(i, "product", p);
            add(o, "items", i);
        }
        String[][] qs = {
            {"D1", "self.items.product.merchant"},
            {"D2", "self.items.product.merchant->size()"},
            {"D3", "self.items.product.merchant->asSet()->size()"},
            {"D4", "self.items.price.total->sum()"},
            {"D5", "self.items->collect(i | i.price.total * i.qty)->sum()"},
            {"D6", "self.items->collect(i | i.price.total)->asSet()->sum()"},
            {"D7", "self.items->collect(i | i.price.total * i.qty)->asSet()->sum()"},
            {"D8", "self.delivery.courier"},
            {"D9", "self.delivery.courier.name"},
            {"D10", "self.delivery.courier->isEmpty()"},
            {"D11", "self.delivery.courier.name.size() > 0"},
            {"D12", "self.delivery.courier.name.size() > 0 or true"},
            {"D13", "self.items->iterate(i; acc : Real = 0 | acc + i.price.total * i.qty)"},
            {"D14", "self.items->forAll(i1, i2 | i1 <> i2 implies i1.product <> i2.product)"},
            {"D15", "self.items->forAll(i | i.price = i.product.price)"},
            {"D16", "self.items->forAll(i | i.price.total = i.product.price.total and i.price.currency = i.product.price.currency)"},
        };
        OCL ocl = OCL.newInstance();
        OCLHelper<EClassifier, EOperation, EStructuralFeature, Constraint> h = ocl.createOCLHelper();
        h.setContext((EClass) pk.getEClassifier("Order"));
        System.out.println("Objects: order O-0007, two items (Lemonade and Fruit drink, 2 pcs × 45 UAH each), no courier assigned");
        for (String[] q : qs) {
            try {
                var expr = h.createQuery(q[1]);
                Object v = ocl.evaluate(o, expr);
                String vs;
                if (v instanceof java.util.Collection<?> col) {
                    List<String> xs = new ArrayList<>();
                    for (Object x : col) xs.add(x instanceof EObject eo && eo.eClass().getEStructuralFeature("name") != null
                            ? String.valueOf(eo.eGet(eo.eClass().getEStructuralFeature("name"))) : String.valueOf(x));
                    vs = col.getClass().getSimpleName().replace("Impl", "").replace("Hash", "").replace("Linked", "") + xs;
                } else if (ocl.isInvalid(v)) vs = "invalid";
                else vs = String.valueOf(v);
                System.out.printf("%-4s %-75s : %-12s = %s%n", q[0], q[1], typeName((EClassifier) expr.getType()), vs);
            } catch (ParserException ex) {
                System.out.printf("%-4s %-75s : ERROR %s%n", q[0], q[1], ex.getMessage().replaceAll("\\s+", " "));
            }
        }
    }
}
