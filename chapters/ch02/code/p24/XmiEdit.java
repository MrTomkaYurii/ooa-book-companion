// Підрозділ 2.4. Інкрементне редагування моделі в XMI так, як це робить інструмент моделювання (Papyrus):
// завантажити версію 1, внести три зміни версії 2 через API Eclipse UML2, зберегти. Ідентифікатори
// наявних елементів зберігаються, нові елементи отримують нові ідентифікатори.
//
// Використання: java XmiEdit <domain_v1.uml> <domain_v2_incremental.uml>
import java.nio.file.Path;
import java.util.Map;

import org.eclipse.emf.common.util.Diagnostic;
import org.eclipse.emf.common.util.URI;
import org.eclipse.emf.ecore.resource.Resource;
import org.eclipse.emf.ecore.resource.ResourceSet;
import org.eclipse.emf.ecore.resource.impl.ResourceSetImpl;
import org.eclipse.emf.ecore.util.Diagnostician;
import org.eclipse.emf.ecore.xmi.XMLResource;
import org.eclipse.uml2.uml.*;
import org.eclipse.uml2.uml.Class;
import org.eclipse.uml2.uml.Package;
import org.eclipse.uml2.uml.resources.util.UMLResourcesUtil;

public class XmiEdit {
    public static void main(String[] args) throws Exception {
        ResourceSet rs = new ResourceSetImpl();
        UMLResourcesUtil.init(rs);
        Resource res = rs.getResource(URI.createFileURI(Path.of(args[0]).toAbsolutePath().toString()), true);
        Model model = (Model) res.getContents().get(0);
        Package dm = model.getNestedPackage("МодельПредметноїОбласті");

        Class продавець = (Class) dm.getOwnedType("Продавець");
        Property мін = продавець.createOwnedAttribute("мінімальнаСума", dm.getOwnedType("Гроші"));
        мін.setLower(1);
        мін.setUpper(1);
        org.eclipse.uml2.uml.Enumeration транспорт = dm.createOwnedEnumeration("Транспорт");
        for (String l : new String[]{"пішки", "велосипед", "автомобіль"}) транспорт.createOwnedLiteral(l);
        ((Class) dm.getOwnedType("Курʼєр")).getOwnedAttribute("транспорт", null).setType(транспорт);

        Diagnostic d = Diagnostician.INSTANCE.validate(model);
        System.out.println("Інкрементне редагування XMI: 3 зміни; зауважень валідації "
                + d.getChildren().stream().filter(c -> c.getSeverity() >= Diagnostic.WARNING).count());
        res.setURI(URI.createFileURI(Path.of(args[1]).toAbsolutePath().toString()));
        res.save(Map.of(XMLResource.OPTION_ENCODING, "UTF-8"));
    }
}
