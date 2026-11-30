// Завдання 2.1-4. Перетворення «модель → текст», що враховує навігованість і позначку «id»:
//   • навігований кінець-композиція                  → вкладений список об’єктів (частини агрегата);
//   • навігований кінець до класу з атрибутом «id»   → поле <роль>_<ід> : str (посилання на інший агрегат за ідентифікатором);
//   • навігований кінець до класу без «id»           → пряме посилання (як у вихідному toPython);
//   • ненавігований кінець                           → нічого (у вихідному toPython такі кінці ставали атрибутами).
// Модель — проєктна модель UC1 (рис. 1.19, версія v2 з мінімальною сумою). Вихід: generated_uc1.py поруч із цим файлом.
import java.io.FileWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resource.UMLResource;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class ToPythonIds {
    static PrimitiveType STRING, INTEGER;

    static Property attr(Classifier c, String name, Type t, int lower, int upper) {
        Property p = (c instanceof org.eclipse.uml2.uml.Class k) ? k.createOwnedAttribute(name, t)
                : ((DataType) c).createOwnedAttribute(name, t);
        p.setLower(lower);
        p.setUpper(upper);
        return p;
    }

    static Property id(Classifier c, String name) {
        Property p = attr(c, name, STRING, 1, 1);
        p.addKeyword("id");                       // позначка (keyword) «id»; зі стереотипом профілю логіка та сама
        p.setIsReadOnly(true);
        return p;
    }

    /** Односпрямована асоціація: кінець roleB навігований з a (належить класу a), кінець roleA — асоціації. */
    static void nav(String name, org.eclipse.uml2.uml.Class a, boolean composite, Type b, String roleB, int lb, int ub, String roleA) {
        Association as = a.createAssociation(true, composite ? AggregationKind.COMPOSITE_LITERAL : AggregationKind.NONE_LITERAL,
                roleB, lb, ub, b, false, AggregationKind.NONE_LITERAL, roleA,
                composite ? 1 : 0, composite ? 1 : LiteralUnlimitedNatural.UNLIMITED);   // ціле композиції — [1..1]
        as.setName(name);
    }

    static Property idOf(Type t) {
        if (!(t instanceof Classifier c)) return null;
        for (Property p : c.getAttributes()) if (p.hasKeyword("id")) return p;
        return null;
    }

    public static void main(String[] args) throws IOException {
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Model model = UMLFactory.eINSTANCE.createModel();
        model.setName("UC1");
        Package lib = UMLResourcesUtil.load(rs, org.eclipse.emf.common.util.URI.createURI(UMLResource.UML_PRIMITIVE_TYPES_LIBRARY_URI), UMLPackage.Literals.PACKAGE);
        model.createPackageImport(lib);
        STRING = (PrimitiveType) lib.getOwnedType("String");
        INTEGER = (PrimitiveType) lib.getOwnedType("Integer");
        Package dm = model.createNestedPackage("ПроєктнаМодель");

        DataType гроші = (DataType) dm.createOwnedType("Гроші", UMLPackage.Literals.DATA_TYPE);
        attr(гроші, "копійки", INTEGER, 1, 1);
        attr(гроші, "валюта", STRING, 1, 1);
        Enumeration статус = dm.createOwnedEnumeration("СтатусЗамовлення");
        for (String l : List.of("СТВОРЕНО", "ОПЛАЧЕНО", "СКАСОВАНО")) статус.createOwnedLiteral(l);

        org.eclipse.uml2.uml.Class клієнт = dm.createOwnedClass("Клієнт", false);
        id(клієнт, "ід");
        attr(клієнт, "імʼя", STRING, 1, 1);
        org.eclipse.uml2.uml.Class продавець = dm.createOwnedClass("Продавець", false);
        id(продавець, "ід");
        attr(продавець, "назва", STRING, 1, 1);
        attr(продавець, "мінімальна_сума", гроші, 1, 1);
        org.eclipse.uml2.uml.Class товар = dm.createOwnedClass("Товар", false);
        id(товар, "ід");
        attr(товар, "назва", STRING, 1, 1);
        attr(товар, "ціна", гроші, 1, 1);
        DataType позиція = (DataType) dm.createOwnedType("ПозиціяЗамовлення", UMLPackage.Literals.DATA_TYPE);
        attr(позиція, "кількість", INTEGER, 1, 1);
        attr(позиція, "ціна", гроші, 1, 1);
        org.eclipse.uml2.uml.Class замовлення = dm.createOwnedClass("Замовлення", false);
        id(замовлення, "номер");
        attr(замовлення, "статус", статус, 0, 1);

        // Навігованість — проєктні рішення рис. 1.19: замовлення знає позиції (композиція), клієнта й продавця;
        // позиція знає товар; товар знає продавця. Позиція — тип даних, тож її кінець «товар» стає атрибутом позиції.
        nav("містить", замовлення, true, позиція, "позиції", 1, LiteralUnlimitedNatural.UNLIMITED, "замовлення");
        nav("оформлює", замовлення, false, клієнт, "клієнт", 1, 1, "замовлення");
        nav("розміщене в", замовлення, false, продавець, "продавець", 1, 1, "замовлення");
        nav("пропонує", товар, false, продавець, "продавець", 1, 1, "товари");
        Property товарПозиції = attr(позиція, "товар", товар, 1, 1);         // DataType не може володіти кінцем асоціації як Class
        товарПозиції.setAggregation(AggregationKind.NONE_LITERAL);

        List<String> msgs = BuildModel.validate(model);
        System.out.println("Валідація проєктної моделі UC1: зауважень " + msgs.size());
        msgs.forEach(m -> System.out.println("   " + m));
        String py = toPython(dm);
        try (FileWriter w = new FileWriter(args[0] + "/generated_uc1.py", StandardCharsets.UTF_8)) { w.write(py); }
        System.out.println("Згенеровано generated_uc1.py: рядків " + py.split("\n").length);
    }

    static String field(String role, Type t, int lower, int upper, boolean composite, String note) {
        Property id = composite ? null : idOf(t);
        if (id != null && !(t instanceof DataType)) {
            String n = role + "_" + id.getName();
            return upper == 1 ? "    " + n + ": str" + (lower == 0 ? " | None = None" : "") + "  # → " + t.getName() + " за «id» (" + note + ")\n"
                    : "    " + n + ": list[str] = field(default_factory=list)  # → " + t.getName() + " за «id» (" + note + ")\n";
        }
        String ty = Map.of("String", "str", "Integer", "int").getOrDefault(t.getName(), t.getName());
        return upper == 1 ? "    " + role + ": " + ty + (lower == 0 ? " | None = None" : "") + "  # " + note + "\n"
                : "    " + role + ": list[" + ty + "] = field(default_factory=list)  # " + note + "\n";
    }

    static String toPython(Package p) {
        StringBuilder sb = new StringBuilder("\"\"\"Згенеровано ToPythonIds (завдання 2.1-4) з проєктної моделі UC1: навігованість і «id».\"\"\"\n"
                + "from __future__ import annotations\nfrom dataclasses import dataclass, field\nfrom enum import Enum\n");
        for (Type t : p.getOwnedTypes())
            if (t instanceof Enumeration en) {
                sb.append("\n\nclass ").append(en.getName()).append("(Enum):\n");
                for (EnumerationLiteral l : en.getOwnedLiterals())
                    sb.append("    ").append(l.getName()).append(" = \"").append(l.getName().toLowerCase()).append("\"\n");
            }
        for (Type t : p.getOwnedTypes()) {
            if (t instanceof Enumeration || t instanceof Association || !(t instanceof Classifier c)) continue;
            boolean value = t instanceof DataType;
            sb.append("\n\n@dataclass").append(value ? "(frozen=True)" : "").append("\nclass ").append(t.getName()).append(":\n");
            List<String> req = new ArrayList<>(), opt = new ArrayList<>();
            for (Property a : c.getAttributes()) {                 // власні атрибути + навіговані кінці, якими володіє клас
                boolean end = a.getAssociation() != null;
                String note = end ? (a.isComposite() ? "композиція «" : "асоціація «") + a.getAssociation().getName() + "»"
                        : (a.hasKeyword("id") ? "«id»" : "атрибут");
                if (!end && a.getType() instanceof org.eclipse.uml2.uml.Class) note = "посилання-атрибут";
                String s = field(a.getName(), a.getType(), a.getLower(), a.getUpper(), a.isComposite(), note);
                (a.getLower() >= 1 && a.getUpper() == 1 ? req : opt).add(s);
            }
            req.forEach(sb::append);
            opt.forEach(sb::append);
        }
        return sb.toString();
    }
}
