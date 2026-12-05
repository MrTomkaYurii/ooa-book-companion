// Exercise 2.1-4. A model-to-text transformation that respects navigability and the "id" mark:
//   • navigable composition end                        → nested list of objects (parts of the aggregate);
//   • navigable end to a class with an "id" attribute  → field <role>_<id> : str (reference to another aggregate by identifier);
//   • navigable end to a class without "id"            → direct reference (as in the original toPython);
//   • non-navigable end                                → nothing (the original toPython turned such ends into attributes).
// The model is the design model of UC1 (Fig. 1.19, version v2 with the minimum order). Output: generated_uc1.py next to this file.
import java.io.FileWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resource.UMLResource;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class ToPythonIds {
    static PrimitiveType STRING, INTEGER;

    static Property attr(Classifier c, String name, Type t, int lower, int upper) {
        Property p = (c instanceof org.eclipse.uml2.uml.Class k) ? k.createOwnedAttribute(name, t)
                : ((DataType) c).createOwnedAttribute(name, t);
        p.setLower(lower);
        p.setUpper(upper);
        return p;
    }

    static Property id(Classifier c, String name) {
        Property p = attr(c, name, STRING, 1, 1);
        p.addKeyword("id");                       // the keyword "id"; with a profile stereotype the logic is the same
        p.setIsReadOnly(true);
        return p;
    }

    /** Unidirectional association: end roleB is navigable from a (owned by class a), end roleA is owned by the association. */
    static void nav(String name, org.eclipse.uml2.uml.Class a, boolean composite, Type b, String roleB, int lb, int ub, String roleA) {
        Association as = a.createAssociation(true, composite ? AggregationKind.COMPOSITE_LITERAL : AggregationKind.NONE_LITERAL,
                roleB, lb, ub, b, false, AggregationKind.NONE_LITERAL, roleA,
                composite ? 1 : 0, composite ? 1 : LiteralUnlimitedNatural.UNLIMITED);   // the whole of a composition is [1..1]
        as.setName(name);
    }

    static Property idOf(Type t) {
        if (!(t instanceof Classifier c)) return null;
        for (Property p : c.getAttributes()) if (p.hasKeyword("id")) return p;
        return null;
    }

    public static void main(String[] args) throws IOException {
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Model model = UMLFactory.eINSTANCE.createModel();
        model.setName("UC1");
        Package lib = UMLResourcesUtil.load(rs, org.eclipse.emf.common.util.URI.createURI(UMLResource.UML_PRIMITIVE_TYPES_LIBRARY_URI), UMLPackage.Literals.PACKAGE);
        model.createPackageImport(lib);
        STRING = (PrimitiveType) lib.getOwnedType("String");
        INTEGER = (PrimitiveType) lib.getOwnedType("Integer");
        Package dm = model.createNestedPackage("DesignModel");

        DataType money = (DataType) dm.createOwnedType("Money", UMLPackage.Literals.DATA_TYPE);
        attr(money, "kopiykas", INTEGER, 1, 1);
        attr(money, "currency", STRING, 1, 1);
        Enumeration status = dm.createOwnedEnumeration("OrderStatus");
        for (String l : List.of("CREATED", "PAID", "CANCELLED")) status.createOwnedLiteral(l);

        org.eclipse.uml2.uml.Class customer = dm.createOwnedClass("Customer", false);
        id(customer, "id");
        attr(customer, "name", STRING, 1, 1);
        org.eclipse.uml2.uml.Class merchant = dm.createOwnedClass("Merchant", false);
        id(merchant, "id");
        attr(merchant, "name", STRING, 1, 1);
        attr(merchant, "min_order", money, 1, 1);
        org.eclipse.uml2.uml.Class product = dm.createOwnedClass("Product", false);
        id(product, "id");
        attr(product, "name", STRING, 1, 1);
        attr(product, "price", money, 1, 1);
        DataType item = (DataType) dm.createOwnedType("OrderItem", UMLPackage.Literals.DATA_TYPE);
        attr(item, "qty", INTEGER, 1, 1);
        attr(item, "price", money, 1, 1);
        org.eclipse.uml2.uml.Class order = dm.createOwnedClass("Order", false);
        id(order, "number");
        attr(order, "status", status, 0, 1);

        // Navigability follows the design decisions of Fig. 1.19: an order knows its items (composition), customer and merchant;
        // an item knows its product; a product knows its merchant. OrderItem is a data type, so its "product" end becomes an attribute.
        nav("contains", order, true, item, "items", 1, LiteralUnlimitedNatural.UNLIMITED, "order");
        nav("places", order, false, customer, "customer", 1, 1, "order");
        nav("placed at", order, false, merchant, "merchant", 1, 1, "order");
        nav("offers", product, false, merchant, "merchant", 1, 1, "products");
        Property itemProduct = attr(item, "product", product, 1, 1);         // a DataType cannot own an association end the way a Class does
        itemProduct.setAggregation(AggregationKind.NONE_LITERAL);

        List<String> msgs = BuildModel.validate(model);
        System.out.println("Validation of the UC1 design model: issues " + msgs.size());
        msgs.forEach(m -> System.out.println("   " + m));
        String py = toPython(dm);
        try (FileWriter w = new FileWriter(args[0] + "/generated_uc1.py", StandardCharsets.UTF_8)) { w.write(py); }
        System.out.println("Generated generated_uc1.py: lines " + py.split("\n").length);
    }

    static String field(String role, Type t, int lower, int upper, boolean composite, String note) {
        Property id = composite ? null : idOf(t);
        if (id != null && !(t instanceof DataType)) {
            String n = role + "_" + id.getName();
            return upper == 1 ? "    " + n + ": str" + (lower == 0 ? " | None = None" : "") + "  # → " + t.getName() + " by \"id\" (" + note + ")\n"
                    : "    " + n + ": list[str] = field(default_factory=list)  # → " + t.getName() + " by \"id\" (" + note + ")\n";
        }
        String ty = Map.of("String", "str", "Integer", "int").getOrDefault(t.getName(), t.getName());
        return upper == 1 ? "    " + role + ": " + ty + (lower == 0 ? " | None = None" : "") + "  # " + note + "\n"
                : "    " + role + ": list[" + ty + "] = field(default_factory=list)  # " + note + "\n";
    }

    static String toPython(Package p) {
        StringBuilder sb = new StringBuilder("\"\"\"Generated by ToPythonIds (exercise 2.1-4) from the UC1 design model: navigability and \"id\".\"\"\"\n"
                + "from __future__ import annotations\nfrom dataclasses import dataclass, field\nfrom enum import Enum\n");
        for (Type t : p.getOwnedTypes())
            if (t instanceof Enumeration en) {
                sb.append("\n\nclass ").append(en.getName()).append("(Enum):\n");
                for (EnumerationLiteral l : en.getOwnedLiterals())
                    sb.append("    ").append(l.getName()).append(" = \"").append(l.getName().toLowerCase()).append("\"\n");
            }
        for (Type t : p.getOwnedTypes()) {
            if (t instanceof Enumeration || t instanceof Association || !(t instanceof Classifier c)) continue;
            boolean value = t instanceof DataType;
            sb.append("\n\n@dataclass").append(value ? "(frozen=True)" : "").append("\nclass ").append(t.getName()).append(":\n");
            List<String> req = new ArrayList<>(), opt = new ArrayList<>();
            for (Property a : c.getAttributes()) {                 // own attributes + navigable ends owned by the class
                boolean end = a.getAssociation() != null;
                String note = end ? (a.isComposite() ? "composition \"" : "association \"") + a.getAssociation().getName() + "\""
                        : (a.hasKeyword("id") ? "\"id\"" : "attribute");
                if (!end && a.getType() instanceof org.eclipse.uml2.uml.Class) note = "reference attribute";
                String s = field(a.getName(), a.getType(), a.getLower(), a.getUpper(), a.isComposite(), note);
                (a.getLower() >= 1 && a.getUpper() == 1 ? req : opt).add(s);
            }
            req.forEach(sb::append);
            opt.forEach(sb::append);
        }
        return sb.toString();
    }
}
