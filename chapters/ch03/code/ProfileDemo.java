// Підрозділ 3.1. Профіль UML для наскрізного кейсу: стереотипи тактичного DDD (підрозділ 5.3),
// визначення профілю, застосування до моделі предметної області, теговані значення, перевірка
// застосовності і валідація; збереження профілю й моделі у XMI.
//
// Використання: java ProfileDemo <domain_v2.uml> <вихідна_тека>
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.emf.ecore.xmi.XMLResource;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Class;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resource.UMLResource;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class ProfileDemo {
    static ResourceSet RS;

    static Stereotype stereotype(Profile pr, String name, String metaclass) {
        Stereotype s = pr.createOwnedStereotype(name, false);
        org.eclipse.uml2.uml.Class meta = (org.eclipse.uml2.uml.Class) ((Package) RS.getResource(
                URI.createURI(UMLResource.UML_METAMODEL_URI), true).getContents().get(0)).getOwnedType(metaclass);
        pr.createMetaclassReference(meta);
        s.createExtension(meta, false);
        return s;
    }

    static long problems(EObject root) {
        Diagnostic d = Diagnostician.INSTANCE.validate(root);
        d.getChildren().stream().filter(c -> c.getSeverity() >= Diagnostic.WARNING)
                .forEach(c -> System.out.println("      " + c.getMessage()));
        return d.getChildren().stream().filter(c -> c.getSeverity() >= Diagnostic.WARNING).count();
    }

    public static void main(String[] args) throws Exception {
        RS = new ResourceSetImpl();
        UMLResourcesUtil.init(RS);
        Package lib = (Package) RS.getResource(URI.createURI(UMLResource.UML_PRIMITIVE_TYPES_LIBRARY_URI), true)
                .getContents().get(0);
        PrimitiveType string = (PrimitiveType) lib.getOwnedType("String");
        PrimitiveType bool = (PrimitiveType) lib.getOwnedType("Boolean");

        // ---------- M2-розширення: профіль ----------
        Profile pr = UMLFactory.eINSTANCE.createProfile();
        pr.setName("ПрофільDDD");
        pr.setURI("http://lambert.book/profiles/ddd");
        pr.createElementImport(string);
        pr.createElementImport(bool);
        Stereotype root = stereotype(pr, "КоріньАгрегату", "Class");
        root.createOwnedAttribute("межаТранзакції", bool).setDefault("true");
        Stereotype value = stereotype(pr, "ОбʼєктЗначення", "DataType");
        Stereotype event = stereotype(pr, "ПодіяПредметноїОбласті", "Class");
        event.createOwnedAttribute("джерело", string);
        Stereotype context = stereotype(pr, "ОбмеженийКонтекст", "Package");
        context.createOwnedAttribute("команда", string);
        System.out.println("1. Профіль " + pr.getName() + ": стереотипів " + pr.getOwnedStereotypes().size());
        for (Stereotype s : pr.getOwnedStereotypes()) {
            StringBuilder tags = new StringBuilder();
            for (Property a : s.getOwnedAttributes())
                if (a.getAssociation() == null) tags.append(a.getName()).append(" : ").append(a.getType().getName()).append("; ");
            System.out.printf("   «%s» розширює %s%s%n", s.getName(), s.getExtendedMetaclasses().get(0).getName(),
                    tags.length() > 0 ? "; теговані значення: " + tags.toString().replaceAll("; $", "") : "");
        }
        pr.define();   // профіль → Ecore-визначення (необхідно для застосування)
        Resource pres = RS.createResource(URI.createFileURI(Path.of(args[1], "ddd.profile.uml").toAbsolutePath().toString()));
        pres.getContents().add(pr);
        pres.save(Map.of(XMLResource.OPTION_ENCODING, "UTF-8"));
        System.out.println("2. Профіль визначено і збережено: ddd.profile.uml; зауважень валідації " + problems(pr));

        // ---------- застосування до моделі M1 ----------
        Resource mres = RS.getResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()), true);
        Model model = (Model) mres.getContents().get(0);
        Package dm = model.getNestedPackage("МодельПредметноїОбласті");
        model.applyProfile(pr);
        Class подія = dm.createOwnedClass("ЗамовленняОплачено", false);
        подія.createOwnedAttribute("номерЗамовлення", string);
        int applied = 0;
        for (String n : List.of("Замовлення", "Продавець", "Клієнт", "Курʼєр")) {
            Element e = dm.getOwnedType(n);
            e.applyStereotype(root);
            applied++;
        }
        for (String n : List.of("Гроші", "Адреса", "ДатаЧас")) { dm.getOwnedType(n).applyStereotype(value); applied++; }
        подія.applyStereotype(event);
        подія.setValue(event, "джерело", "Платежі");
        dm.applyStereotype(context);
        dm.setValue(context, "команда", "Замовлення");
        applied += 2;
        System.out.println("3. Профіль застосовано до моделі; стереотипів застосовано: " + applied);
        System.out.println("   «КоріньАгрегату».межаТранзакції для Замовлення (за замовчуванням): "
                + dm.getOwnedType("Замовлення").getValue(root, "межаТранзакції"));

        // ---------- спроба застосувати стереотип до метакласу, якого він не розширює ----------
        Element order = dm.getOwnedType("Замовлення");
        System.out.println("4. Чи можна застосувати «ОбʼєктЗначення» до класу Замовлення? "
                + order.isStereotypeApplicable(value));
        try {
            order.applyStereotype(value);
        } catch (IllegalArgumentException ex) {
            System.out.println("   applyStereotype відхилено: " + ex.getMessage());
        }

        System.out.println("5. Валідація моделі з застосованим профілем: зауважень " + problems(model));
        mres.setURI(URI.createFileURI(Path.of(args[1], "domain_ddd.uml").toAbsolutePath().toString()));
        mres.save(Map.of(XMLResource.OPTION_ENCODING, "UTF-8"));
        long apps = mres.getContents().stream().filter(o -> !(o instanceof Model)).count();
        System.out.println("6. Збережено domain_ddd.uml: кореневих об'єктів застосувань стереотипів " + apps
                + "; рядків " + Files.readAllLines(Path.of(args[1], "domain_ddd.uml")).size());
    }
}
