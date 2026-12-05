// Section 2.1. The domain model as an instance of the UML metamodel (Eclipse UML2 / EMF):
// construction, saving to XMI, validation of metamodel constraints and a model-to-text transformation.
//
// Compile and run: see run_model.py (Eclipse UML2 and EMF classes from the Papyrus distribution).
import java.io.FileWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resource.UMLResource;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class BuildModel {
    static PrimitiveType STRING, INTEGER, REAL;
    static Resource RES;

    static Property attr(Classifier c, String name, Type t, int lower, int upper) {
        Property p = (c instanceof org.eclipse.uml2.uml.Class k) ? k.createOwnedAttribute(name, t)
                : ((DataType) c).createOwnedAttribute(name, t);
        p.setLower(lower);
        p.setUpper(upper);
        return p;
    }

    static Association assoc(String name, Type a, String roleA, int la, int ua, boolean composite,
                             Type b, String roleB, int lb, int ub) {
        // the "roleB" end is owned by the association and typed by b; composite: the whole is on side a
        Association as = ((org.eclipse.uml2.uml.Class) a).createAssociation(
                false, composite ? AggregationKind.COMPOSITE_LITERAL : AggregationKind.NONE_LITERAL, roleB, lb, ub, b,
                false, AggregationKind.NONE_LITERAL, roleA, la, ua);
        as.setName(name);
        return as;
    }

    static List<String> validate(EObject root) {
        Diagnostic d = Diagnostician.INSTANCE.validate(root);
        List<String> out = new ArrayList<>();
        for (Diagnostic c : d.getChildren()) {
            if (c.getSeverity() < Diagnostic.WARNING) continue;
            // replace internal object references with qualified names of model elements
            String msg = c.getMessage();
            for (Object o : c.getData())
                if (o instanceof NamedElement ne)
                    msg = msg.replaceFirst("'[^']*@[0-9a-f]+\\{[^}]*\\}'", "«" + ne.getQualifiedName().replace("$", "\\$") + "»");
            java.util.regex.Matcher m = java.util.regex.Pattern.compile("'[^']*@[0-9a-f]+\\{[^}]*#([^}]+)\\}'").matcher(msg);
            StringBuilder sb = new StringBuilder();
            while (m.find()) {
                EObject o = RES == null ? null : RES.getEObject(m.group(1));
                String q = o instanceof NamedElement ne ? ne.getQualifiedName() : "?";
                m.appendReplacement(sb, java.util.regex.Matcher.quoteReplacement("«" + q + "»"));
            }
            m.appendTail(sb);
            out.add(sb.toString());
        }
        return out;
    }

    public static void main(String[] args) throws IOException {
        String outDir = args.length > 0 ? args[0] : ".";
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Package lib = (Package) rs.getResource(URI.createURI(UMLResource.UML_PRIMITIVE_TYPES_LIBRARY_URI), true)
                .getContents().get(0);
        STRING = (PrimitiveType) lib.getOwnedType("String");
        INTEGER = (PrimitiveType) lib.getOwnedType("Integer");
        REAL = (PrimitiveType) lib.getOwnedType("Real");

        // ---------- M1: domain model (analysis level) ----------
        Model model = UMLFactory.eINSTANCE.createModel();
        model.setName("DeliveryPlatform");
        model.createElementImport(STRING);
        Package dm = model.createNestedPackage("DomainModel");

        DataType money = (DataType) dm.createOwnedType("Money", UMLPackage.Literals.DATA_TYPE);
        attr(money, "amount", REAL, 1, 1);
        attr(money, "currency", STRING, 1, 1);

        Enumeration status = dm.createOwnedEnumeration("OrderStatus");
        for (String l : List.of("created", "paid", "preparing", "handedToCourier", "delivered", "cancelled"))
            status.createOwnedLiteral(l);

        org.eclipse.uml2.uml.Class customer = dm.createOwnedClass("Customer", false);
        attr(customer, "name", STRING, 1, 1);
        attr(customer, "phone", STRING, 1, 1);
        org.eclipse.uml2.uml.Class order = dm.createOwnedClass("Order", false);
        attr(order, "number", STRING, 1, 1);
        attr(order, "status", status, 1, 1);
        Property total = attr(order, "total", money, 1, 1);
        total.setIsDerived(true);
        total.setIsReadOnly(true);
        org.eclipse.uml2.uml.Class item = dm.createOwnedClass("OrderItem", false);
        attr(item, "qty", INTEGER, 1, 1);
        attr(item, "price", money, 1, 1);
        org.eclipse.uml2.uml.Class product = dm.createOwnedClass("Product", false);
        attr(product, "name", STRING, 1, 1);
        attr(product, "price", money, 1, 1);
        org.eclipse.uml2.uml.Class merchant = dm.createOwnedClass("Merchant", false);
        attr(merchant, "name", STRING, 1, 1);
        attr(merchant, "minOrder", money, 0, 1);

        assoc("places", customer, "customer", 1, 1, false, order, "order", 0, LiteralUnlimitedNatural.UNLIMITED);
        assoc("placed at", merchant, "merchant", 1, 1, false, order, "order", 0, LiteralUnlimitedNatural.UNLIMITED);
        assoc("contains", order, "order", 1, 1, true, item, "items", 1, LiteralUnlimitedNatural.UNLIMITED);
        assoc("applies", product, "product", 1, 1, false, item, "items", 0, LiteralUnlimitedNatural.UNLIMITED);
        assoc("offers", merchant, "merchant", 1, 1, true, product, "products", 0, LiteralUnlimitedNatural.UNLIMITED);

        // ---------- validation of the correct model ----------
        List<String> ok = validate(model);
        System.out.println("1. Model validation against the UML metamodel constraints: issues " + ok.size());
        ok.forEach(m -> System.out.println("   " + m));

        // ---------- saving to XMI ----------
        Resource res = rs.createResource(URI.createFileURI(outDir + "/platform.uml"));
        res.getContents().add(model);
        RES = res;
        res.save(Map.of(Resource.OPTION_SAVE_ONLY_IF_CHANGED, Resource.OPTION_SAVE_ONLY_IF_CHANGED_MEMORY_BUFFER));
        int count = 0;
        for (Iterator<EObject> it = model.eAllContents(); it.hasNext(); it.next()) count++;
        System.out.println("2. XMI saved: platform.uml; model elements: " + (count + 1));

        // ---------- levels M1 → M2 → M3 ----------
        System.out.println("3. Metalevels: model element (M1) → UML metaclass (M2) → metaclass of the meta-metamodel (M3)");
        for (EObject e : List.of(order, total, status, money, order.getOwnedAttribute("number", null).getType(),
                (EObject) order.getAssociations().stream().filter(a -> "contains".equals(a.getName())).findFirst().get())) {
            String n = e instanceof NamedElement ne ? ne.getName() : e.toString();
            System.out.printf("   %-22s → %-16s → %s%n", n, e.eClass().getName(), e.eClass().eClass().getName());
        }

        // ---------- deliberate violations of metamodel constraints ----------
        System.out.println("4. Deliberate violations and the validator's response:");
        Property bad1 = attr(item, "discount", INTEGER, 2, 1);                   // lower bound > upper
        report("multiplicity [2..1] of attribute OrderItem.discount", validate(model));
        item.getOwnedAttributes().remove(bad1);

        Property whole = item.getAssociations().stream().filter(a -> "contains".equals(a.getName())).findFirst().get()
                .getMemberEnd("order", null);
        whole.setUpper(LiteralUnlimitedNatural.UNLIMITED);                           // a part in several wholes
        report("composite end on the whole side has multiplicity [1..*]", validate(model));
        whole.setUpper(1);

        Generalization g1 = order.createGeneralization(product);
        Generalization g2 = product.createGeneralization(order);                  // generalization cycle
        report("generalization cycle Order ↔ Product", validate(model));
        order.getGeneralizations().remove(g1);
        product.getGeneralizations().remove(g2);

        Property dup = attr(customer, "phone", STRING, 1, 1);                       // duplicate name
        report("two attributes 'phone' in class Customer", validate(model));
        customer.getOwnedAttributes().remove(dup);
        System.out.println("   issues after removing the violations: " + validate(model).size());

        // ---------- model-to-text transformation ----------
        String py = toPython(dm);
        try (FileWriter w = new FileWriter(outDir + "/generated_domain.py", StandardCharsets.UTF_8)) { w.write(py); }
        System.out.println("5. Generated generated_domain.py: lines " + py.split("\n").length);
    }

    static void report(String what, List<String> msgs) {
        System.out.println("   • " + what + ": issues " + msgs.size());
        msgs.forEach(m -> System.out.println("       " + m));
    }

    // M2T transformation: DataType → frozen dataclass, Enumeration → Enum, Class → dataclass;
    // association-owned ends become attributes on the opposite side (navigability is a design decision).
    static String toPython(Package p) {
        StringBuilder sb = new StringBuilder("\"\"\"Generated from platform.uml by a model-to-text transformation (section 2.1).\"\"\"\n"
                + "from __future__ import annotations\nfrom dataclasses import dataclass, field\nfrom enum import Enum\n");
        Map<String, String> prim = Map.of("String", "str", "Integer", "int", "Real", "float", "Boolean", "bool");
        for (Type t : p.getOwnedTypes()) {
            if (t instanceof Enumeration en) {
                sb.append("\n\nclass ").append(en.getName()).append("(Enum):\n");
                for (EnumerationLiteral l : en.getOwnedLiterals())
                    sb.append("    ").append(l.getName()).append(" = \"").append(l.getName()).append("\"\n");
            }
        }
        for (Type t : p.getOwnedTypes()) {
            if (t instanceof Enumeration || t instanceof Association || !(t instanceof Classifier c)) continue;
            boolean value = t instanceof DataType;
            sb.append("\n\n@dataclass").append(value ? "(frozen=True)" : "").append("\nclass ").append(t.getName()).append(":\n");
            List<String> req = new ArrayList<>(), opt = new ArrayList<>(), derived = new ArrayList<>();
            for (Property a : c.getAttributes()) {
                String ty = prim.getOrDefault(a.getType().getName(), a.getType().getName());
                if (a.isDerived()) { derived.add("    # /" + a.getName() + " : " + ty + " — derived attribute: implement as a method\n"); continue; }
                if (a.getUpper() == 1 && a.getLower() == 1) req.add("    " + a.getName() + ": " + ty + "\n");
                else if (a.getUpper() == 1) opt.add("    " + a.getName() + ": " + ty + " | None = None\n");
                else opt.add("    " + a.getName() + ": list[" + ty + "] = field(default_factory=list)\n");
            }
            if (!value) for (Association as : c.getAssociations()) {
                for (Property end : as.getOwnedEnds()) {
                    Property other = end.getOtherEnd();
                    if (other.getType() != c || end.getType() == c) continue;
                    String ty = end.getType().getName();
                    String kind = end.isComposite() || other.isComposite() ? "composition" : "association";
                    String line = end.getUpper() == 1
                            ? "    " + end.getName() + ": " + ty + (end.getLower() == 0 ? " | None = None" : "")
                            : "    " + end.getName() + ": list[" + ty + "] = field(default_factory=list)";
                    String s = line + "  # " + kind + " \"" + as.getName() + "\" [" + end.getLower() + ".."
                            + (end.getUpper() < 0 ? "*" : end.getUpper()) + "]\n";
                    if (end.getUpper() == 1 && end.getLower() == 1) req.add(s); else opt.add(s);
                }
            }
            req.forEach(sb::append);
            opt.forEach(sb::append);
            derived.forEach(sb::append);
            if (req.isEmpty() && opt.isEmpty()) sb.append("    pass\n");
        }
        return sb.toString();
    }
}
