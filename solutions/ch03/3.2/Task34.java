// Завдання 3.2-3 (правила А1–А5 мовою OCL на метакласах UML) і 3.2-4 (обмеження меж контекстів у профілі).
// Використання: java Task34 <domain_ddd.uml> <ddd.profile.uml> <вихідна_тека>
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
            return "асоціація «" + (a.getName() == null ? "" : a.getName()) + "» "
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
        System.out.println("   перевірок: " + checks + "; порушень: " + bad.values().stream().mapToInt(List::size).sum());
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
            rule("А1 операції", u.getClass_(), "self.ownedOperation->isEmpty()"),
            rule("А1 видимість", u.getProperty(), "self.visibility = VisibilityKind::public"),
            rule("А1 навігованість", u.getAssociation(),
                    "self.navigableOwnedEnd->isEmpty() and self.memberEnd->forAll(e | e.owningAssociation <> null)"),
            rule("А1 залежності", u.getDependency(), "false"),
            rule("А2 тип-клас", u.getProperty(), attr + "(self.type <> null implies not self.type.oclIsKindOf(Class))"),
            rule("А2 зовнішній ключ", u.getProperty(), attr + "(self.name.size() < 2 or "
                    + "(self.name.substring(self.name.size() - 1, self.name.size()) <> 'Id' and "
                    + "self.name.substring(self.name.size() - 1, self.name.size()) <> 'ID'))"),
            rule("А3 тип", u.getProperty(), attr
                    + "(self.type <> null and (self.type.oclIsKindOf(DataType) or self.type.oclIsKindOf(Class)))"),
            rule("А4 композит", u.getAssociation(), "self.memberEnd->forAll(e | e.aggregation = AggregationKind::composite "
                    + "implies self.memberEnd->excluding(e)->forAll(o | o.upper >= 0 and o.upper <= 1))"),
            rule("А5 назва", u.getAssociation(), "self.name <> null and self.name.size() > 0"),
            rule("А5 кратності", u.getAssociation(),
                    "self.memberEnd->forAll(e | e.lowerValue <> null and e.upperValue <> null)"));

        System.out.println("== Завдання 3. А1–А5 мовою OCL: розібрано виразів " + rules.size());
        fresh();
        Model m = (Model) load(args[0]);
        System.out.println(" а) domain_ddd.uml");
        check(m, rules);

        // б) ті самі порушення, що й у violations_a.puml
        fresh();
        m = (Model) load(args[0]);
        Package dm = m.getNestedPackage("МодельПредметноїОбласті");
        Class order = (Class) dm.getOwnedType("Замовлення"), client = (Class) dm.getOwnedType("Клієнт"),
              goods = (Class) dm.getOwnedType("Товар");
        PrimitiveType string = (PrimitiveType) RS.getResource(URI.createURI(
                "pathmap://UML_LIBRARIES/UMLPrimitiveTypes.library.uml"), true).getContents().get(0)
                .eContents().stream().filter(x -> x instanceof PrimitiveType p && p.getName().equals("String"))
                .findFirst().get();
        order.createOwnedOperation("скасувати", null, null);                      // А1 операція
        client.getOwnedAttribute("телефон", null).setVisibility(VisibilityKind.PRIVATE_LITERAL); // А1 видимість
        order.createOwnedAttribute("клієнтId", string);                           // А2 ключ
        order.createOwnedAttribute("покупець", client);                           // А2 тип-клас
        goods.createOwnedAttribute("вага", null);                                 // А3 без типу
        for (Type t : dm.getOwnedTypes()) if (t instanceof Association a) {
            if ("містить".equals(a.getName()))                                    // А4 композит 0..*
                for (Property e : a.getMemberEnds()) if (e.getType() == order) e.setUpper(-1);
            if ("стосується".equals(a.getName())) a.setName(null);                // А5 назва
            if ("оплачується".equals(a.getName())) {                              // А1 навігованість + А5 кратність
                Property end = a.getMemberEnds().get(0);
                a.getNavigableOwnedEnds().add(end);
                end.setLowerValue(null);
                end.setUpperValue(null);
            }
        }
        System.out.println(" б) модель із 9 внесеними порушеннями");
        check(m, rules);

        System.out.println("== Завдання 4. Обмеження меж обмежених контекстів у профілі");
        fresh();
        Profile pr = (Profile) load(args[1]);
        Stereotype ctx = pr.getOwnedStereotype("ОбмеженийКонтекст");
        // контекст обмеження — Association: заборонено, щоб кінці лежали в різних контекстах
        String body = "self.memberEnd.type->collect(t | t.allOwningPackages()->select(p | "
                + "p.getAppliedStereotype('ПрофільDDD::ОбмеженийКонтекст') <> null))->asSet()->size() <= 1";
        org.eclipse.uml2.uml.Constraint decl = ctx.createOwnedRule("асоціаціїНеПеретинаютьКонтексти");
        OpaqueExpression spec = (OpaqueExpression) decl.createSpecification("вираз", null, u.getOpaqueExpression());
        spec.getLanguages().add("OCL");
        spec.getBodies().add("context UML::Association inv: " + body);
        pr.define();
        var prRes = RS.createResource(URI.createFileURI(Path.of(args[2], "ddd_ctx.profile.uml").toAbsolutePath().toString()));
        EObject copy = pr;
        pr.eResource().setURI(prRes.getURI());
        pr.eResource().save(Map.of());
        System.out.println("   обмеження збережено в профілі: ddd_ctx.profile.uml (стереотип.ownedRule, мова OCL)");
        // вираз береться з профілю, а не з коду
        String stored = ((OpaqueExpression) ctx.getOwnedRules().get(0).getSpecification()).getBodies().get(0)
                .replaceFirst("^context UML::Association inv: ", "");
        Rule boundary = rule("МК1", u.getAssociation(), stored);

        Model two = UMLFactory.eINSTANCE.createModel();
        two.setName("ДваКонтексти");
        var res = RS.createResource(URI.createFileURI(Path.of(args[2], "two_contexts.uml").toAbsolutePath().toString()));
        res.getContents().add(two);
        two.applyProfile(pr);
        Package orders = two.createNestedPackage("Замовлення"), delivery = two.createNestedPackage("Доставка"),
                shared = two.createNestedPackage("СпільнеЯдро"), sub = orders.createNestedPackage("Оплата");
        for (Package p : List.of(orders, delivery)) p.applyStereotype(ctx);
        Class o = orders.createOwnedClass("Замовлення", false), item = orders.createOwnedClass("Позиція", false),
              pay = sub.createOwnedClass("Платіж", false), d = delivery.createOwnedClass("Доставка", false),
              courier = delivery.createOwnedClass("Курʼєр", false), money = shared.createOwnedClass("Адреса", false);
        link(o, item, "містить");
        link(o, pay, "оплачується (вкладений пакет того самого контексту)");
        link(d, courier, "виконується");
        link(o, money, "доставляється за (спільне ядро)");
        System.out.println(" а) дозволені асоціації");
        check(two, List.of(boundary));
        link(o, d, "доставляється — ЗАБОРОНЕНА");
        link(pay, courier, "отримуєГотівку — ЗАБОРОНЕНА з вкладеного пакета");
        System.out.println(" б) додано дві асоціації між контекстами");
        check(two, List.of(boundary));
        res.save(Map.of());
    }

    static void link(Class a, Class b, String name) {
        Association x = a.createAssociation(false, AggregationKind.NONE_LITERAL, "b", 0, -1, b,
                false, AggregationKind.NONE_LITERAL, "a", 1, 1);
        x.setName(name);
    }
}
