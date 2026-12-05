// Exercise 2.4-2. PumlToXmi with DETERMINISTIC xmi:id (SHA-1 of the element path in the model).
// Otherwise unchanged from chapters/ch02/code/p24/PumlToXmi.java.
// Section 2.4. Tool interoperability: the domain model from PlantUML (via an intermediate TSV,
// tools/puml_convert.py) → Eclipse UML2 model → metamodel validation → XMI (Papyrus format) →
// reading the XMI again → PlantUML (reverse transformation to check for losses).
//
// Usage: java PumlToXmi <model.tsv> <out.uml> <roundtrip.puml>
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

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

public class PumlToXmiDet {
    /** Element path: metaclass:name for named elements, containing feature and index for unnamed ones. */
    static String path(EObject o) {
        StringBuilder sb = new StringBuilder();
        for (EObject e = o; e != null; e = e.eContainer()) {
            String seg;
            if (e instanceof NamedElement ne && ne.getName() != null && !ne.getName().isEmpty())
                seg = e.eClass().getName() + ":" + ne.getName();
            else if (e.eContainer() == null) seg = "root";
            else {
                org.eclipse.emf.ecore.EStructuralFeature f = e.eContainingFeature();
                Object v = e.eContainer().eGet(f);
                seg = f.getName() + "[" + (v instanceof List<?> l ? l.indexOf(e) : 0) + "]";
            }
            sb.insert(0, "/" + seg);
        }
        return sb.toString();
    }

    static String hashId(String s) {
        try {
            byte[] h = java.security.MessageDigest.getInstance("SHA-1").digest(s.getBytes(StandardCharsets.UTF_8));
            return "_" + Base64.getUrlEncoder().withoutPadding().encodeToString(h).substring(0, 22);
        } catch (java.security.NoSuchAlgorithmException e) { throw new RuntimeException(e); }
    }

    static final Set<String> PRIMS = Set.of("String", "Integer", "Real", "Boolean", "UnlimitedNatural");

    static String lowerFirst(String s) { return Character.toLowerCase(s.charAt(0)) + s.substring(1); }

    static int[] mult(String m) {
        String[] p = m.split("\\.\\.");
        int lo = p[0].equals("*") ? 0 : Integer.parseInt(p[0]);
        int up = p[p.length - 1].equals("*") ? LiteralUnlimitedNatural.UNLIMITED : Integer.parseInt(p[p.length - 1]);
        return new int[]{lo, up};
    }

    public static void main(String[] args) throws IOException {
        List<String[]> rows = new ArrayList<>();
        for (String line : Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8))
            if (!line.isBlank()) rows.add(line.split("\t", -1));

        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Package lib = (Package) rs.getResource(URI.createURI(UMLResource.UML_PRIMITIVE_TYPES_LIBRARY_URI), true)
                .getContents().get(0);
        Model model = UMLFactory.eINSTANCE.createModel();
        model.setName("DeliveryPlatform");
        Package dm = model.createNestedPackage("DomainModel");

        Map<String, Type> types = new LinkedHashMap<>();
        for (String[] r : rows) if (r[0].equals("C")) types.put(r[1], switch (r[2]) {
            case "enum" -> dm.createOwnedEnumeration(r[1]);
            case "dataType" -> dm.createOwnedType(r[1], UMLPackage.Literals.DATA_TYPE);
            default -> dm.createOwnedClass(r[1], false);
        });
        int attrs = 0, lits = 0, assocs = 0;
        for (String[] r : rows) {
            if (r[0].equals("L")) { ((org.eclipse.uml2.uml.Enumeration) types.get(r[1])).createOwnedLiteral(r[2]); lits++; }
            if (r[0].equals("A")) {
                Type t = PRIMS.contains(r[3]) ? lib.getOwnedType(r[3]) : types.get(r[3]);
                if (t == null) System.out.println("   unknown type " + r[3] + " of attribute " + r[1] + "." + r[2]);
                Classifier owner = (Classifier) types.get(r[1]);
                Property p = owner instanceof Class k ? k.createOwnedAttribute(r[2], t)
                        : ((DataType) owner).createOwnedAttribute(r[2], t);
                p.setLower(Integer.parseInt(r[4]));
                p.setUpper(Integer.parseInt(r[5]) == -1 ? LiteralUnlimitedNatural.UNLIMITED : Integer.parseInt(r[5]));
                if (r[6].equals("1")) { p.setIsDerived(true); p.setIsReadOnly(true); }
                attrs++;
            }
            if (r[0].equals("S")) {
                Class left = (Class) types.get(r[1]), right = (Class) types.get(r[5]);
                int[] ml = mult(r[2]), mr = mult(r[4]);
                boolean composite = r[3].startsWith("*");
                // the end on side right is owned by the association; composite: the whole is on side left
                Association a = left.createAssociation(false,
                        composite ? AggregationKind.COMPOSITE_LITERAL : AggregationKind.NONE_LITERAL,
                        lowerFirst(right.getName()), mr[0], mr[1], right,
                        false, AggregationKind.NONE_LITERAL, lowerFirst(left.getName()), ml[0], ml[1]);
                a.setName(r[6]);
                assocs++;
            }
        }
        Diagnostic d = Diagnostician.INSTANCE.validate(model);
        long problems = d.getChildren().stream().filter(c -> c.getSeverity() >= Diagnostic.WARNING).count();
        System.out.printf("1. UML2 model built: classifiers %d, attributes %d, literals %d, associations %d%n",
                types.size(), attrs, lits, assocs);
        System.out.println("2. Validation against the UML metamodel constraints: issues " + problems);
        d.getChildren().stream().filter(c -> c.getSeverity() >= Diagnostic.WARNING)
                .forEach(c -> System.out.println("   " + c.getMessage()));

