// Exercises 3.2-3 (rules A1–A5 in OCL on UML metaclasses) and 3.2-4 (context boundary constraint in a profile).
// Usage: java Task34 <domain_ddd.uml> <ddd.profile.uml> <output_dir>
import java.nio.file.Path;
import java.util.*;

import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.*;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.EcoreUtil;
import org.eclipse.ocl.ecore.Constraint;
import org.eclipse.ocl.ecore.OCL;
import org.eclipse.ocl.helper.OCLHelper;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Class;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class Task34 {
    static OCL ocl = OCL.newInstance();

    record Rule(String code, EClass context, String text, Constraint c) {}

    static Rule rule(String code, EClass ctx, String text) {
        try {
            OCLHelper<EClassifier, EOperation, EStructuralFeature, Constraint> h = ocl.createOCLHelper();
            h.setContext(ctx);
            return new Rule(code, ctx, text, h.createInvariant(text));
        } catch (Exception e) {
            throw new RuntimeException(code + ": " + e.getMessage());
        }
    }

    static String label(EObject o) {
        if (o instanceof Property p)
            return ((NamedElement) p.getOwner()).getName() + "." + p.getName();
        if (o instanceof Association a)
            return "association «" + (a.getName() == null ? "" : a.getName()) + "» "
                    + a.getEndTypes().stream().map(NamedElement::getName).toList();
        return o instanceof NamedElement n ? n.getName() : o.eClass().getName();
    }

    static void check(Model m, List<Rule> rules) {
        Map<String, List<String>> bad = new TreeMap<>();
        int checks = 0;
        for (Iterator<EObject> it = m.eAllContents(); it.hasNext(); ) {
            EObject o = it.next();
            for (Rule r : rules)
                if (r.context().isInstance(o)) {
                    checks++;
                    if (!ocl.check(o, r.c())) bad.computeIfAbsent(r.code(), k -> new ArrayList<>()).add(label(o));
                }
        }
        System.out.println("   checks: " + checks + "; violations: " + bad.values().stream().mapToInt(List::size).sum());
        bad.forEach((k, v) -> System.out.println("   [" + k + "] " + String.join("; ", v)));
    }

    static ResourceSet RS;

    static Package load(String path) {
        return (Package) RS.getResource(URI.createFileURI(Path.of(path).toAbsolutePath().toString()), true)
                .getContents().get(0);
    }

    static void fresh() {
        RS = new ResourceSetImpl();
        UMLResourcesUtil.init(RS);
    }

    public static void main(String[] args) throws Exception {
        UMLPackage u = UMLPackage.eINSTANCE;
        String attr = "self.association = null and self.owner.oclIsKindOf(Classifier) implies ";
        List<Rule> rules = List.of(
            rule("A1 operations", u.getClass_(), "self.ownedOperation->isEmpty()"),
            rule("A1 visibility", u.getProperty(), "self.visibility = VisibilityKind::public"),
            rule("A1 navigability", u.getAssociation(),
                    "self.navigableOwnedEnd->isEmpty() and self.memberEnd->forAll(e | e.owningAssociation <> null)"),
            rule("A1 dependencies", u.getDependency(), "false"),
            rule("A2 class type", u.getProperty(), attr + "(self.type <> null implies not self.type.oclIsKindOf(Class))"),
            rule("A2 foreign key", u.getProperty(), attr + "(self.name.size() < 2 or "
                    + "(self.name.substring(self.name.size() - 1, self.name.size()) <> 'Id' and "
                    + "self.name.substring(self.name.size() - 1, self.name.size()) <> 'ID'))"),
            rule("A3 type", u.getProperty(), attr
                    + "(self.type <> null and (self.type.oclIsKindOf(DataType) or self.type.oclIsKindOf(Class)))"),
            rule("A4 composite", u.getAssociation(), "self.memberEnd->forAll(e | e.aggregation = AggregationKind::composite "
                    + "implies self.memberEnd->excluding(e)->forAll(o | o.upper >= 0 and o.upper <= 1))"),
            rule("A5 name", u.getAssociation(), "self.name <> null and self.name.size() > 0"),
            rule("A5 multiplicities", u.getAssociation(),
                    "self.memberEnd->forAll(e | e.lowerValue <> null and e.upperValue <> null)"));

        System.out.println("== Exercise 3. A1–A5 in OCL: expressions parsed: " + rules.size());
        fresh();
        Model m = (Model) load(args[0]);
        System.out.println(" a) domain_ddd.uml");
        check(m, rules);

        // b) the same violations as in violations_a.puml
        fresh();
        m = (Model) load(args[0]);
        Package dm = m.getNestedPackage("DomainModel");
        Class order = (Class) dm.getOwnedType("Order"), client = (Class) dm.getOwnedType("Customer"),
              goods = (Class) dm.getOwnedType("Product");
        PrimitiveType string = (PrimitiveType) RS.getResource(URI.createURI(
                "pathmap://UML_LIBRARIES/UMLPrimitiveTypes.library.uml"), true).getContents().get(0)
                .eContents().stream().filter(x -> x instanceof PrimitiveType p && p.getName().equals("String"))
                .findFirst().get();
        order.createOwnedOperation("cancel", null, null);                         // A1 operation
        client.getOwnedAttribute("phone", null).setVisibility(VisibilityKind.PRIVATE_LITERAL);   // A1 visibility
        order.createOwnedAttribute("customerId", string);                         // A2 key
        order.createOwnedAttribute("buyer", client);                              // A2 class type
        goods.createOwnedAttribute("weight", null);                               // A3 no type
        for (Type t : dm.getOwnedTypes()) if (t instanceof Association a) {
            if ("contains".equals(a.getName()))                                   // A4 composite 0..*
                for (Property e : a.getMemberEnds()) if (e.getType() == order) e.setUpper(-1);
            if ("applies".equals(a.getName())) a.setName(null);                   // A5 name
            if ("paid by".equals(a.getName())) {                                  // A1 navigability + A5 multiplicity
                Property end = a.getMemberEnds().get(0);
                a.getNavigableOwnedEnds().add(end);
                end.setLowerValue(null);
                end.setUpperValue(null);
            }
        }
        System.out.println(" b) model with 9 injected violations");
        check(m, rules);

        System.out.println("== Exercise 4. Bounded context boundary constraint in the profile");
        fresh();
        Profile pr = (Profile) load(args[1]);
        Stereotype ctx = pr.getOwnedStereotype("BoundedContext");
        // the constraint context is Association: its ends must not lie in different contexts
        String body = "self.memberEnd.type->collect(t | t.allOwningPackages()->select(p | "
                + "p.getAppliedStereotype('DDDProfile::BoundedContext') <> null))->asSet()->size() <= 1";
        org.eclipse.uml2.uml.Constraint decl = ctx.createOwnedRule("associationsDoNotCrossContexts");
        OpaqueExpression spec = (OpaqueExpression) decl.createSpecification("expression", null, u.getOpaqueExpression());
        spec.getLanguages().add("OCL");
        spec.getBodies().add("context UML::Association inv: " + body);
        pr.define();
        var prRes = RS.createResource(URI.createFileURI(Path.of(args[2], "ddd_ctx.profile.uml").toAbsolutePath().toString()));
        EObject copy = pr;
        pr.eResource().setURI(prRes.getURI());
        pr.eResource().save(Map.of());
        System.out.println("   constraint saved in the profile: ddd_ctx.profile.uml (stereotype.ownedRule, OCL language)");
        // the expression is taken from the profile, not from the code
        String stored = ((OpaqueExpression) ctx.getOwnedRules().get(0).getSpecification()).getBodies().get(0)
                .replaceFirst("^context UML::Association inv: ", "");
        Rule boundary = rule("BC1", u.getAssociation(), stored);

        Model two = UMLFactory.eINSTANCE.createModel();
        two.setName("TwoContexts");
        var res = RS.createResource(URI.createFileURI(Path.of(args[2], "two_contexts.uml").toAbsolutePath().toString()));
        res.getContents().add(two);
        two.applyProfile(pr);
        Package orders = two.createNestedPackage("Ordering"), delivery = two.createNestedPackage("Delivery"),
                shared = two.createNestedPackage("SharedKernel"), sub = orders.createNestedPackage("Payments");
        for (Package p : List.of(orders, delivery)) p.applyStereotype(ctx);
        Class o = orders.createOwnedClass("Order", false), item = orders.createOwnedClass("OrderItem", false),
              pay = sub.createOwnedClass("Payment", false), d = delivery.createOwnedClass("Delivery", false),
              courier = delivery.createOwnedClass("Courier", false), money = shared.createOwnedClass("Address", false);
        link(o, item, "contains");
        link(o, pay, "paid by (nested package of the same context)");
        link(d, courier, "performed by");
        link(o, money, "delivered to (shared kernel)");
        System.out.println(" a) allowed associations");
        check(two, List.of(boundary));
        link(o, d, "delivered by — FORBIDDEN");
        link(pay, courier, "collectsCash — FORBIDDEN, from a nested package");
        System.out.println(" b) two associations between contexts added");
        check(two, List.of(boundary));
        res.save(Map.of());
    }

    static void link(Class a, Class b, String name) {
        Association x = a.createAssociation(false, AggregationKind.NONE_LITERAL, "b", 0, -1, b,
                false, AggregationKind.NONE_LITERAL, "a", 1, 1);
        x.setName(name);
    }
}
