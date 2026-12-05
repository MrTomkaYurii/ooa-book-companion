// Exercise 2.1-3. Additional deliberate violations of UML metamodel constraints for the model of BuildModel.java.
// Compiled together with chapters/ch02/code/BuildModel.java (uses its validate() for readable messages).
// Run: python solutions/ch02/2.1/run_violations.py
import java.lang.reflect.Method;
import java.util.List;

import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class Violations21 {
    static Package dm;

    static void check(String what, Runnable violate, Runnable undo) {
        violate.run();
        List<String> msgs = BuildModel.validate(dm.getModel());
        System.out.println("• " + what + ": issues " + msgs.size());
        msgs.forEach(m -> System.out.println("    " + m));
        undo.run();
    }

    static void api(String what, java.lang.Class<?> type, String method, java.lang.Class<?>... args) {
        try {
            Method m = type.getMethod(method, args);
            System.out.println("• " + what + ": method " + type.getSimpleName() + "." + m.getName() + " exists");
        } catch (NoSuchMethodException e) {
            System.out.println("• " + what + ": cannot be created — " + type.getSimpleName() + " has no method " + method);
        }
    }

    public static void main(String[] args) {
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Model model = UMLFactory.eINSTANCE.createModel();
        model.setName("DeliveryPlatform");
        dm = model.createNestedPackage("DomainModel");
        org.eclipse.uml2.uml.Class courier = dm.createOwnedClass("Courier", false);
        org.eclipse.uml2.uml.Class order = dm.createOwnedClass("Order", false);
        Enumeration status = dm.createOwnedEnumeration("OrderStatus");
        status.createOwnedLiteral("created");
        System.out.println("0. Initial model: issues " + BuildModel.validate(model).size());

        System.out.println("1. Violations the API lets you create:");
        Enumeration[] empty = new Enumeration[1];
        check("enumeration «TransportType» without any literal",
                () -> empty[0] = dm.createOwnedEnumeration("TransportType"),
                () -> empty[0].destroy());

        Generalization[] g = new Generalization[1];
        check("generalization: class Courier is a subtype of the enumeration OrderStatus",
                () -> g[0] = courier.createGeneralization(status),
                () -> g[0].destroy());

        Association[] a = new Association[1];
        check("association «delivers» with only one end",
                () -> {
                    a[0] = (Association) dm.createOwnedType("delivers", UMLPackage.Literals.ASSOCIATION);
                    a[0].createOwnedEnd("order", order);
                },
                () -> a[0].destroy());

        Property[] p = new Property[1];
        check("untyped attribute Courier.rating (for comparison)",
                () -> p[0] = courier.createOwnedAttribute("rating", null),
                () -> p[0].destroy());

        System.out.println("2. Violations the API does not even let you write (the Java type system = the metamodel):");
        api("multiplicity of an enumeration literal", EnumerationLiteral.class, "setLower", int.class);
        api("an enumeration literal inside a class", org.eclipse.uml2.uml.Class.class, "createOwnedLiteral", String.class);
        api("an attribute of an enumeration literal", EnumerationLiteral.class, "createOwnedAttribute", String.class, Type.class);
        System.out.println("   Is EnumerationLiteral a MultiplicityElement? " + MultiplicityElement.class.isAssignableFrom(EnumerationLiteral.class));
        System.out.println("   Is Enumeration a Classifier (so generalization is technically possible)? " + Classifier.class.isAssignableFrom(Enumeration.class));
        System.out.println("3. After rolling back the violations: issues " + BuildModel.validate(model).size());
    }
}
