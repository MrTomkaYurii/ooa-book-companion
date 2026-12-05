// Section 2.4. Incremental editing of the model in XMI the way a modeling tool (Papyrus) does it:
// load version 1, make the three changes of version 2 through the Eclipse UML2 API, save. Identifiers
// of existing elements are preserved, new elements get new identifiers.
//
// Usage: java XmiEdit <domain_v1.uml> <domain_v2_incremental.uml>
import java.nio.file.Path;
import java.util.Map;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.emf.ecore.xmi.XMLResource;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Class;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class XmiEdit {
    public static void main(String[] args) throws Exception {
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Resource res = rs.getResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()), true);
        Model model = (Model) res.getContents().get(0);
        Package dm = model.getNestedPackage("DomainModel");

        Class merchant = (Class) dm.getOwnedType("Merchant");
        Property min = merchant.createOwnedAttribute("minOrder", dm.getOwnedType("Money"));
        min.setLower(1);
        min.setUpper(1);
        org.eclipse.uml2.uml.Enumeration transport = dm.createOwnedEnumeration("VehicleType");
        for (String l : new String[]{"foot", "bicycle", "car"}) transport.createOwnedLiteral(l);
        ((Class) dm.getOwnedType("Courier")).getOwnedAttribute("transport", null).setType(transport);

        Diagnostic d = Diagnostician.INSTANCE.validate(model);
        System.out.println("Incremental XMI editing: 3 changes; validation issues "
                + d.getChildren().stream().filter(c -> c.getSeverity() >= Diagnostic.WARNING).count());
        res.setURI(URI.createFileURI(Path.of(args[1]).toAbsolutePath().toString()));
        res.save(Map.of(XMLResource.OPTION_ENCODING, "UTF-8"));
    }
}
