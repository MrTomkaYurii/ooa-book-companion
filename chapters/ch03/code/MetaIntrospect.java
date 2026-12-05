// Section 3.1. Exploring the UML 2.5.1 metamodel as implemented in Eclipse UML2 (level M2):
// number of metaclasses, abstract and concrete ones, the generalization chain of metaclass Class,
// inherited properties, the UML standard profile.
//
// Usage: java MetaIntrospect <output_dir>
import java.io.FileWriter;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.EAttribute;
import org.eclipse.emf.ecore.EClass;
import org.eclipse.emf.ecore.EClassifier;
import org.eclipse.emf.ecore.EDataType;
import org.eclipse.emf.ecore.EEnum;
import org.eclipse.emf.ecore.EReference;
import org.eclipse.emf.ecore.EStructuralFeature;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.uml2.uml.Profile;
import org.eclipse.uml2.uml.Stereotype;
import org.eclipse.uml2.uml.UMLPackage;
import org.eclipse.uml2.uml.resource.UMLResource;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class MetaIntrospect {
    static int depth(EClass c) {
        int d = 0;
        for (EClass s : c.getESuperTypes()) if (s.getEPackage() == UMLPackage.eINSTANCE) d = Math.max(d, depth(s) + 1);
        return d;
    }

    static void ancestors(EClass c, Set<EClass> acc) {
        for (EClass s : c.getESuperTypes()) if (s.getEPackage() == UMLPackage.eINSTANCE) { acc.add(s); ancestors(s, acc); }
    }

    public static void main(String[] args) throws Exception {
        UMLPackage p = UMLPackage.eINSTANCE;
        int classes = 0, abstracts = 0, enums = 0, dataTypes = 0, attrs = 0, refs = 0;
        List<EClass> all = new ArrayList<>();
        for (EClassifier c : p.getEClassifiers()) {
            if (c instanceof EClass ec) {
                classes++; all.add(ec);
                if (ec.isAbstract()) abstracts++;
                for (EStructuralFeature f : ec.getEStructuralFeatures())
                    if (f instanceof EAttribute) attrs++; else if (f instanceof EReference) refs++;
            } else if (c instanceof EEnum) enums++;
            else if (c instanceof EDataType) dataTypes++;
        }
        System.out.println("1. UML metamodel (Eclipse UML2, namespace " + p.getNsURI() + ")");
        System.out.printf("   metaclasses: %d (abstract %d, concrete %d); enumerations: %d; data types: %d%n",
                classes, abstracts, classes - abstracts, enums, dataTypes);
        System.out.printf("   own properties of metaclasses: attributes %d, references %d%n", attrs, refs);

        EClass cls = p.getClass_();
        System.out.println("2. Metaclass Class: depth of the generalization hierarchy " + depth(cls));
        Set<EClass> anc = new LinkedHashSet<>();
        ancestors(cls, anc);
        StringBuilder chain = new StringBuilder("   ancestors (" + anc.size() + "):");
        for (EClass a : anc) chain.append(" ").append(a.getName());
        System.out.println(chain);
        System.out.printf("   properties: own %d, total including inherited %d%n",
                cls.getEStructuralFeatures().size(), cls.getEAllStructuralFeatures().size());

        Map<Integer, Integer> hist = new TreeMap<>();
        EClass deepest = null;
        for (EClass c : all) {
            hist.merge(depth(c), 1, Integer::sum);
            if (deepest == null || depth(c) > depth(deepest)) deepest = c;
        }
        System.out.println("3. Distribution of metaclasses by hierarchy depth: " + hist);
        System.out.println("   deepest: " + deepest.getName() + " (" + depth(deepest) + ")");

        System.out.println("4. Metaclasses with the most descendants (direct subclasses):");
        Map<String, Integer> subs = new TreeMap<>();
        for (EClass c : all) for (EClass s : c.getESuperTypes()) subs.merge(s.getName(), 1, Integer::sum);
        subs.entrySet().stream().sorted((a, b) -> b.getValue() - a.getValue()).limit(6)
                .forEach(e -> System.out.printf("   %-24s %d%n", e.getKey(), e.getValue()));

        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Profile std = (Profile) rs.getResource(URI.createURI(UMLResource.STANDARD_PROFILE_URI), true)
                .getContents().get(0);
        List<String> st = new ArrayList<>();
        for (Stereotype s : std.getOwnedStereotypes()) {
            List<String> ext = new ArrayList<>();
            s.getExtendedMetaclasses().forEach(m -> ext.add(m.getName()));
            st.add(s.getName() + "→" + String.join("/", ext));
        }
        System.out.println("5. Standard profile " + std.getName() + ": stereotypes " + st.size());
        System.out.println("   " + String.join(", ", st));

        // chain for the figure: Class and its ancestors with direct relations
        try (FileWriter w = new FileWriter(args[0] + "/class_ancestors.puml", StandardCharsets.UTF_8)) {
            w.write("@startuml class_ancestors\n");
            Set<EClass> nodes = new LinkedHashSet<>(anc);
            nodes.add(cls);
            for (EClass n : nodes) w.write("abstract class " + n.getName() + (n.isAbstract() ? "" : " <<concrete>>") + "\n");
            for (EClass n : nodes) for (EClass s : n.getESuperTypes()) if (nodes.contains(s)) w.write(s.getName() + " <|-- " + n.getName() + "\n");
            w.write("@enduml\n");
        }
    }
}
