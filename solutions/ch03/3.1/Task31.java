// Exercises 3.1-1, 3.1-2, 3.1-3.
// Usage: java Task31 <domain_v2.uml> <the book's ddd.profile.uml> <output_dir>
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
        System.out.println("== Exercise 1. Ancestors of metaclasses");
        Map<String, Set<String>> all = new LinkedHashMap<>();
        for (EClass c : List.of(p.getClass_(), p.getAssociation(), p.getStateMachine(), p.getUseCase()))
            all.put(c.getName(), ancestors(c));
        Set<String> common = null;
        for (var e : all.entrySet()) if (!e.getKey().equals("Class")) {
            if (common == null) common = new LinkedHashSet<>(e.getValue()); else common.retainAll(e.getValue());
        }
        System.out.println("   common to Association, StateMachine, UseCase (" + common.size() + "): " + common);
        for (var e : all.entrySet()) {
            Set<String> own = new LinkedHashSet<>(e.getValue());
            own.removeAll(common);
            System.out.println("   " + e.getKey() + ": ancestors " + e.getValue().size() + "; beyond the common ones: " + own);
        }
        for (EClass c : List.of(p.getAssociation(), p.getStateMachine(), p.getUseCase(), p.getBehavior(), p.getClass_()))
            System.out.println("   direct superclasses of " + c.getName() + ": "
                    + c.getESuperTypes().stream().map(EClass::getName).toList());

        System.out.println("== Exercise 2. The «Repository» stereotype");
        RS = fresh();
        Profile pr = (Profile) load(args[1]);
        Path outDir = Path.of(args[2]);
        int before = Files.readAllLines(Path.of(args[1])).size();
        // the profile in the file is already defined: change it and define again (a new version of the definition)
        Stereotype repo = stereo(pr, "Repository", "Interface");
        repo.createOwnedAttribute("aggregate", meta("Class"));
        pr.define();
        System.out.println("   profile validation warnings: " + problems(pr));
        Path prFile = outDir.resolve("ddd_repo.profile.uml");
        save(pr, prFile);
        Model model = (Model) load(args[0]);
        Package dm = model.getNestedPackage("DomainModel");
        model.applyProfile(pr);
        Interface iface = dm.createOwnedInterface("OrderRepository");
        Class order = (Class) dm.getOwnedType("Order");
        iface.applyStereotype(repo);
        // a tag typed by the metaclass Class takes an instance of Class, i.e. a class of the M1 model
        iface.setValue(repo, "aggregate", order);
        System.out.println("   applied; aggregate = " + ((Class) iface.getValue(repo, "aggregate")).getName());
        System.out.println("   is «Repository» applicable to class Order: " + order.isStereotypeApplicable(repo));
        System.out.println("   model validation warnings: " + problems(model));
        Path mFile = outDir.resolve("domain_repo.uml");
        save(model, mFile);
        System.out.println("   profile: lines " + before + " → " + Files.readAllLines(prFile).size()
                + "; model: lines " + Files.readAllLines(mFile).size());
        for (String line : Files.readAllLines(mFile))
            if (line.contains(":Repository") || line.contains("uml:Interface")) System.out.println("   XMI: " + line.trim());

        System.out.println("== Exercise 3. Applicability of «AggregateRoot»");
        RS = fresh();
        Profile pr1 = (Profile) load(args[1]);
        Model m1 = (Model) load(args[0]);
        Package d1 = m1.getNestedPackage("DomainModel");
        m1.applyProfile(pr1);
        Stereotype root = pr1.getOwnedStereotype("AggregateRoot");
        System.out.println(applicable(d1.getOwnedType("Order"), "Order", root));
        System.out.println(applicable(d1.getOwnedType("OrderStatus"), "OrderStatus", root));
        System.out.println(applicable(d1, "package DomainModel", root));

        // the same stereotype, but extending Classifier
        RS = fresh();
        Profile pr2 = UMLFactory.eINSTANCE.createProfile();
        pr2.setName("DDDProfile2");
        pr2.setURI("http://lambert.book/profiles/ddd2");
        Stereotype wide = stereo(pr2, "AggregateRoot", "Classifier");
        pr2.define();
        save(pr2, outDir.resolve("ddd_classifier.profile.uml"));
        Model m2 = (Model) load(args[0]);
        Package d2 = m2.getNestedPackage("DomainModel");
        m2.applyProfile(pr2);
        Interface i2 = d2.createOwnedInterface("OrderRepository");
        System.out.println("   — if the stereotype extends Classifier:");
        for (String n : List.of("Order", "OrderStatus", "Money"))
            System.out.println(applicable(d2.getOwnedType(n), n, wide));
        System.out.println(applicable(i2, "OrderRepository", wide));
        System.out.println(applicable(d2, "package", wide));
        int yes = 0, total = 0;
        for (Type t : d2.getOwnedTypes()) if (t instanceof Association a) { total++; if (a.isStereotypeApplicable(wide)) yes++; }
        System.out.println("   associations it became applicable to: " + yes + " of " + total);
        int concrete = 0, conc2 = 0;
        for (var c : UMLPackage.eINSTANCE.getEClassifiers())
            if (c instanceof EClass ec && !ec.isAbstract()) {
                if (UMLPackage.Literals.CLASS.isSuperTypeOf(ec)) concrete++;
                if (UMLPackage.Literals.CLASSIFIER.isSuperTypeOf(ec)) conc2++;
            }
        System.out.println("   concrete metaclasses covered by the extension: Class — " + concrete + ", Classifier — " + conc2);
    }
}
