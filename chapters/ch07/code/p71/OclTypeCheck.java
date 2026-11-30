// Підрозділ 7.1. Перевірка типів OCL-виразів кейсу еталонним рушієм Eclipse OCL (з дистрибутива Papyrus).
//
// Використання:
//   java OclTypeCheck <модель.ecore> <завдання.txt>        — розбір кожного обмеження окремо, тип тіла або помилка;
//   java OclTypeCheck <модель.ecore> --demo                — обчислення запитів про колекції на обʼєктах (рівень M0).
// Файл завдань: блоки, розділені рядком «====»; перший рядок блоку «# назва», далі текст обмеження з «context ...».
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.*;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.xmi.impl.EcoreResourceFactoryImpl;
import org.eclipse.ocl.OCLInput;
import org.eclipse.ocl.ParserException;
import org.eclipse.ocl.ecore.Constraint;
import org.eclipse.ocl.ecore.OCL;
import org.eclipse.ocl.helper.OCLHelper;

public class OclTypeCheck {
    static EPackage load(String path) {
        ResourceSet rs = new ResourceSetImpl();
        rs.getResourceFactoryRegistry().getExtensionToFactoryMap().put("ecore", new EcoreResourceFactoryImpl());
        Resource r = rs.getResource(URI.createFileURI(Path.of(path).toAbsolutePath().toString()), true);
        EPackage pk = (EPackage) r.getContents().get(0);
        EPackage.Registry.INSTANCE.put(pk.getNsURI(), pk);
        return pk;
    }

    static String typeName(EClassifier t) {
        if (t == null) return "?";
        return t.getName();
    }

    public static void main(String[] args) throws Exception {
        EPackage pk = load(args[0]);
        if (args.length > 1 && args[1].equals("--demo")) { demo(pk); return; }
        String all = Files.readString(Path.of(args[1])).replace("\r\n", "\n");
        int ok = 0, bad = 0;
        Map<String, Integer> kinds = new LinkedHashMap<>();
        for (String blk : all.split("\n====\n")) {
            blk = blk.strip();
            if (blk.isEmpty()) continue;
            String name = blk.lines().findFirst().orElse("").replaceFirst("^#\\s*", "");
            String text = blk.substring(blk.indexOf('\n') + 1);
            OCL ocl = OCL.newInstance();
            try {
                List<Constraint> cs = ocl.parse(new OCLInput("package " + pk.getName() + "\n" + text + "\nendpackage\n"));
                Constraint c = cs.get(cs.size() - 1);
                EClassifier t = (EClassifier) c.getSpecification().getBodyExpression().getType();
                System.out.println("ТАК   " + name + "  : " + typeName(t));
                ok++;
            } catch (ParserException ex) {
                String m = ex.getMessage().replaceAll("\\s+", " ");
                System.out.println("ПОМ   " + name + "\n      " + m);
                String k = m.contains("Unrecognized variable") ? "невідоме імʼя"
                        : m.contains("Cannot find operation") ? "немає операції для типів"
                        : m.contains("must be a collection") || m.contains("collection") ? "колекція / одиночне значення"
                        : m.contains("does not conform") || m.contains("conform") ? "невідповідність типів"
                        : m.contains("Cannot find") ? "немає властивості" : "інше";
                kinds.merge(k, 1, Integer::sum);
                bad++;
            }
        }
        System.out.println("\nПідсумок: розібрано без помилок " + ok + ", з помилками " + bad + " з " + (ok + bad));
        for (var e : kinds.entrySet()) System.out.println("  " + e.getKey() + ": " + e.getValue());
    }

    // ---------------------------------------------------------------- обчислення запитів на обʼєктах
    static EObject make(EPackage pk, String cls) {
        return pk.getEFactoryInstance().create((EClass) pk.getEClassifier(cls));
    }

    static void set(EObject o, String f, Object v) {
        o.eSet(o.eClass().getEStructuralFeature(f), v);
    }

    @SuppressWarnings("unchecked")
    static void add(EObject o, String f, EObject v) {
        ((List<EObject>) o.eGet(o.eClass().getEStructuralFeature(f))).add(v);
    }

    static EObject money(EPackage pk, double s) {
        EObject g = make(pk, "Гроші");
        set(g, "сума", s);
        set(g, "валюта", "UAH");
        return g;
    }

