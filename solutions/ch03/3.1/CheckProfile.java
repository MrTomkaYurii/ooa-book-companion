// Exercise 3.1-6. Checks the LLM-generated profile and tries to apply it to the case model.
// FOR UKRAINIAN TEXT: the recorded LLM profiles were requested in Ukrainian, so the model is the frozen
// Ukrainian domain_v2.uml and the package and class are looked up by their Ukrainian names.
// Usage: java CheckProfile <profile.uml> <domain.uml>
import java.nio.file.Path;
import java.util.*;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.emf.ecore.util.EcoreUtil;
import org.eclipse.emf.ecore.xmi.XMLResource;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Class;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class CheckProfile {
    static String cut(String s) {
        String line = s == null ? "" : s.lines().findFirst().orElse("");
        line = line.replaceAll("\\{?file:[^)}\\s]*/", "").replaceAll("@[0-9a-f]{6,8}", "");
        return line.length() > 150 ? line.substring(0, 150) : line;
    }

    public static void main(String[] args) {
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Resource res;
        try {
            res = rs.getResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()), true);
        } catch (Exception e) {
            System.out.println("1. reading: NO — " + cut(e.getMessage()));
            return;
        }
        System.out.println("1. reading: yes");
        int unknown = 0;
        for (var ext : ((XMLResource) res).getEObjectToExtensionMap().values())
            unknown += ext.getMixed().size() + ext.getAnyAttribute().size();
        System.out.println("2. constructs unknown to UML: " + unknown);
        if (res.getContents().isEmpty() || !(res.getContents().get(0) instanceof Profile pr)) {
            System.out.println("3. the root element is not uml:Profile: "
                    + (res.getContents().isEmpty() ? "empty" : res.getContents().get(0).eClass().getName()));
            return;
        }
        List<String> msgs = new ArrayList<>();
        for (Diagnostic c : Diagnostician.INSTANCE.validate(pr).getChildren())
            if (c.getSeverity() >= Diagnostic.WARNING) msgs.add(cut(c.getMessage()));
        System.out.println("3. uml:Profile; validation warnings: " + msgs.size());
        msgs.stream().limit(3).forEach(m -> System.out.println("     " + m));
        int withExt = 0;
        for (Stereotype s : pr.getOwnedStereotypes()) if (!s.getExtendedMetaclasses().isEmpty()) withExt++;
        System.out.println("4. stereotypes: " + pr.getOwnedStereotypes().size() + "; with a valid metaclass extension: " + withExt);
        try {
            if (!pr.isDefined()) pr.define();
            Model m = (Model) rs.getResource(URI.createFileURI(Path.of(args[1]).toAbsolutePath().toString()), true)
                    .getContents().get(0);
            m.applyProfile(pr);
            Type order = m.getNestedPackage("МодельПредметноїОбласті").getOwnedType("Замовлення");
            List<String> ok = order.getApplicableStereotypes().stream().map(Stereotype::getName).toList();
            System.out.println("5. defining and applying the profile: yes; applicable to class Замовлення (Order): " + ok);
        } catch (Exception e) {
            System.out.println("5. defining or applying the profile: NO — " + cut(e.getClass().getSimpleName() + ": " + e.getMessage()));
        }
    }
}
