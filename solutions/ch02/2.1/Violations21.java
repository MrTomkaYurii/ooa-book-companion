// Завдання 2.1-3. Додаткові навмисні порушення обмежень метамоделі UML для моделі BuildModel.java.
// Компілюється разом з chapters/ch02/code/BuildModel.java (використовує його validate() для читабельних повідомлень).
// Запуск: python solutions/ch02/2.1/run_violations.py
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
        System.out.println("• " + what + ": зауважень " + msgs.size());
        msgs.forEach(m -> System.out.println("    " + m));
        undo.run();
    }

    static void api(String what, java.lang.Class<?> type, String method, java.lang.Class<?>... args) {
        try {
            Method m = type.getMethod(method, args);
            System.out.println("• " + what + ": метод " + type.getSimpleName() + "." + m.getName() + " існує");
        } catch (NoSuchMethodException e) {
            System.out.println("• " + what + ": неможливо створити — у " + type.getSimpleName() + " немає методу " + method);
        }
    }

    public static void main(String[] args) {
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Model model = UMLFactory.eINSTANCE.createModel();
        model.setName("ПлатформаДоставки");
        dm = model.createNestedPackage("МодельПредметноїОбласті");
        org.eclipse.uml2.uml.Class курʼєр = dm.createOwnedClass("Курʼєр", false);
        org.eclipse.uml2.uml.Class замовлення = dm.createOwnedClass("Замовлення", false);
        Enumeration статус = dm.createOwnedEnumeration("СтатусЗамовлення");
        статус.createOwnedLiteral("створено");
        System.out.println("0. Вихідна модель: зауважень " + BuildModel.validate(model).size());

        System.out.println("1. Порушення, які API дозволяє створити:");
        Enumeration[] порожнє = new Enumeration[1];
        check("перелічення без жодного літерала «ТипТранспорту»",
                () -> порожнє[0] = dm.createOwnedEnumeration("ТипТранспорту"),
                () -> порожнє[0].destroy());

        Generalization[] g = new Generalization[1];
        check("узагальнення: клас Курʼєр — підтип перелічення СтатусЗамовлення",
                () -> g[0] = курʼєр.createGeneralization(статус),
                () -> g[0].destroy());

        Association[] a = new Association[1];
        check("асоціація «доставляє» лише з одним кінцем",
                () -> {
                    a[0] = (Association) dm.createOwnedType("доставляє", UMLPackage.Literals.ASSOCIATION);
                    a[0].createOwnedEnd("замовлення", замовлення);
                },
                () -> a[0].destroy());

        Property[] p = new Property[1];
        check("атрибут без типу Курʼєр.рейтинг (для порівняння)",
                () -> p[0] = курʼєр.createOwnedAttribute("рейтинг", null),
                () -> p[0].destroy());

        System.out.println("2. Порушення, які API не дозволяє навіть записати (система типів Java = метамодель):");
        api("кратність літерала перелічення", EnumerationLiteral.class, "setLower", int.class);
        api("літерал перелічення всередині класу", org.eclipse.uml2.uml.Class.class, "createOwnedLiteral", String.class);
        api("атрибут у перелічення-літерала", EnumerationLiteral.class, "createOwnedAttribute", String.class, Type.class);
        System.out.println("   EnumerationLiteral є MultiplicityElement? " + MultiplicityElement.class.isAssignableFrom(EnumerationLiteral.class));
        System.out.println("   Enumeration є Classifier (тож узагальнення технічно можливе)? " + Classifier.class.isAssignableFrom(Enumeration.class));
        System.out.println("3. Після відкату порушень: зауважень " + BuildModel.validate(model).size());
    }
}
