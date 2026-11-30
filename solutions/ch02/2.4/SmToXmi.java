// Завдання 2.4-1. Плоский автомат станів: проміжний TSV (sm_xmi.py) → StateMachine Eclipse UML2 →
// валідація метамоделі → XMI → повторне читання → TSV (для перевірки втрат).
//
// Використання: java SmToXmi <sm.tsv> <out.uml> <roundtrip.tsv>
// Рядки TSV:  N <імʼя> | B <стан> <entry|exit|do|defer> <імʼя> | T <джерело> <ціль> <тригер> <умова> <ефект>
import java.io.IOException;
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
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class SmToXmi {
    static final Pattern AFTER = Pattern.compile("after\\((.*)\\)");
    static Package pkg;
    static final Map<String, Event> EVENTS = new LinkedHashMap<>();

    static Event event(String text) {
        return EVENTS.computeIfAbsent(text, t -> {
            Matcher m = AFTER.matcher(t);
            if (m.matches()) {
                TimeEvent te = (TimeEvent) pkg.createPackagedElement(t, UMLPackage.Literals.TIME_EVENT);
                te.setIsRelative(true);
                LiteralString v = (LiteralString) te.createWhen("when", null)
                        .createExpr("expr", null, UMLPackage.Literals.LITERAL_STRING);
                v.setValue(m.group(1));
                return te;
            }
            Signal s = (Signal) pkg.createOwnedType(t, UMLPackage.Literals.SIGNAL);
            SignalEvent se = (SignalEvent) pkg.createPackagedElement("подія_" + t, UMLPackage.Literals.SIGNAL_EVENT);
            se.setSignal(s);
            return se;
        });
    }

    static String text(Event e) {
        if (e instanceof TimeEvent te) return "after(" + ((LiteralString) te.getWhen().getExpr()).getValue() + ")";
        return ((SignalEvent) e).getSignal().getName();
    }

    static OpaqueBehavior opaque(OpaqueBehavior b, String name) {
        b.setName(name);
        return b;
    }

    public static void main(String[] args) throws IOException {
        List<String[]> rows = new ArrayList<>();
        for (String line : Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8))
            if (!line.isBlank()) rows.add(line.split("\t", -1));

        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Model model = UMLFactory.eINSTANCE.createModel();
        model.setName("ПлатформаДоставки");
        pkg = model.createNestedPackage("Поведінка");
        StateMachine sm = (StateMachine) pkg.createOwnedType(rows.get(0)[1], UMLPackage.Literals.STATE_MACHINE);
        Region region = sm.createRegion("головний");

        Map<String, State> states = new LinkedHashMap<>();
        Pseudostate initial = null;
        FinalState fin = null;
        java.util.function.Function<String, State> state = n -> states.computeIfAbsent(n,
                k -> (State) region.createSubvertex(k, UMLPackage.Literals.STATE));
        int transitions = 0;
        for (String[] r : rows) {
            if (r[0].equals("B")) {
                State s = state.apply(r[1]);
                OpaqueBehavior b = UMLFactory.eINSTANCE.createOpaqueBehavior();
                switch (r[2]) {
                    case "entry" -> s.setEntry(opaque(b, r[3]));
                    case "exit" -> s.setExit(opaque(b, r[3]));
                    case "do" -> s.setDoActivity(opaque(b, r[3]));
                    default -> {
                        Trigger t = s.createDeferrableTrigger(r[3]);
                        t.setEvent(event(r[3]));
                    }
                }
            }
            if (r[0].equals("T")) {
                Vertex src, dst;
                if (r[1].equals("[*]")) {
                    if (initial == null) {
                        initial = (Pseudostate) region.createSubvertex("початковий", UMLPackage.Literals.PSEUDOSTATE);
                        initial.setKind(PseudostateKind.INITIAL_LITERAL);
                    }
                    src = initial;
                } else src = state.apply(r[1]);
                if (r[2].equals("[*]")) {
                    if (fin == null) fin = (FinalState) region.createSubvertex("кінцевий", UMLPackage.Literals.FINAL_STATE);
                    dst = fin;
                } else dst = state.apply(r[2]);
                Transition tr = region.createTransition("t" + (++transitions));
                tr.setSource(src);
                tr.setTarget(dst);
                if (!r[3].isEmpty()) tr.createTrigger(r[3]).setEvent(event(r[3]));
                if (!r[4].isEmpty()) {
                    Constraint c = tr.createOwnedRule("умова");
                    OpaqueExpression x = (OpaqueExpression) c.createSpecification("умова", null,
                            UMLPackage.Literals.OPAQUE_EXPRESSION);
                    x.getBodies().add(r[4]);
                    tr.setGuard(c);
                }
                if (!r[5].isEmpty()) {
                    OpaqueBehavior b = UMLFactory.eINSTANCE.createOpaqueBehavior();
                    tr.setEffect(opaque(b, r[5]));
                }
            }
        }
        Diagnostic d = Diagnostician.INSTANCE.validate(model);
        List<Diagnostic> problems = d.getChildren().stream().filter(c -> c.getSeverity() >= Diagnostic.WARNING).toList();
        System.out.printf("1. StateMachine: станів %d, переходів %d, подій %d%n", states.size(), transitions, EVENTS.size());
        System.out.println("2. Валідація за обмеженнями метамоделі UML: зауважень " + problems.size());
        problems.forEach(c -> System.out.println("   " + c.getMessage()));

        Resource res = rs.createResource(URI.createFileURI(Path.of(args[1]).toAbsolutePath().toString()));
        res.getContents().add(model);
        res.save(Map.of());
        System.out.println("3. Збережено XMI: рядків " + Files.readAllLines(Path.of(args[1])).size());

        ResourceSet rs2 = new ResourceSetImpl();
        UMLResourcesUtil.init(rs2);
        Model back = (Model) rs2.getResource(URI.createFileURI(Path.of(args[1]).toAbsolutePath().toString()), true)
                .getContents().get(0);
        StateMachine sm2 = (StateMachine) back.getNestedPackage("Поведінка").getOwnedType(rows.get(0)[1]);
        List<String> out = new ArrayList<>();
        out.add("N\t" + sm2.getName());
        Region r2 = sm2.getRegions().get(0);
        for (Vertex v : r2.getSubvertices()) {
            if (v instanceof FinalState || !(v instanceof State s)) continue;
            if (s.getEntry() != null) out.add("B\t" + s.getName() + "\tentry\t" + s.getEntry().getName());
            if (s.getExit() != null) out.add("B\t" + s.getName() + "\texit\t" + s.getExit().getName());
            if (s.getDoActivity() != null) out.add("B\t" + s.getName() + "\tdo\t" + s.getDoActivity().getName());
            for (Trigger t : s.getDeferrableTriggers())
                out.add("B\t" + s.getName() + "\tdefer\t" + text(t.getEvent()));
        }
        for (Transition t : r2.getTransitions()) {
            String src = t.getSource() instanceof Pseudostate ? "[*]" : t.getSource().getName();
            String dst = t.getTarget() instanceof FinalState ? "[*]" : t.getTarget().getName();
            String trig = t.getTriggers().isEmpty() ? "" : text(t.getTriggers().get(0).getEvent());
            String guard = t.getGuard() == null ? ""
                    : ((OpaqueExpression) t.getGuard().getSpecification()).getBodies().get(0);
            String effect = t.getEffect() == null ? "" : t.getEffect().getName();
            out.add(String.join("\t", "T", src, dst, trig, guard, effect));
        }
        Files.write(Path.of(args[2]), out, StandardCharsets.UTF_8);
        System.out.println("4. XMI прочитано повторно, автомат відновлено");
    }
}
