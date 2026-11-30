// Завдання 2.4-6. Перевірка XMI, згенерованого LLM: читання Eclipse UML2, нерозвʼязані посилання,
// валідація за обмеженнями метамоделі; перелік класифікаторів, атрибутів і асоціацій.
//
// Використання: java ValidateXmi <model.uml>
import java.nio.file.Path;
import java.util.*;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.emf.ecore.util.EcoreUtil;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class ValidateXmi {
    static String first(String s) {
        if (s == null) return "";
        String line = s.lines().findFirst().orElse("");
        return line.length() > 200 ? line.substring(0, 200) : line;
    }

    public static void main(String[] args) {
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Resource res;
        try {
            res = rs.getResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()), true);
        } catch (Exception e) {
            System.out.println("LOAD\tfail\t" + first(e.getMessage()));
            return;
        }
        System.out.println("LOAD\tok\t" + res.getErrors().size());
        res.getErrors().stream().limit(3).forEach(x -> System.out.println("MSG\t" + first(x.getMessage())));
        EcoreUtil.resolveAll(res);
        System.out.println("UNRESOLVED\t" + EcoreUtil.UnresolvedProxyCrossReferencer.find(res).size());
        List<EObject> roots = res.getContents();
        if (roots.isEmpty() || !(roots.get(0) instanceof org.eclipse.uml2.uml.Package)) {
            System.out.println("ROOT\tfail");
            return;
        }
        System.out.println("ROOT\tok");
        // Eclipse UML2 не відхиляє невідомі атрибути й елементи, а відкладає їх убік — рахуємо явно
        int unknown = 0;
        if (res instanceof org.eclipse.emf.ecore.xmi.XMLResource x)
            for (var ext : x.getEObjectToExtensionMap().values())
                unknown += ext.getMixed().size() + ext.getAnyAttribute().size();
        System.out.println("UNKNOWN\t" + unknown);
        int problems = 0;
        for (EObject root : roots) {
            Diagnostic d = Diagnostician.INSTANCE.validate(root);
            for (Diagnostic c : d.getChildren())
                if (c.getSeverity() >= Diagnostic.WARNING) {
                    if (problems++ < 5) System.out.println("MSG\t" + first(c.getMessage()));
                }
        }
        System.out.println("PROBLEMS\t" + problems);
        for (Iterator<EObject> it = EcoreUtil.getAllContents(roots); it.hasNext(); ) {
            EObject o = it.next();
            if (o instanceof Association a) System.out.println("A\t" + a.getMemberEnds().stream()
                    // справний кінець — властивість, що належить моделі й має тип-класифікатор
                    .filter(p -> p.eResource() != null && p.getType() != null && p.getType().eResource() != null).count());
            else if (o instanceof Classifier c && c.getName() != null) System.out.println("C\t" + c.getName());
            else if (o instanceof EnumerationLiteral l) System.out.println("L\t" + l.getName());
            else if (o instanceof Property p && p.getAssociation() == null && p.getOwner() instanceof Classifier k)
                System.out.println("P\t" + k.getName() + "\t" + p.getName() + "\t" + (p.getType() != null ? "typed" : "untyped"));
        }
    }
}
