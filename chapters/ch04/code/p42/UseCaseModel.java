// Підрозділ 4.2. Модель прецедентів як екземпляр метамоделі UML 2.5.1 (Eclipse UML2 з дистрибутива Papyrus).
//   python book/ch04/code/p42/run_uml.py UseCaseModel.java <out.uml> <файл.puml>... [--mutate]
// Читає діаграми прецедентів PlantUML (актори, прецеденти, предмет, асоціації, include, extend з умовою
// і точками розширення), будує модель UML2, перевіряє її валідатором метамоделі (Diagnostician)
// і зберігає XMI. З ключем --mutate по черзі вносить у модель типові помилки і показує реакцію валідатора.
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
        model.setName("ПрецедентиПлатформиДоставки");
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
                            if (!ep.isBlank() && !ep.startsWith("точки розширення")) uc.createExtensionPoint(ep.trim());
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
        System.out.printf("Модель: %s; предмет «%s»%n", u.model.getName(), u.subject.getName());
        System.out.printf("Акторів %d, прецедентів %d, точок розширення %d, асоціацій %d, include %d, extend %d%n",
                u.actors.size(), u.cases.size(),
                u.cases.values().stream().mapToInt(c -> c.getExtensionPoints().size()).sum(),
                u.assocs, u.includes, u.extendsN);
        List<String> p = problems(u.model);
        System.out.println("Валідатор метамоделі UML: " + (p.isEmpty() ? "порушень немає" : "порушень " + p.size()));
        p.forEach(s -> System.out.println("   " + s));
        Resource r = rs.createResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()));
        r.getContents().add(u.model);
        r.save(null);
        System.out.println("XMI збережено: " + Path.of(args[0]).getFileName());
        if (!mutate) return;

        System.out.println("Мутації (кожна — на свіжій копії моделі):");
        String[] names = {
            "М1 асоціація між акторами Клієнт і Продавець",
            "М2 асоціація між прецедентами UC1 і UC2",
            "М3 цикл include: UC11 включає UC8, який включає UC11",
            "М4 extend посилається на точку розширення іншого прецедента",
            "М5 актор без імені",
            "М6 include і extend між тими самими прецедентами (UC12 включає UC5)"};
        for (int k = 0; k < names.length; k++) {
            UseCaseModel m = new UseCaseModel(files);
            switch (k) {
                case 0 -> m.associate(m.actors.get("Клієнт"), m.actors.get("Продавець"));
                case 1 -> m.associate(m.cases.get("UC1"), m.cases.get("UC2"));
                case 2 -> m.cases.get("UC11").createInclude(null, m.cases.get("UC8"));
                case 3 -> {
                    ExtensionPoint foreign = m.cases.get("UC1").createExtensionPoint("після оформлення");
                    Extend e = m.cases.get("UC12").getExtends().get(0);
                    e.getExtensionLocations().clear();
                    e.getExtensionLocations().add(foreign);
                }
                case 4 -> m.actors.get("Оператор").setName(null);
                case 5 -> m.cases.get("UC12").createInclude(null, m.cases.get("UC5"));
            }
            List<String> q = problems(m.model);
            System.out.printf("   %s: %s%n", names[k], q.isEmpty() ? "валідатор не виявив" : "порушень " + q.size());
            q.forEach(s -> System.out.println("      " + s));
        }
    }
}
