// Підрозділ 3.2. Мова OCL на наскрізному кейсі засобами Eclipse OCL (з дистрибутива Papyrus).
// Частина A: інваріанти, запити, пре- й постумови для фрагмента моделі предметної області (рівень M1),
//            перевірка на об'єктах рівня M0; типові помилки виразів і відповідь аналізатора.
// Частина B: обмеження профілю ПрофільDDD, записані мовою OCL у контексті метакласів UML (рівень M2),
//            перевірка на моделі domain_ddd.uml.
//
// Використання: java OclDemo <domain_ddd.uml>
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
        // ---------- Частина A: фрагмент моделі предметної області як Ecore (M1) ----------
        EPackage pk = F.createEPackage();
        pk.setName("доставка"); pk.setNsURI("http://lambert.book/delivery"); pk.setNsPrefix("d");
        EEnum статус = F.createEEnum(); статус.setName("СтатусЗамовлення"); pk.getEClassifiers().add(статус);
        int i = 0;
        for (String l : List.of("створено", "оплачено", "готується", "переданоКурʼєру", "доставлено", "скасовано")) {
            EEnumLiteral lit = F.createEEnumLiteral(); lit.setName(l); lit.setValue(i++); статус.getELiterals().add(lit);
        }
        EClass продавець = F.createEClass(); продавець.setName("Продавець"); pk.getEClassifiers().add(продавець);
        attr(продавець, "назва", EcorePackage.Literals.ESTRING);
        EAttribute мін = attr(продавець, "мінімальнаСума", EcorePackage.Literals.EDOUBLE);
        EClass позиція = F.createEClass(); позиція.setName("ПозиціяЗамовлення"); pk.getEClassifiers().add(позиція);
        EAttribute кількість = attr(позиція, "кількість", EcorePackage.Literals.EINT);
        EAttribute ціна = attr(позиція, "ціна", EcorePackage.Literals.EDOUBLE);
        EClass замовлення = F.createEClass(); замовлення.setName("Замовлення"); pk.getEClassifiers().add(замовлення);
        EAttribute номер = attr(замовлення, "номер", EcorePackage.Literals.ESTRING);
        EAttribute ст = attr(замовлення, "статус", статус);
        EReference позиції = ref(замовлення, "позиції", позиція, -1, true);
        EReference прод = ref(замовлення, "продавець", продавець, 1, false);
        EOperation додати = F.createEOperation(); додати.setName("додатиПозицію"); замовлення.getEOperations().add(додати);
        for (Object[] par : new Object[][]{{"кількість", EcorePackage.Literals.EINT}, {"ціна", EcorePackage.Literals.EDOUBLE}}) {
            EParameter p = F.createEParameter(); p.setName((String) par[0]); p.setEType((EClassifier) par[1]);
            додати.getEParameters().add(p);
        }

        OCL ocl = OCL.newInstance();
        OCLHelper<EClassifier, EOperation, EStructuralFeature, Constraint> h = ocl.createOCLHelper();
        h.setContext(замовлення);
        Map<String, String> invs = new LinkedHashMap<>();
        invs.put("І1 непорожнє", "self.позиції->notEmpty()");
        invs.put("І2 кількістьДодатна", "self.позиції->forAll(п | п.кількість > 0)");
        invs.put("І3 ціниНевідʼємні", "self.позиції->forAll(п | п.ціна >= 0)");
        invs.put("В6 мінімальнаСума",
                "self.позиції->collect(п | п.ціна * п.кількість)->sum() >= self.продавець.мінімальнаСума");
        Map<String, Constraint> parsed = new LinkedHashMap<>();
        for (var e : invs.entrySet()) parsed.put(e.getKey(), h.createInvariant(e.getValue()));
        var сума = ocl.createQuery(h.createQuery("self.позиції->collect(п | п.ціна * п.кількість)->sum()"));
        System.out.println("A1. Розібрано інваріантів контексту Замовлення: " + parsed.size() + "; запит /сума — розібрано");

        // об'єкти M0
        EFactory fac = pk.getEFactoryInstance();
        EObject піца = fac.create(продавець); піца.eSet(мін, 200.0);
        Object[][] cases = {{"З-1", new double[][]{{2, 150}, {1, 89}}}, {"З-2", new double[][]{}},
                {"З-3", new double[][]{{0, 150}, {2, 100}}}, {"З-4", new double[][]{{1, 120}}}};
        System.out.println("A2. Перевірка інваріантів на об'єктах M0 (мінімальна сума продавця 200,00):");
        System.out.printf("   %-6s %-8s", "об'єкт", "/сума");
        for (String k : parsed.keySet()) System.out.printf(" %-9s", k.split(" ")[0]);
        System.out.println();
        for (Object[] cs : cases) {
            EObject з = fac.create(замовлення); з.eSet(номер, cs[0]); з.eSet(прод, піца);
            з.eSet(ст, статус.getEEnumLiteral("створено").getInstance());
            @SuppressWarnings("unchecked") List<EObject> list = (List<EObject>) з.eGet(позиції);
            for (double[] p : (double[][]) cs[1]) {
                EObject o = fac.create(позиція); o.eSet(кількість, (int) p[0]); o.eSet(ціна, p[1]); list.add(o);
            }
            System.out.printf("   %-6s %-8s", cs[0], String.format("%.2f", ((Number) сума.evaluate(з)).doubleValue()));
            for (Constraint c : parsed.values()) System.out.printf(" %-9s", ocl.check(з, c) ? "так" : "ПОРУШЕНО");
            System.out.println();
        }

        System.out.println("A3. Пре- й постумови операції Замовлення::додатиПозицію(кількість, ціна):");
        h.setOperationContext(замовлення, додати);
        String pre = "кількість > 0 and ціна >= 0 and self.статус = СтатусЗамовлення::створено";
        String post = "self.позиції->size() = self.позиції@pre->size() + 1";
        h.createPrecondition(pre);
        h.createPostcondition(post);
        System.out.println("   pre:  " + pre + "  — розібрано");
        System.out.println("   post: " + post + "  — розібрано");

        System.out.println("A4. Типові помилки виразів і відповідь аналізатора:");
        h.setContext(замовлення);
        for (String bad : List.of("self.товари->notEmpty()",
                "self.позиції.кількість > 0",
                "self.статус = СтатусЗамовлення::виконано",
                "self.позиції->forAll(п | п.кількість > 0")) {
            try { h.createInvariant(bad); System.out.println("   прийнято: " + bad); }
            catch (ParserException ex) {
                String m = ex.getMessage().replaceAll("\\s+", " ");
                System.out.println("   «" + bad + "»\n      → " + (m.length() > 110 ? m.substring(0, 110) + "…" : m));
            }
        }

        // ---------- A5: розбір повного документа Complete OCL (лістинг 3.5) ----------
        EClass датаЧас = F.createEClass(); датаЧас.setName("ДатаЧас"); pk.getEClassifiers().add(датаЧас);
        attr(датаЧас, "значення", EcorePackage.Literals.ESTRING);
        EClass доставка = F.createEClass(); доставка.setName("Доставка"); pk.getEClassifiers().add(доставка);
        EReference пч = ref(доставка, "плановийЧас", датаЧас, 1, true);
        EReference фч = ref(доставка, "фактичнийЧас", датаЧас, 1, true); фч.setLowerBound(0);
        EAttribute сумаАтр = attr(замовлення, "сума", EcorePackage.Literals.EDOUBLE);
        сумаАтр.setDerived(true); сумаАтр.setTransient(true); сумаАтр.setVolatile(true); сумаАтр.setChangeable(false);
        EPackage.Registry.INSTANCE.put(pk.getNsURI(), pk);
        OCL docOcl = OCL.newInstance();
        String doc = java.nio.file.Files.readString(Path.of(args[0]).resolveSibling("delivery.ocl"));
        try {
            List<Constraint> all = docOcl.parse(new org.eclipse.ocl.OCLInput(doc));
            System.out.println("A5. Документ delivery.ocl розібрано: обмежень і визначень " + all.size());
        } catch (ParserException ex) {
            System.out.println("A5. Документ delivery.ocl: ПОМИЛКА — " + ex.getMessage().replaceAll("\s+", " "));
        }

        // ---------- Частина B: обмеження профілю на рівні метамоделі ----------
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Resource res = rs.getResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()), true);
        Model model = (Model) res.getContents().get(0);
        Package dm = model.getNestedPackage("МодельПредметноїОбласті");
        OCL ocl2 = OCL.newInstance();
        OCLHelper<EClassifier, EOperation, EStructuralFeature, Constraint> h2 = ocl2.createOCLHelper();
        h2.setContext(UMLPackage.Literals.CLASS);
        Constraint ka1 = h2.createInvariant(
                "self.getAppliedStereotype('ПрофільDDD::КоріньАгрегату') <> null implies " +
                "self.getAssociations()->forAll(a | a.memberEnd->forAll(e | " +
                "e.type = self implies e.aggregation <> AggregationKind::composite))");
        Constraint pp1 = h2.createInvariant(
                "self.getAppliedStereotype('ПрофільDDD::ПодіяПредметноїОбласті') <> null implies " +
                "self.ownedAttribute->notEmpty()");
        h2.setContext(UMLPackage.Literals.DATA_TYPE);
        Constraint oz1 = h2.createInvariant(
                "self.getAppliedStereotype('ПрофільDDD::ОбʼєктЗначення') <> null implies " +
                "self.ownedAttribute->forAll(p | not p.type.oclIsKindOf(Class))");
        System.out.println("B1. Обмеження профілю ПрофільDDD (контекст — метакласи UML): розібрано 3");
        report(dm, ocl2, ka1, pp1, oz1);

        System.out.println("B2. Навмисне порушення: «КоріньАгрегату» застосовано до ПозиціяЗамовлення");
        Element part = dm.getOwnedType("ПозиціяЗамовлення");
        Stereotype root = part.getApplicableStereotype("ПрофільDDD::КоріньАгрегату");
        part.applyStereotype(root);
        report(dm, ocl2, ka1, pp1, oz1);
    }

    static void report(Package dm, OCL ocl, Constraint ka1, Constraint pp1, Constraint oz1) {
        int checked = 0;
        StringBuilder bad = new StringBuilder();
        for (Type t : dm.getOwnedTypes()) {
            if (t.eClass() == UMLPackage.Literals.CLASS) {
                checked += 2;
                if (!ocl.check(t, ka1)) bad.append("      КА1 порушено: ").append(t.getName()).append("\n");
                if (!ocl.check(t, pp1)) bad.append("      ПП1 порушено: ").append(t.getName()).append("\n");
            } else if (t.eClass() == UMLPackage.Literals.DATA_TYPE) {
                checked++;
                if (!ocl.check(t, oz1)) bad.append("      ОЗ1 порушено: ").append(t.getName()).append("\n");
            }
        }
        System.out.println("   перевірок: " + checked + "; порушень: " + (bad.length() == 0 ? "0" : ""));
        if (bad.length() > 0) System.out.print(bad);
    }
}
