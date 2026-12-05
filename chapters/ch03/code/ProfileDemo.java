// Section 3.1. A UML profile for the running case: tactical DDD stereotypes (section 5.3),
// profile definition, application to the domain model, tagged values, applicability
// check and validation; saving the profile and the model to XMI.
//
// Usage: java ProfileDemo <domain_v2.uml> <output_dir>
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

        // ---------- M2 extension: the profile ----------
        Profile pr = UMLFactory.eINSTANCE.createProfile();
        pr.setName("DDDProfile");
        pr.setURI("http://lambert.book/profiles/ddd");
        pr.createElementImport(string);
        pr.createElementImport(bool);
        Stereotype root = stereotype(pr, "AggregateRoot", "Class");
        root.createOwnedAttribute("transactionBoundary", bool).setDefault("true");
        Stereotype value = stereotype(pr, "ValueObject", "DataType");
        Stereotype event = stereotype(pr, "DomainEvent", "Class");
        event.createOwnedAttribute("source", string);
        Stereotype context = stereotype(pr, "BoundedContext", "Package");
        context.createOwnedAttribute("team", string);
        System.out.println("1. Profile " + pr.getName() + ": stereotypes " + pr.getOwnedStereotypes().size());
        for (Stereotype s : pr.getOwnedStereotypes()) {
            StringBuilder tags = new StringBuilder();
            for (Property a : s.getOwnedAttributes())
                if (a.getAssociation() == null) tags.append(a.getName()).append(" : ").append(a.getType().getName()).append("; ");
            System.out.printf("   «%s» extends %s%s%n", s.getName(), s.getExtendedMetaclasses().get(0).getName(),
                    tags.length() > 0 ? "; tagged values: " + tags.toString().replaceAll("; $", "") : "");
        }
        pr.define();   // profile → Ecore definition (required for application)
        Resource pres = RS.createResource(URI.createFileURI(Path.of(args[1], "ddd.profile.uml").toAbsolutePath().toString()));
        pres.getContents().add(pr);
        pres.save(Map.of(XMLResource.OPTION_ENCODING, "UTF-8"));
        System.out.println("2. Profile defined and saved: ddd.profile.uml; validation warnings " + problems(pr));

        // ---------- application to the M1 model ----------
        Resource mres = RS.getResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()), true);
        Model model = (Model) mres.getContents().get(0);
        Package dm = model.getNestedPackage("DomainModel");
        model.applyProfile(pr);
        Class paid = dm.createOwnedClass("OrderPaid", false);
        paid.createOwnedAttribute("orderNumber", string);
        int applied = 0;
        for (String n : List.of("Order", "Merchant", "Customer", "Courier")) {
            Element e = dm.getOwnedType(n);
            e.applyStereotype(root);
            applied++;
        }
        for (String n : List.of("Money", "Address", "DateTime")) { dm.getOwnedType(n).applyStereotype(value); applied++; }
        paid.applyStereotype(event);
        paid.setValue(event, "source", "Payments");
        dm.applyStereotype(context);
        dm.setValue(context, "team", "Order");
        applied += 2;
        System.out.println("3. Profile applied to the model; stereotypes applied: " + applied);
        System.out.println("   «AggregateRoot».transactionBoundary for Order (default): "
                + dm.getOwnedType("Order").getValue(root, "transactionBoundary"));

        // ---------- attempt to apply a stereotype to a metaclass it does not extend ----------
        Element order = dm.getOwnedType("Order");
        System.out.println("4. Can «ValueObject» be applied to class Order? "
                + order.isStereotypeApplicable(value));
        try {
            order.applyStereotype(value);
        } catch (IllegalArgumentException ex) {
            System.out.println("   applyStereotype rejected: " + ex.getMessage());
        }

        System.out.println("5. Validation of the model with the applied profile: warnings " + problems(model));
        mres.setURI(URI.createFileURI(Path.of(args[1], "domain_ddd.uml").toAbsolutePath().toString()));
        mres.save(Map.of(XMLResource.OPTION_ENCODING, "UTF-8"));
        long apps = mres.getContents().stream().filter(o -> !(o instanceof Model)).count();
        System.out.println("6. Saved domain_ddd.uml: root objects of stereotype applications " + apps
                + "; lines " + Files.readAllLines(Path.of(args[1], "domain_ddd.uml")).size());
    }
}
