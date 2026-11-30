// Підрозділ 3.2, завдання 1, 2, 5, 6. Рушій Eclipse OCL над Ecore-моделлю, побудованою з табличного опису.
//
// Використання: java OclTool <model.spec> <script.txt>
// model.spec (поля через TAB):  C імʼя class|enum   L перелік літерал   A клас атрибут тип низ верх похідний(0|1)
//                               R клас роль ціль низ верх композиція(0|1)   O клас операція "п:Тип,п:Тип"
// script.txt:  DOC файл.ocl | INV код клас вираз | PRE код клас операція вираз | POST код клас операція вираз
//              OBJ імʼя клас | SET обʼєкт атрибут значення | ADD обʼєкт роль обʼєкт
//              SNAP імʼя обʼєкт | CHECK код обʼєкт | POSTENGINE код обʼєкт | EVAL мітка обʼєкт вираз | SAY текст
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

import org.eclipse.emf.ecore.*;
import org.eclipse.emf.ecore.util.EcoreUtil;
import org.eclipse.ocl.OCLInput;
import org.eclipse.ocl.ecore.Constraint;
import org.eclipse.ocl.ecore.OCL;
import org.eclipse.ocl.helper.OCLHelper;

public class OclTool {
    static final EcoreFactory F = EcoreFactory.eINSTANCE;
    static final EPackage PK = F.createEPackage();
    static final Map<String, EObject> OBJ = new LinkedHashMap<>();

    static EClassifier type(String n) {
        return switch (n) {
            case "Integer" -> EcorePackage.Literals.EINT;
            case "Real" -> EcorePackage.Literals.EDOUBLE;
            case "String" -> EcorePackage.Literals.ESTRING;
            case "Boolean" -> EcorePackage.Literals.EBOOLEAN;
            default -> PK.getEClassifier(n);
        };
    }

    static EClass cls(String n) { return (EClass) PK.getEClassifier(n); }

    static String shorten(Throwable e) {
        String m = String.valueOf(e.getMessage()).replaceAll("\\s+", " ");
        return m.length() > 120 ? m.substring(0, 120) + "…" : m;
    }

    static void build(List<String[]> rows) {
        PK.setName("доставка");
        PK.setNsURI("http://lambert.book/delivery");
        PK.setNsPrefix("d");
        for (String[] r : rows) if (r[0].equals("C")) {
            if (r[2].equals("enum")) { EEnum e = F.createEEnum(); e.setName(r[1]); PK.getEClassifiers().add(e); }
            else { EClass c = F.createEClass(); c.setName(r[1]); PK.getEClassifiers().add(c); }
        }
        for (String[] r : rows) {
            if (r[0].equals("L")) {
                EEnum e = (EEnum) PK.getEClassifier(r[1]);
                EEnumLiteral l = F.createEEnumLiteral(); l.setName(r[2]); l.setValue(e.getELiterals().size());
                e.getELiterals().add(l);
            }
            if (r[0].equals("A")) {
                EClassifier t = type(r[3]);
                if (t == null) { System.out.println("МОДЕЛЬ: невідомий тип " + r[3] + " атрибута " + r[1] + "." + r[2]); continue; }
                EStructuralFeature f;
                if (t instanceof EClass target) { EReference x = F.createEReference(); x.setContainment(false); x.setEType(target); f = x; }
                else { EAttribute x = F.createEAttribute(); x.setEType(t); f = x; }
                f.setName(r[2]); f.setLowerBound(Integer.parseInt(r[4])); f.setUpperBound(Integer.parseInt(r[5]));
                f.setDerived(r[6].equals("1"));
                cls(r[1]).getEStructuralFeatures().add(f);
            }
            if (r[0].equals("R")) {
                EReference x = F.createEReference(); x.setName(r[2]); x.setEType(cls(r[3]));
                x.setLowerBound(Integer.parseInt(r[4])); x.setUpperBound(Integer.parseInt(r[5]));
                x.setContainment(r[6].equals("1"));
                cls(r[1]).getEStructuralFeatures().add(x);
            }
            if (r[0].equals("O")) {
                EOperation op = F.createEOperation(); op.setName(r[2]);
                if (r.length > 3) for (String p : r[3].split(",")) {
                    String[] nt = p.split(":");
                    EParameter par = F.createEParameter(); par.setName(nt[0]); par.setEType(type(nt[1]));
                    op.getEParameters().add(par);
                }
                cls(r[1]).getEOperations().add(op);
            }
        }
        EPackage.Registry.INSTANCE.put(PK.getNsURI(), PK);
    }

