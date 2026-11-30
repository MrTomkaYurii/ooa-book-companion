// Завдання 3.1-1, 3.1-2, 3.1-3.
// Використання: java Task31 <domain_v2.uml> <ddd.profile.uml книги> <вихідна_тека>
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.EClass;
import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.emf.ecore.util.EcoreUtil;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Class;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resource.UMLResource;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class Task31 {
    static ResourceSet RS;

    static Set<String> ancestors(EClass c) {
        Set<String> acc = new LinkedHashSet<>();
        for (EClass s : c.getESuperTypes())
            if (s.getEPackage() == UMLPackage.eINSTANCE) { acc.add(s.getName()); acc.addAll(ancestors(s)); }
        return acc;
    }

    static Class meta(String name) {
        return (Class) ((Package) RS.getResource(URI.createURI(UMLResource.UML_METAMODEL_URI), true)
                .getContents().get(0)).getOwnedType(name);
    }

    static long problems(EObject root) {
        return Diagnostician.INSTANCE.validate(root).getChildren().stream()
                .filter(c -> c.getSeverity() >= Diagnostic.WARNING).count();
    }

    static Stereotype stereo(Profile pr, String name, String metaclass) {
        Stereotype s = pr.createOwnedStereotype(name, false);
        Class m = meta(metaclass);
        pr.createMetaclassReference(m);
        s.createExtension(m, false);
        return s;
    }

    static String applicable(Element e, String label, Stereotype s) {
        return "   «" + s.getName() + "» → " + label + " (" + e.eClass().getName() + "): " + e.isStereotypeApplicable(s);
    }

    static ResourceSet fresh() {
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        return rs;
    }

    static Package load(String path) {
        return (Package) RS.getResource(URI.createFileURI(Path.of(path).toAbsolutePath().toString()), true)
                .getContents().get(0);
    }

    static void save(EObject root, Path file) throws Exception {
        Resource r = root.eResource();
        if (r == null) { r = RS.createResource(URI.createFileURI(file.toAbsolutePath().toString())); r.getContents().add(root); }
        else r.setURI(URI.createFileURI(file.toAbsolutePath().toString()));
        r.save(Map.of());
    }

    public static void main(String[] args) throws Exception {
        UMLPackage p = UMLPackage.eINSTANCE;
        System.out.println("== Завдання 1. Предки метакласів");
        Map<String, Set<String>> all = new LinkedHashMap<>();
        for (EClass c : List.of(p.getClass_(), p.getAssociation(), p.getStateMachine(), p.getUseCase()))
            all.put(c.getName(), ancestors(c));
        Set<String> common = null;
        for (var e : all.entrySet()) if (!e.getKey().equals("Class")) {
            if (common == null) common = new LinkedHashSet<>(e.getValue()); else common.retainAll(e.getValue());
        }
        System.out.println("   спільні для Association, StateMachine, UseCase (" + common.size() + "): " + common);
        for (var e : all.entrySet()) {
            Set<String> own = new LinkedHashSet<>(e.getValue());
            own.removeAll(common);
            System.out.println("   " + e.getKey() + ": предків " + e.getValue().size() + "; понад спільні: " + own);
        }
        for (EClass c : List.of(p.getAssociation(), p.getStateMachine(), p.getUseCase(), p.getBehavior(), p.getClass_()))
            System.out.println("   прямі суперкласи " + c.getName() + ": "
                    + c.getESuperTypes().stream().map(EClass::getName).toList());

        System.out.println("== Завдання 2. Стереотип «Репозиторій»");
        RS = fresh();
        Profile pr = (Profile) load(args[1]);
        Path outDir = Path.of(args[2]);
        int before = Files.readAllLines(Path.of(args[1])).size();
        // профіль уже визначений у файлі: змінюємо й визначаємо повторно (нова версія визначення)
        Stereotype repo = stereo(pr, "Репозиторій", "Interface");
        repo.createOwnedAttribute("агрегат", meta("Class"));
        pr.define();
        System.out.println("   зауважень валідації профілю: " + problems(pr));
        Path prFile = outDir.resolve("ddd_repo.profile.uml");
        save(pr, prFile);
        Model model = (Model) load(args[0]);
        Package dm = model.getNestedPackage("МодельПредметноїОбласті");
        model.applyProfile(pr);
        Interface iface = dm.createOwnedInterface("РепозиторійЗамовлень");
        Class order = (Class) dm.getOwnedType("Замовлення");
        iface.applyStereotype(repo);
        // тег типу metaclass Class приймає елемент метакласу Class — клас моделі M1
        iface.setValue(repo, "агрегат", order);
        System.out.println("   застосовано; агрегат = " + ((Class) iface.getValue(repo, "агрегат")).getName());
        System.out.println("   чи застосовний «Репозиторій» до класу Замовлення: " + order.isStereotypeApplicable(repo));
        System.out.println("   зауважень валідації моделі: " + problems(model));
        Path mFile = outDir.resolve("domain_repo.uml");
        save(model, mFile);
        System.out.println("   профіль: рядків " + before + " → " + Files.readAllLines(prFile).size()
                + "; модель: рядків " + Files.readAllLines(mFile).size());
        for (String line : Files.readAllLines(mFile))
            if (line.contains(":Репозиторій") || line.contains("uml:Interface")) System.out.println("   XMI: " + line.trim());

        System.out.println("== Завдання 3. Застосовність «КоріньАгрегату»");
        RS = fresh();
        Profile pr1 = (Profile) load(args[1]);
        Model m1 = (Model) load(args[0]);
        Package d1 = m1.getNestedPackage("МодельПредметноїОбласті");
        m1.applyProfile(pr1);
        Stereotype root = pr1.getOwnedStereotype("КоріньАгрегату");
        System.out.println(applicable(d1.getOwnedType("Замовлення"), "Замовлення", root));
        System.out.println(applicable(d1.getOwnedType("СтатусЗамовлення"), "СтатусЗамовлення", root));
        System.out.println(applicable(d1, "пакет МодельПредметноїОбласті", root));

        // той самий стереотип, але розширює Classifier
        RS = fresh();
        Profile pr2 = UMLFactory.eINSTANCE.createProfile();
        pr2.setName("ПрофільDDD2");
        pr2.setURI("http://lambert.book/profiles/ddd2");
        Stereotype wide = stereo(pr2, "КоріньАгрегату", "Classifier");
        pr2.define();
        save(pr2, outDir.resolve("ddd_classifier.profile.uml"));
        Model m2 = (Model) load(args[0]);
        Package d2 = m2.getNestedPackage("МодельПредметноїОбласті");
        m2.applyProfile(pr2);
        Interface i2 = d2.createOwnedInterface("РепозиторійЗамовлень");
        System.out.println("   — якщо стереотип розширює Classifier:");
        for (String n : List.of("Замовлення", "СтатусЗамовлення", "Гроші"))
            System.out.println(applicable(d2.getOwnedType(n), n, wide));
        System.out.println(applicable(i2, "РепозиторійЗамовлень", wide));
        System.out.println(applicable(d2, "пакет", wide));
        int yes = 0, total = 0;
        for (Type t : d2.getOwnedTypes()) if (t instanceof Association a) { total++; if (a.isStereotypeApplicable(wide)) yes++; }
        System.out.println("   асоціації, до яких він став застосовним: " + yes + " з " + total);
        int concrete = 0, conc2 = 0;
        for (var c : UMLPackage.eINSTANCE.getEClassifiers())
            if (c instanceof EClass ec && !ec.isAbstract()) {
                if (UMLPackage.Literals.CLASS.isSuperTypeOf(ec)) concrete++;
                if (UMLPackage.Literals.CLASSIFIER.isSuperTypeOf(ec)) conc2++;
            }
        System.out.println("   конкретних метакласів, охоплених розширенням: Class — " + concrete + ", Classifier — " + conc2);
    }
}