        Resource res = rs.createResource(URI.createFileURI(Path.of(args[1]).toAbsolutePath().toString()));
        res.getContents().add(model);
        Set<String> seen = new HashSet<>();
        int collisions = 0;
        for (Iterator<EObject> it = model.eAllContents(); it.hasNext(); ) {
            EObject e = it.next();
            String id = hashId(path(e));
            if (!seen.add(id)) { collisions++; id = id + "_" + seen.size(); }
            ((XMLResource) res).setID(e, id);
        }
        ((XMLResource) res).setID(model, hashId(path(model)));
        System.out.println("   deterministic xmi:id: path collisions " + collisions);
        res.save(Map.of(XMLResource.OPTION_ENCODING, "UTF-8"));
        System.out.println("3. XMI saved: " + Path.of(args[1]).getFileName() + ", lines "
                + Files.readAllLines(Path.of(args[1])).size());

        // ---------- reading the XMI in a new resource set and reverse transformation ----------
        ResourceSet rs2 = new ResourceSetImpl();
        UMLResourcesUtil.init(rs2);
        Model back = (Model) rs2.getResource(URI.createFileURI(Path.of(args[1]).toAbsolutePath().toString()), true)
                .getContents().get(0);
        Package p2 = back.getNestedPackage("DomainModel");
        StringBuilder sb = new StringBuilder("@startuml roundtrip\nhide circle\nhide methods\nhide empty members\n");
        for (Type t : p2.getOwnedTypes()) {
            if (t instanceof Association) continue;
            boolean isEnum = t instanceof org.eclipse.uml2.uml.Enumeration;
            String stereo = isEnum ? " <<enumeration>>" : t instanceof PrimitiveType ? ""
                    : t instanceof DataType ? " <<dataType>>" : "";
            sb.append(isEnum ? "enum " : "class ").append(t.getName()).append(stereo).append(" {\n");
            if (isEnum)
                for (EnumerationLiteral l : ((org.eclipse.uml2.uml.Enumeration) t).getOwnedLiterals())
                    sb.append("  ").append(l.getName()).append("\n");
            else for (Property p : t instanceof Class k ? k.getOwnedAttributes() : ((DataType) t).getOwnedAttributes()) {
                if (p.getAssociation() != null) continue;
                String m = p.getLower() == 1 && p.getUpper() == 1 ? ""
                        : " [" + p.getLower() + ".." + (p.getUpper() == -1 ? "*" : p.getUpper()) + "]";
                sb.append("  ").append(p.isDerived() ? "/" : "").append(p.getName()).append(" : ")
                        .append(p.getType().getName()).append(m).append("\n");
            }
            sb.append("}\n");
        }
        for (Type t : p2.getOwnedTypes()) {
            if (!(t instanceof Association a)) continue;
            // memberEnds: [end typed by right (may be composite), end typed by left]
            Property rightEnd = a.getMemberEnds().get(0), leftEnd = a.getMemberEnds().get(1);
            String arrow = rightEnd.getAggregation() == AggregationKind.COMPOSITE_LITERAL ? "*--" : "--";
            sb.append(leftEnd.getType().getName()).append(" \"").append(fmt(leftEnd)).append("\" ").append(arrow)
                    .append(" \"").append(fmt(rightEnd)).append("\" ").append(rightEnd.getType().getName())
                    .append(" : ").append(a.getName()).append("\n");
        }
        sb.append("@enduml\n");
        Files.writeString(Path.of(args[2]), sb.toString(), StandardCharsets.UTF_8);
        int count = 0;
        for (Iterator<EObject> it = back.eAllContents(); it.hasNext(); it.next()) count++;
        System.out.println("4. XMI read: model elements " + (count + 1) + "; reverse transformation → "
                + Path.of(args[2]).getFileName());
    }

    static String fmt(Property p) {
        int lo = p.getLower(), up = p.getUpper();
        String u = up == -1 ? "*" : String.valueOf(up);
        return lo == up ? u : lo + ".." + u;
    }
}