    static void demo(EPackage pk) throws Exception {
        // Продавець пр1, два товари з однаковою ціною 45 грн; замовлення з двома позиціями цих товарів
        EObject пр1 = make(pk, "Продавець");
        set(пр1, "назва", "Піцерія «Тераса»");
        set(пр1, "мінімальнаСума", money(pk, 200));
        EObject т2 = make(pk, "Товар"); set(т2, "назва", "Лимонад"); set(т2, "ціна", money(pk, 45));
        EObject т4 = make(pk, "Товар"); set(т4, "назва", "Морс"); set(т4, "ціна", money(pk, 45));
        add(пр1, "товари", т2); add(пр1, "товари", т4);
        EObject з = make(pk, "Замовлення");
        set(з, "номер", "З-0007");
        EObject д = make(pk, "Доставка");
        set(з, "доставка", д);
        set(з, "продавець", пр1);
        for (EObject т : List.of(т2, т4)) {
            EObject п = make(pk, "ПозиціяЗамовлення");
            set(п, "кількість", 2);
            set(п, "ціна", money(pk, 45));
            set(п, "товар", т);
            add(з, "позиції", п);
        }
        String[][] qs = {
            {"Д1", "self.позиції.товар.продавець"},
            {"Д2", "self.позиції.товар.продавець->size()"},
            {"Д3", "self.позиції.товар.продавець->asSet()->size()"},
            {"Д4", "self.позиції.ціна.сума->sum()"},
            {"Д5", "self.позиції->collect(п | п.ціна.сума * п.кількість)->sum()"},
            {"Д6", "self.позиції->collect(п | п.ціна.сума)->asSet()->sum()"},
            {"Д7", "self.позиції->collect(п | п.ціна.сума * п.кількість)->asSet()->sum()"},
            {"Д8", "self.доставка.курʼєр"},
            {"Д9", "self.доставка.курʼєр.імʼя"},
            {"Д10", "self.доставка.курʼєр->isEmpty()"},
            {"Д11", "self.доставка.курʼєр.імʼя.size() > 0"},
            {"Д12", "self.доставка.курʼєр.імʼя.size() > 0 or true"},
            {"Д13", "self.позиції->iterate(п; acc : Real = 0 | acc + п.ціна.сума * п.кількість)"},
            {"Д14", "self.позиції->forAll(п1, п2 | п1 <> п2 implies п1.товар <> п2.товар)"},
            {"Д15", "self.позиції->forAll(п | п.ціна = п.товар.ціна)"},
            {"Д16", "self.позиції->forAll(п | п.ціна.сума = п.товар.ціна.сума and п.ціна.валюта = п.товар.ціна.валюта)"},
        };
        OCL ocl = OCL.newInstance();
        OCLHelper<EClassifier, EOperation, EStructuralFeature, Constraint> h = ocl.createOCLHelper();
        h.setContext((EClass) pk.getEClassifier("Замовлення"));
        System.out.println("Обʼєкти: замовлення З-0007, дві позиції (Лимонад і Морс, по 2 шт. × 45 грн), курʼєра не призначено");
        for (String[] q : qs) {
            try {
                var expr = h.createQuery(q[1]);
                Object v = ocl.evaluate(з, expr);
                String vs;
                if (v instanceof java.util.Collection<?> col) {
                    List<String> xs = new ArrayList<>();
                    for (Object x : col) xs.add(x instanceof EObject eo && eo.eClass().getEStructuralFeature("назва") != null
                            ? String.valueOf(eo.eGet(eo.eClass().getEStructuralFeature("назва"))) : String.valueOf(x));
                    vs = col.getClass().getSimpleName().replace("Impl", "").replace("Hash", "").replace("Linked", "") + xs;
                } else if (ocl.isInvalid(v)) vs = "invalid";
                else vs = String.valueOf(v);
                System.out.printf("%-4s %-75s : %-12s = %s%n", q[0], q[1], typeName((EClassifier) expr.getType()), vs);
            } catch (ParserException ex) {
                System.out.printf("%-4s %-75s : ПОМИЛКА %s%n", q[0], q[1], ex.getMessage().replaceAll("\\s+", " "));
            }
        }
    }
}
