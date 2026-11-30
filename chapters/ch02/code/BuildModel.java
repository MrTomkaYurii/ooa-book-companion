// Підрозділ 2.1. Модель предметної області як екземпляр метамоделі UML (Eclipse UML2 / EMF):
// побудова, збереження у XMI, валідація обмежень метамоделі та перетворення «модель → текст».
//
// Компіляція й запуск: див. run_model.py (класи Eclipse UML2 і EMF із дистрибутива Papyrus).
import java.io.FileWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resource.UMLResource;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class BuildModel {
    static PrimitiveType STRING, INTEGER, REAL;
    static Resource RES;

    static Property attr(Classifier c, String name, Type t, int lower, int upper) {
        Property p = (c instanceof org.eclipse.uml2.uml.Class k) ? k.createOwnedAttribute(name, t)
                : ((DataType) c).createOwnedAttribute(name, t);
        p.setLower(lower);
        p.setUpper(upper);
        return p;
    }

    static Association assoc(String name, Type a, String roleA, int la, int ua, boolean composite,
                             Type b, String roleB, int lb, int ub) {
        // кінець «roleB» належить асоціації і типізований b; composite — ціле на боці a
        Association as = ((org.eclipse.uml2.uml.Class) a).createAssociation(
                false, composite ? AggregationKind.COMPOSITE_LITERAL : AggregationKind.NONE_LITERAL, roleB, lb, ub, b,
                false, AggregationKind.NONE_LITERAL, roleA, la, ua);
        as.setName(name);
        return as;
    }

    static List<String> validate(EObject root) {
        Diagnostic d = Diagnostician.INSTANCE.validate(root);
        List<String> out = new ArrayList<>();
        for (Diagnostic c : d.getChildren()) {
            if (c.getSeverity() < Diagnostic.WARNING) continue;
            // замінити внутрішні посилання на об'єкти кваліфікованими іменами елементів моделі
            String msg = c.getMessage();
            for (Object o : c.getData())
                if (o instanceof NamedElement ne)
                    msg = msg.replaceFirst("'[^']*@[0-9a-f]+\\{[^}]*\\}'", "«" + ne.getQualifiedName().replace("$", "\\$") + "»");
            java.util.regex.Matcher m = java.util.regex.Pattern.compile("'[^']*@[0-9a-f]+\\{[^}]*#([^}]+)\\}'").matcher(msg);
            StringBuilder sb = new StringBuilder();
            while (m.find()) {
                EObject o = RES == null ? null : RES.getEObject(m.group(1));
                String q = o instanceof NamedElement ne ? ne.getQualifiedName() : "?";
                m.appendReplacement(sb, java.util.regex.Matcher.quoteReplacement("«" + q + "»"));
            }
            m.appendTail(sb);
            out.add(sb.toString());
        }
        return out;
    }

    public static void main(String[] args) throws IOException {
        String outDir = args.length > 0 ? args[0] : ".";
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Package lib = (Package) rs.getResource(URI.createURI(UMLResource.UML_PRIMITIVE_TYPES_LIBRARY_URI), true)
                .getContents().get(0);
        STRING = (PrimitiveType) lib.getOwnedType("String");
        INTEGER = (PrimitiveType) lib.getOwnedType("Integer");
        REAL = (PrimitiveType) lib.getOwnedType("Real");

        // ---------- M1: модель предметної області (рівень аналізу) ----------
        Model model = UMLFactory.eINSTANCE.createModel();
        model.setName("ПлатформаДоставки");
        model.createElementImport(STRING);
        Package dm = model.createNestedPackage("МодельПредметноїОбласті");

        DataType гроші = (DataType) dm.createOwnedType("Гроші", UMLPackage.Literals.DATA_TYPE);
        attr(гроші, "сума", REAL, 1, 1);
        attr(гроші, "валюта", STRING, 1, 1);

        Enumeration статус = dm.createOwnedEnumeration("СтатусЗамовлення");
        for (String l : List.of("створено", "оплачено", "готується", "переданоКурʼєру", "доставлено", "скасовано"))
            статус.createOwnedLiteral(l);

        org.eclipse.uml2.uml.Class клієнт = dm.createOwnedClass("Клієнт", false);
        attr(клієнт, "імʼя", STRING, 1, 1);
        attr(клієнт, "телефон", STRING, 1, 1);
        org.eclipse.uml2.uml.Class замовлення = dm.createOwnedClass("Замовлення", false);
        attr(замовлення, "номер", STRING, 1, 1);
        attr(замовлення, "статус", статус, 1, 1);
        Property сума = attr(замовлення, "сума", гроші, 1, 1);
        сума.setIsDerived(true);
        сума.setIsReadOnly(true);
        org.eclipse.uml2.uml.Class позиція = dm.createOwnedClass("ПозиціяЗамовлення", false);
        attr(позиція, "кількість", INTEGER, 1, 1);
        attr(позиція, "ціна", гроші, 1, 1);
        org.eclipse.uml2.uml.Class товар = dm.createOwnedClass("Товар", false);
        attr(товар, "назва", STRING, 1, 1);
        attr(товар, "ціна", гроші, 1, 1);
        org.eclipse.uml2.uml.Class продавець = dm.createOwnedClass("Продавець", false);
        attr(продавець, "назва", STRING, 1, 1);
        attr(продавець, "мінімальнаСума", гроші, 0, 1);

        assoc("оформлює", клієнт, "клієнт", 1, 1, false, замовлення, "замовлення", 0, LiteralUnlimitedNatural.UNLIMITED);
        assoc("розміщене в", продавець, "продавець", 1, 1, false, замовлення, "замовлення", 0, LiteralUnlimitedNatural.UNLIMITED);
        assoc("містить", замовлення, "замовлення", 1, 1, true, позиція, "позиції", 1, LiteralUnlimitedNatural.UNLIMITED);
        assoc("стосується", товар, "товар", 1, 1, false, позиція, "позиції", 0, LiteralUnlimitedNatural.UNLIMITED);
        assoc("пропонує", продавець, "продавець", 1, 1, true, товар, "товари", 0, LiteralUnlimitedNatural.UNLIMITED);

        // ---------- валідація коректної моделі ----------
        List<String> ok = validate(model);
        System.out.println("1. Валідація моделі за обмеженнями метамоделі UML: зауважень " + ok.size());
        ok.forEach(m -> System.out.println("   " + m));

        // ---------- збереження у XMI ----------
        Resource res = rs.createResource(URI.createFileURI(outDir + "/platform.uml"));
        res.getContents().add(model);
        RES = res;
        res.save(Map.of(Resource.OPTION_SAVE_ONLY_IF_CHANGED, Resource.OPTION_SAVE_ONLY_IF_CHANGED_MEMORY_BUFFER));
        int count = 0;
        for (Iterator<EObject> it = model.eAllContents(); it.hasNext(); it.next()) count++;
        System.out.println("2. Збережено XMI: platform.uml; елементів моделі: " + (count + 1));

        // ---------- рівні M1 → M2 → M3 ----------
        System.out.println("3. Метарівні: елемент моделі (M1) → метаклас UML (M2) → метаклас метаметамоделі (M3)");
        for (EObject e : List.of(замовлення, сума, статус, гроші, замовлення.getOwnedAttribute("номер", null).getType(),
                (EObject) замовлення.getAssociations().stream().filter(a -> "містить".equals(a.getName())).findFirst().get())) {
            String n = e instanceof NamedElement ne ? ne.getName() : e.toString();
            System.out.printf("   %-22s → %-16s → %s%n", n, e.eClass().getName(), e.eClass().eClass().getName());
        }

        // ---------- навмисні порушення обмежень метамоделі ----------
        System.out.println("4. Навмисні порушення та відповідь валідатора:");
        Property bad1 = attr(позиція, "знижка", INTEGER, 2, 1);                   // нижня межа > верхньої
        report("кратність [2..1] атрибута ПозиціяЗамовлення.знижка", validate(model));
        позиція.getOwnedAttributes().remove(bad1);

        Property whole = позиція.getAssociations().stream().filter(a -> "містить".equals(a.getName())).findFirst().get()
                .getMemberEnd("замовлення", null);
        whole.setUpper(LiteralUnlimitedNatural.UNLIMITED);                           // частина в кількох цілих
        report("кінець композиції з боку цілого має кратність [1..*]", validate(model));
        whole.setUpper(1);

        Generalization g1 = замовлення.createGeneralization(товар);
        Generalization g2 = товар.createGeneralization(замовлення);                  // цикл узагальнень
        report("цикл узагальнень Замовлення ↔ Товар", validate(model));
        замовлення.getGeneralizations().remove(g1);
        товар.getGeneralizations().remove(g2);

        Property dup = attr(клієнт, "телефон", STRING, 1, 1);                       // дубль імені
        report("два атрибути «телефон» у класі Клієнт", validate(model));
        клієнт.getOwnedAttributes().remove(dup);
        System.out.println("   після вилучення порушень зауважень: " + validate(model).size());

        // ---------- перетворення «модель → текст» ----------
        String py = toPython(dm);
        try (FileWriter w = new FileWriter(outDir + "/generated_domain.py", StandardCharsets.UTF_8)) { w.write(py); }
        System.out.println("5. Згенеровано generated_domain.py: рядків " + py.split("\n").length);
    }

    static void report(String what, List<String> msgs) {
        System.out.println("   • " + what + ": зауважень " + msgs.size());
        msgs.forEach(m -> System.out.println("       " + m));
    }

    // Перетворення M2T: DataType → frozen dataclass, Enumeration → Enum, Class → dataclass;
    // кінці асоціацій, що належать асоціації, стають атрибутами на протилежному боці (навігованість — проєктне рішення).
    static String toPython(Package p) {
        StringBuilder sb = new StringBuilder("\"\"\"Згенеровано з platform.uml перетворенням «модель → текст» (підрозділ 2.1).\"\"\"\n"
                + "from __future__ import annotations\nfrom dataclasses import dataclass, field\nfrom enum import Enum\n");
        Map<String, String> prim = Map.of("String", "str", "Integer", "int", "Real", "float", "Boolean", "bool");
        for (Type t : p.getOwnedTypes()) {
            if (t instanceof Enumeration en) {
                sb.append("\n\nclass ").append(en.getName()).append("(Enum):\n");
                for (EnumerationLiteral l : en.getOwnedLiterals())
                    sb.append("    ").append(l.getName()).append(" = \"").append(l.getName()).append("\"\n");
            }
        }
        for (Type t : p.getOwnedTypes()) {
            if (t instanceof Enumeration || t instanceof Association || !(t instanceof Classifier c)) continue;
            boolean value = t instanceof DataType;
            sb.append("\n\n@dataclass").append(value ? "(frozen=True)" : "").append("\nclass ").append(t.getName()).append(":\n");
            List<String> req = new ArrayList<>(), opt = new ArrayList<>(), derived = new ArrayList<>();
            for (Property a : c.getAttributes()) {
                String ty = prim.getOrDefault(a.getType().getName(), a.getType().getName());
                if (a.isDerived()) { derived.add("    # /" + a.getName() + " : " + ty + " — похідний атрибут: реалізувати як метод\n"); continue; }
                if (a.getUpper() == 1 && a.getLower() == 1) req.add("    " + a.getName() + ": " + ty + "\n");
                else if (a.getUpper() == 1) opt.add("    " + a.getName() + ": " + ty + " | None = None\n");
                else opt.add("    " + a.getName() + ": list[" + ty + "] = field(default_factory=list)\n");
            }
            if (!value) for (Association as : c.getAssociations()) {
                for (Property end : as.getOwnedEnds()) {
                    Property other = end.getOtherEnd();
                    if (other.getType() != c || end.getType() == c) continue;
                    String ty = end.getType().getName();
                    String kind = end.isComposite() || other.isComposite() ? "композиція" : "асоціація";
                    String line = end.getUpper() == 1
                            ? "    " + end.getName() + ": " + ty + (end.getLower() == 0 ? " | None = None" : "")
                            : "    " + end.getName() + ": list[" + ty + "] = field(default_factory=list)";
                    String s = line + "  # " + kind + " «" + as.getName() + "» [" + end.getLower() + ".."
                            + (end.getUpper() < 0 ? "*" : end.getUpper()) + "]\n";
                    if (end.getUpper() == 1 && end.getLower() == 1) req.add(s); else opt.add(s);
                }
            }
            req.forEach(sb::append);
            opt.forEach(sb::append);
            derived.forEach(sb::append);
            if (req.isEmpty() && opt.isEmpty()) sb.append("    pass\n");
        }
        return sb.toString();
    }
}