    @SuppressWarnings("unchecked")
    public static void main(String[] args) throws Exception {
        List<String[]> rows = new ArrayList<>();
        for (String line : Files.readAllLines(Path.of(args[0]))) if (!line.isBlank()) rows.add(line.split("\t"));
        build(rows);
        OCL ocl = OCL.newInstance();
        OCLHelper<EClassifier, EOperation, EStructuralFeature, Constraint> h = ocl.createOCLHelper();
        Map<String, Constraint> cons = new LinkedHashMap<>();
        for (String line : Files.readAllLines(Path.of(args[1]))) {
            if (line.isBlank()) continue;
            String[] w = line.split("\t");
            try {
                switch (w[0]) {
                    case "SAY" -> System.out.println(w[1]);
                    case "DOC" -> {
                        List<Constraint> all = OCL.newInstance().parse(new OCLInput(Files.readString(Path.of(w[1]))));
                        System.out.println("DOC\tok\t" + all.size());
                    }
                    case "INV" -> {
                        if (cls(w[2]) == null) { System.out.println("PARSE\t" + w[1] + "\tfail\tнемає класу " + w[2]); break; }
                        h.setContext(cls(w[2]));
                        cons.put(w[1], h.createInvariant(w[3]));
                        System.out.println("PARSE\t" + w[1] + "\tok");
                    }
                    case "PRE", "POST" -> {
                        EOperation op = cls(w[2]).getEOperations().stream().filter(o -> o.getName().equals(w[3])).findFirst().get();
                        h.setOperationContext(cls(w[2]), op);
                        cons.put(w[1], w[0].equals("PRE") ? h.createPrecondition(w[4]) : h.createPostcondition(w[4]));
                        System.out.println("PARSE\t" + w[1] + "\tok");
                    }
                    case "OBJ" -> OBJ.put(w[1], PK.getEFactoryInstance().create(cls(w[2])));
                    case "SET" -> {
                        EObject o = OBJ.get(w[1]);
                        EStructuralFeature f = o.eClass().getEStructuralFeature(w[2]);
                        if (f instanceof EReference) o.eSet(f, OBJ.get(w[3]));
                        else if (f.getEType() instanceof EEnum e) o.eSet(f, e.getEEnumLiteral(w[3]).getInstance());
                        else o.eSet(f, EcoreUtil.createFromString((EDataType) f.getEType(), w[3]));
                    }
                    case "ADD" -> {
                        EObject o = OBJ.get(w[1]);
                        ((List<EObject>) o.eGet(o.eClass().getEStructuralFeature(w[2]))).add(OBJ.get(w[3]));
                    }
                    case "SNAP" -> OBJ.put(w[1], EcoreUtil.copy(OBJ.get(w[2])));
                    case "CHECK" -> {
                        if (!cons.containsKey(w[1])) break;
                        Object v = ocl.createQuery(cons.get(w[1])).evaluate(OBJ.get(w[2]));
                        System.out.println("CHECK\t" + w[1] + "\t" + w[2] + "\t"
                                + (v == ocl.getEnvironment().getOCLStandardLibrary().getInvalid() ? "invalid" : v));
                    }
                    case "POSTENGINE" -> {
                        boolean v = ocl.check(OBJ.get(w[2]), cons.get(w[1]));
                        System.out.println("CHECK\t" + w[1] + "\t" + w[2] + "\t" + v);
                    }
                    case "EVAL" -> {
                        h.setContext(OBJ.get(w[2]).eClass());
                        System.out.println("EVAL\t" + w[1] + "\t" + ocl.createQuery(h.createQuery(w[3])).evaluate(OBJ.get(w[2])));
                    }
                    default -> System.out.println("невідома команда " + w[0]);
                }
            } catch (Exception | AssertionError | StackOverflowError e) {
                String kind = w[0].equals("DOC") ? "DOC" : w[0].equals("INV") || w[0].startsWith("P") && !w[0].equals("POSTENGINE") ? "PARSE" : "ERROR";
                System.out.println(kind + "\t" + (w.length > 1 && !w[0].equals("DOC") ? w[1] : "") + "\tfail\t"
                        + e.getClass().getSimpleName() + ": " + shorten(e));
            }
        }
    }
}
