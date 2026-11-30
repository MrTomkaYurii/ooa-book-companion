// Завдання 7.1-2 (навігація кінцями 0..1 на знімку без звʼязку) і 7.1-3 (колекції в агрегатах).
//
//   java NavCollections <модель.ecore>
//
// У виразах контрактів параметр «замовлення» (або result) замінено на self; параметри «курʼєр» та
// «адреса» передано як змінні середовища обчислення.
import java.nio.file.Path;
import java.util.List;

import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.*;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.xmi.impl.EcoreResourceFactoryImpl;
import org.eclipse.ocl.ecore.Constraint;
import org.eclipse.ocl.ecore.EcoreFactory;
import org.eclipse.ocl.ecore.OCL;
import org.eclipse.ocl.ecore.Variable;
import org.eclipse.ocl.helper.OCLHelper;

public class NavCollections {
    static EPackage pk;

    static EObject make(String cls) {
        return pk.getEFactoryInstance().create((EClass) pk.getEClassifier(cls));
    }

    static void set(EObject o, String f, Object v) {
        o.eSet(o.eClass().getEStructuralFeature(f), v);
    }

    @SuppressWarnings("unchecked")
    static void add(EObject o, String f, EObject v) {
        ((List<EObject>) o.eGet(o.eClass().getEStructuralFeature(f))).add(v);
    }

    static String eval(EObject self, String text, Object[][] vars) {
        OCL ocl = OCL.newInstance();
        for (Object[] v : vars) {
            Variable var = EcoreFactory.eINSTANCE.createVariable();
            var.setName((String) v[0]);
            var.setType((EClass) pk.getEClassifier((String) v[1]));
            ocl.getEnvironment().addElement((String) v[0], var, true);
            ocl.getEvaluationEnvironment().add((String) v[0], v[2]);
        }
        OCLHelper<EClassifier, EOperation, EStructuralFeature, Constraint> h = ocl.createOCLHelper();
        h.setContext(self.eClass());
        try {
            Object value = ocl.evaluate(self, h.createQuery(text));
            return ocl.isInvalid(value) ? "invalid" : String.valueOf(value);
        } catch (Exception ex) {
            return "помилка: " + ex.getMessage();
        }
    }

    public static void main(String[] args) {
        ResourceSet rs = new ResourceSetImpl();
        rs.getResourceFactoryRegistry().getExtensionToFactoryMap().put("ecore", new EcoreResourceFactoryImpl());
        Resource r = rs.getResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()), true);
        pk = (EPackage) r.getContents().get(0);
        EPackage.Registry.INSTANCE.put(pk.getNsURI(), pk);

        EObject courier = make("Курʼєр");
        set(courier, "імʼя", "Остап");
        EObject address = make("Адреса");
        EObject bare = make("Замовлення");                 // знімок А: доставки немає
        EObject waiting = make("Замовлення");              // знімок Б: доставка без курʼєра й фактичного часу
        EObject delivery = make("Доставка");
        set(waiting, "доставка", delivery);
        EObject busy = make("Курʼєр");                     // курʼєр з незавершеною доставкою
        set(busy, "імʼя", "Ірина");
        EObject other = make("Замовлення");
        EObject open = make("Доставка");
        set(other, "доставка", open);
        set(open, "курʼєр", busy);

        System.out.println("== Завдання 2. Навігація кінцями 0..1");
        String[][] navigation = {
            {"Н1", "неПризначено / безКурʼєра / курʼєраЗвільнено", "self.доставка.курʼєр = null"},
            {"Н2", "П2_курʼєрПризначений", "self.доставка.курʼєр <> null"},
            {"Н3", "П2_свійКурʼєр, Q1_призначено", "self.доставка.курʼєр = courier"},
            {"Н4", "Q1_доставлено (частина)", "self.доставка.фактичнийЧас <> null"},
            {"Н5", "Q4_доставкаБезКурʼєра", "self.доставка.адреса = address and self.доставка.курʼєр = null"},
            {"Н1з", "захищений варіант Н1", "self.доставка <> null and self.доставка.курʼєр = null"},
            {"Н1а", "захист через oclIsUndefined", "self.доставка.oclIsUndefined() or self.доставка.курʼєр.oclIsUndefined()"},
            {"Н2з", "захищений варіант Н2", "not self.доставка.oclIsUndefined() and self.доставка.курʼєр <> null"},
        };
        Object[][] vars = {{"courier", "Курʼєр", courier}, {"address", "Адреса", address}};
        System.out.printf("%-4s %-46s %-68s %-14s %s%n", "", "обмеження", "вираз", "А: без дост.", "Б: без курʼєра");
        for (String[] n : navigation)
            System.out.printf("%-4s %-46s %-68s %-14s %s%n", n[0], n[1], n[2], eval(bare, n[2], vars),
                              eval(waiting, n[2], vars));
        String[][] courierExpr = {
            {"П3_вільний", "self.доставки->forAll(д | д.фактичнийЧас <> null)"},
            {"Q2_одинАктивний", "self.доставки->select(д | д.фактичнийЧас = null)->size() = 1"},
        };
        for (String[] n : courierExpr)
            System.out.println(n[0] + ": курʼєр без доставок = " + eval(courier, n[1], new Object[0][])
                    + ", курʼєр з незавершеною доставкою = " + eval(busy, n[1], new Object[0][]));
        String guard = "self.фактичнийЧас <> null implies self.фактичнийЧас.значення > self.замовлення.часСтворення.значення";
        System.out.println("Д1а без фактичного часу = " + eval(delivery, guard, new Object[0][]));
        System.out.println("незахищене self.фактичнийЧас.значення = "
                + eval(delivery, "self.фактичнийЧас.значення", new Object[0][]));

        System.out.println("== Завдання 3. Дві позиції з ОДНИМ товаром, по 2 одиниці");
        EObject product = make("Товар");
        set(product, "назва", "Лимонад");
        EObject order = make("Замовлення");
        for (int i = 0; i < 2; i++) {
            EObject line = make("ПозиціяЗамовлення");
            set(line, "кількість", 2);
            set(line, "товар", product);
            add(order, "позиції", line);
        }
        String[][] queries = {
            {"різні1", "self.позиції.товар->asSet()->size()"},
            {"різні2", "self.позиції->collect(п | п.товар)->asSet()->size()"},
            {"різні3", "self.позиції->iterate(п; a : Set(Товар) = Set{} | a->including(п.товар))->size()"},
            {"пастка-р", "self.позиції.товар->size()"},
            {"од1", "self.позиції.кількість->sum()"},
            {"од2", "self.позиції->collect(п | п.кількість)->sum()"},
            {"од3", "self.позиції->iterate(п; a : Integer = 0 | a + п.кількість)"},
            {"пастка-о1", "self.позиції.кількість->asSet()->sum()"},
            {"пастка-о2", "self.позиції->collect(п | п.кількість)->asSet()->sum()"},
        };
        for (String[] q : queries)
            System.out.printf("%-10s %-90s = %s%n", q[0], q[1], eval(order, q[1], new Object[0][]));
    }
}
