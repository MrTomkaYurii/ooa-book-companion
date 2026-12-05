// Section 4.2. The use case model as an instance of the UML 2.5.1 metamodel (Eclipse UML2 from Papyrus).
//   python chapters/ch04/code/p42/run_uml.py UseCaseModel.java <out.uml> <file.puml>... [--mutate]
// Reads PlantUML use case diagrams (actors, use cases, subject, associations, include, extend with a condition
// and extension points), builds a UML2 model, checks it with the metamodel validator (Diagnostician)
// and saves XMI. With --mutate it introduces typical errors one at a time and shows the validator's reaction.
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.regex.*;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class UseCaseModel {
    static final Pattern ACTOR = Pattern.compile("^\\s*actor\\s+\"([^\"]+)\"\\s+as\\s+(\\S+)");
    static final Pattern UC = Pattern.compile("^\\s*usecase\\s+\"([^\"]+)\"\\s+as\\s+(\\S+)");
    static final Pattern SUBJ = Pattern.compile("^\\s*rectangle\\s+\"([^\"]+)\"\\s*\\{");
    static final Pattern ASSOC = Pattern.compile("^\\s*(\\S+)\\s+--\\s+(\\S+)\\s*$");
    static final Pattern INCL = Pattern.compile("^\\s*(\\S+)\\s+\\.\\.>\\s+(\\S+)\\s*:\\s*<<include>>");
    static final Pattern EXT = Pattern.compile("^\\s*(\\S+)\\s+\\.\\.>\\s+(\\S+)\\s*:\\s*<<extend>>(?:\\\\n\\[(.+)\\])?");

    Model model;
    Component subject;
    Map<String, Actor> actors = new LinkedHashMap<>();
    Map<String, UseCase> cases = new LinkedHashMap<>();
    int assocs, includes, extendsN;

    static String clean(String s) { return s.replace("\\n", " ").trim(); }

    UseCaseModel(List<Path> files) throws Exception {
        model = UMLFactory.eINSTANCE.createModel();
        model.setName("DeliveryPlatformUseCases");
        List<String[]> links = new ArrayList<>();
        for (Path f : files) {
            for (String line : Files.readAllLines(f, StandardCharsets.UTF_8)) {
                Matcher m;
                if ((m = SUBJ.matcher(line)).find() && subject == null) {
                    subject = (Component) model.createPackagedElement(m.group(1), UMLPackage.Literals.COMPONENT);
                } else if ((m = ACTOR.matcher(line)).find()) {
                    if (!actors.containsKey(m.group(2)))
                        actors.put(m.group(2), (Actor) model.createPackagedElement(
                                clean(m.group(1)), UMLPackage.Literals.ACTOR));
                } else if ((m = UC.matcher(line)).find()) {
                    String[] parts = m.group(1).split("\\\\n--\\\\n");
                    UseCase uc = cases.get(m.group(2));
                    if (uc == null) {
                        uc = subject.createOwnedUseCase(clean(parts[0]));
                        uc.getSubjects().add(subject);
                        cases.put(m.group(2), uc);
                    }
                    if (parts.length > 1)
                        for (String ep : parts[1].split("\\\\n"))
                            if (!ep.isBlank() && !ep.startsWith("extension points")) uc.createExtensionPoint(ep.trim());
                } else if ((m = INCL.matcher(line)).find()) {
                    links.add(new String[]{"include", m.group(1), m.group(2), null});
                } else if ((m = EXT.matcher(line)).find()) {
                    links.add(new String[]{"extend", m.group(1), m.group(2), m.group(3)});
                } else if ((m = ASSOC.matcher(line)).find()) {
                    links.add(new String[]{"assoc", m.group(1), m.group(2), null});
                }
            }
        }
        for (String[] l : links) {
            switch (l[0]) {
                case "assoc" -> { associate(type(l[1]), type(l[2])); }
                case "include" -> { cases.get(l[1]).createInclude(null, cases.get(l[2])); includes++; }
                case "extend" -> {
                    UseCase ext = cases.get(l[1]), base = cases.get(l[2]);
                    Extend e = ext.createExtend(null, base);
                    e.getExtensionLocations().addAll(base.getExtensionPoints());
                    if (l[3] != null) {
                        Constraint c = e.createCondition(null, UMLPackage.Literals.CONSTRAINT);
                        OpaqueExpression oe = (OpaqueExpression) c.createSpecification(null, null,
                                UMLPackage.Literals.OPAQUE_EXPRESSION);
                        oe.getLanguages().add("Natural language");
                        oe.getBodies().add(clean(l[3]));
                    }
                    extendsN++;
                }
            }
        }
    }

    Type type(String alias) { return actors.containsKey(alias) ? actors.get(alias) : cases.get(alias); }

    void associate(Type a, Type b) {
        a.createAssociation(true, AggregationKind.NONE_LITERAL, null, 0, 1, b,
                true, AggregationKind.NONE_LITERAL, null, 0, 1);
        assocs++;
    }

    static List<String> problems(Element root) {
        List<String> out = new ArrayList<>();
        collect(Diagnostician.INSTANCE.validate(root), out);
        return out;
    }

    static void collect(Diagnostic d, List<String> out) {
        if (d.getChildren().isEmpty() && d.getSeverity() >= Diagnostic.WARNING) {
            String s = d.getMessage().replaceAll("'org\\.eclipse[^{]*\\{#//(?:[^/}]*/)?([^}]*)\\}'", "«$1»");
            s = java.net.URLDecoder.decode(s.replace("+", "%2B"), StandardCharsets.UTF_8);
            if (!out.contains(s)) out.add(s);
        }
        for (Diagnostic c : d.getChildren()) collect(c, out);
    }

    public static void main(String[] args) throws Exception {
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        boolean mutate = Arrays.asList(args).contains("--mutate");
        List<Path> files = new ArrayList<>();
        for (int i = 1; i < args.length; i++) if (!args[i].startsWith("--")) files.add(Path.of(args[i]));
        UseCaseModel u = new UseCaseModel(files);
        System.out.printf("Model: %s; subject «%s»%n", u.model.getName(), u.subject.getName());
        System.out.printf("Actors %d, use cases %d, extension points %d, associations %d, include %d, extend %d%n",
                u.actors.size(), u.cases.size(),
                u.cases.values().stream().mapToInt(c -> c.getExtensionPoints().size()).sum(),
                u.assocs, u.includes, u.extendsN);
        List<String> p = problems(u.model);
        System.out.println("UML metamodel validator: " + (p.isEmpty() ? "no violations" : "violations " + p.size()));
        p.forEach(s -> System.out.println("   " + s));
        Resource r = rs.createResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()));
        r.getContents().add(u.model);
        r.save(null);
        System.out.println("XMI saved: " + Path.of(args[0]).getFileName());
        if (!mutate) return;

        System.out.println("Mutations (each on a fresh copy of the model):");
        String[] names = {
            "M1 association between actors Customer and Merchant",
            "M2 association between use cases UC1 and UC2",
            "M3 include cycle: UC11 includes UC8, which includes UC11",
            "M4 extend refers to an extension point of another use case",
            "M5 actor without a name",
            "M6 include and extend between the same use cases (UC12 includes UC5)"};
        for (int k = 0; k < names.length; k++) {
            UseCaseModel m = new UseCaseModel(files);
            switch (k) {
                case 0 -> m.associate(m.actors.get("Customer"), m.actors.get("Merchant"));
                case 1 -> m.associate(m.cases.get("UC1"), m.cases.get("UC2"));
                case 2 -> m.cases.get("UC11").createInclude(null, m.cases.get("UC8"));
                case 3 -> {
                    ExtensionPoint foreign = m.cases.get("UC1").createExtensionPoint("after placement");
                    Extend e = m.cases.get("UC12").getExtends().get(0);
                    e.getExtensionLocations().clear();
                    e.getExtensionLocations().add(foreign);
                }
                case 4 -> m.actors.get("Operator").setName(null);
                case 5 -> m.cases.get("UC12").createInclude(null, m.cases.get("UC5"));
            }
            List<String> q = problems(m.model);
            System.out.printf("   %s: %s%n", names[k], q.isEmpty() ? "not detected by the validator" : "violations " + q.size());
            q.forEach(s -> System.out.println("      " + s));
        }
    }
}
