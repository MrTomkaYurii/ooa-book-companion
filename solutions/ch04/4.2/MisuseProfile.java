// Exercise 4.2-3. A misuse case profile (after Sindre and Opdahl) and its application.
// Usage: java MisuseProfile <output_dir>
import java.nio.file.Path;
import java.util.*;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Class;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resource.UMLResource;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class MisuseProfile {
    static ResourceSet RS = new ResourceSetImpl();

    static Stereotype stereo(Profile pr, String name, String metaclass) {
        Stereotype s = pr.createOwnedStereotype(name, false);
        Class m = (Class) ((Package) RS.getResource(URI.createURI(UMLResource.UML_METAMODEL_URI), true)
                .getContents().get(0)).getOwnedType(metaclass);
        pr.createMetaclassReference(m);
        s.createExtension(m, false);
        return s;
    }

    static long problems(EObject o) {
        List<Diagnostic> list = Diagnostician.INSTANCE.validate(o).getChildren().stream()
                .filter(c -> c.getSeverity() >= Diagnostic.WARNING).toList();
        list.forEach(c -> System.out.println("      " + c.getMessage()));
        return list.size();
    }

    static void save(EObject o, Path p) throws Exception {
        Resource r = RS.createResource(URI.createFileURI(p.toAbsolutePath().toString()));
        r.getContents().add(o);
        r.save(Map.of());
    }

    public static void main(String[] args) throws Exception {
        UMLResourcesUtil.init(RS);
        Profile pr = UMLFactory.eINSTANCE.createProfile();
        pr.setName("MisuseProfile");
        pr.setURI("http://lambert.book/profiles/misuse/1.0");
        Stereotype misuser = stereo(pr, "misuser", "Actor");
        Stereotype misuse = stereo(pr, "misuseCase", "UseCase");
        Stereotype threatens = stereo(pr, "threatens", "Dependency");
        Stereotype mitigates = stereo(pr, "mitigates", "Dependency");
        pr.define();
        save(pr, Path.of(args[0], "misuse.profile.uml"));
        System.out.println("1. Profile: stereotypes " + pr.getOwnedStereotypes().size() + "; warnings " + problems(pr));

        Model m = UMLFactory.eINSTANCE.createModel();
        m.setName("DeliverySecurity");
        save(m, Path.of(args[0], "misuse_model.uml"));
        m.applyProfile(pr);
        Component subj = (Component) m.createPackagedElement("Delivery platform", UMLPackage.Literals.COMPONENT);
        Actor courier = (Actor) m.createPackagedElement("Courier", UMLPackage.Literals.ACTOR);
        Actor bad = (Actor) m.createPackagedElement("Misuser", UMLPackage.Literals.ACTOR);
        Map<String, UseCase> uc = new LinkedHashMap<>();
        for (String n : List.of("UC8 Pick up order", "UC11 Identify order",
                "UC14 Block code guessing", "MU1 Pick up someone else's order")) {
            UseCase u = subj.createOwnedUseCase(n);
            u.getSubjects().add(subj);
            uc.put(n.split(" ")[0], u);
        }
        for (Object[] link : new Object[][]{{courier, "UC8"}, {bad, "MU1"}})
            ((Type) link[0]).createAssociation(true, AggregationKind.NONE_LITERAL, null, 0, 1, uc.get(link[1]),
                    true, AggregationKind.NONE_LITERAL, null, 0, 1);
        uc.get("UC8").createInclude(null, uc.get("UC11"));
        bad.applyStereotype(misuser);
        uc.get("MU1").applyStereotype(misuse);
        dependency(m, uc.get("MU1"), uc.get("UC8"), threatens);
        dependency(m, uc.get("UC11"), uc.get("MU1"), mitigates);
        dependency(m, uc.get("UC14"), uc.get("MU1"), mitigates);
        System.out.println("2. Model with the applied profile: warnings " + problems(m));
        System.out.println("3. Applicability: «misuser» → Courier (Actor): " + courier.isStereotypeApplicable(misuser)
                + "; → UC8 (UseCase): " + uc.get("UC8").isStereotypeApplicable(misuser)
                + "; «misuseCase» → MU1: " + uc.get("MU1").isStereotypeApplicable(misuse)
                + "; «threatens» → include: " + uc.get("UC8").getIncludes().get(0).isStereotypeApplicable(threatens));
        System.out.println("4. Every misuse case has at least one «mitigates»:");
        for (UseCase u : uc.values())
            if (u.getAppliedStereotype("MisuseProfile::misuseCase") != null) {
                long k = m.getPackagedElements().stream().filter(e -> e instanceof Dependency d
                        && d.getSuppliers().contains(u)
                        && d.getAppliedStereotype("MisuseProfile::mitigates") != null).count();
                System.out.println("      " + u.getName() + ": mitigations " + k);
            }
        m.eResource().save(Map.of());
    }

    static void dependency(Model m, NamedElement client, NamedElement supplier, Stereotype s) {
        Dependency d = client.createDependency(supplier);
        d.applyStereotype(s);
    }
}
