// Завдання 4.2-3. Профіль прецедентів зловживання (за Сіндре й Опдалем) і його застосування.
// Використання: java MisuseProfile <вихідна_тека>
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
        pr.setName("ПрофільЗловживань");
        pr.setURI("http://lambert.book/profiles/misuse/1.0");
        Stereotype misuser = stereo(pr, "зловмисник", "Actor");
        Stereotype misuse = stereo(pr, "прецедентЗловживання", "UseCase");
        Stereotype threatens = stereo(pr, "загрожує", "Dependency");
        Stereotype mitigates = stereo(pr, "помʼякшує", "Dependency");
        pr.define();
        save(pr, Path.of(args[0], "misuse.profile.uml"));
        System.out.println("1. Профіль: стереотипів " + pr.getOwnedStereotypes().size() + "; зауважень " + problems(pr));

        Model m = UMLFactory.eINSTANCE.createModel();
        m.setName("БезпекаДоставки");
        save(m, Path.of(args[0], "misuse_model.uml"));
        m.applyProfile(pr);
        Component subj = (Component) m.createPackagedElement("Платформа доставки", UMLPackage.Literals.COMPONENT);
        Actor courier = (Actor) m.createPackagedElement("Курʼєр", UMLPackage.Literals.ACTOR);
        Actor bad = (Actor) m.createPackagedElement("Зловмисник", UMLPackage.Literals.ACTOR);
        Map<String, UseCase> uc = new LinkedHashMap<>();
        for (String n : List.of("UC8 Забрати замовлення", "UC11 Ідентифікувати замовлення",
                "UC14 Заблокувати перебір кодів", "MU1 Забрати чуже замовлення")) {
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
        System.out.println("2. Модель із застосованим профілем: зауважень " + problems(m));
        System.out.println("3. Застосовність: «зловмисник» → Курʼєр (Actor): " + courier.isStereotypeApplicable(misuser)
                + "; → UC8 (UseCase): " + uc.get("UC8").isStereotypeApplicable(misuser)
                + "; «прецедентЗловживання» → MU1: " + uc.get("MU1").isStereotypeApplicable(misuse)
                + "; «загрожує» → include: " + uc.get("UC8").getIncludes().get(0).isStereotypeApplicable(threatens));
        System.out.println("4. Кожен прецедент зловживання має хоча б одну «помʼякшує»:");
        for (UseCase u : uc.values())
            if (u.getAppliedStereotype("ПрофільЗловживань::прецедентЗловживання") != null) {
                long k = m.getPackagedElements().stream().filter(e -> e instanceof Dependency d
                        && d.getSuppliers().contains(u)
                        && d.getAppliedStereotype("ПрофільЗловживань::помʼякшує") != null).count();
                System.out.println("      " + u.getName() + ": помʼякшень " + k);
            }
        m.eResource().save(Map.of());
    }

    static void dependency(Model m, NamedElement client, NamedElement supplier, Stereotype s) {
        Dependency d = client.createDependency(supplier);
        d.applyStereotype(s);
    }
}
